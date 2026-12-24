"""Work for hire. In town the hero can look for work: a few jobs, new ones every few days, each with
somebody who pays, a fixed sum and, for the GM alone, a twist. A job taken is a quest; when it's
completed the game pays out, so the money is always what was promised."""

from __future__ import annotations

import json
import random
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, GameEvent, Quest, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.job_list import BY_KEY, JOBS, MEN, WOMEN, Job
from dndllm26.game.stories.shape import Foe, muster

TAKEN, PAID, HAGGLED = "job_taken", "job_paid", "job_haggled"
OFFERED, LASTS = 4, 3  # jobs at a time, and days before there are others
MOST = 2  # open jobs at once
HAGGLE_DC = 13
# What a fair job pays at each level, in gold.
PAY = (15, 25, 40, 60, 120, 160, 200, 250, 400, 500, 800, 1000, 1300, 1600, 2000, 2500, 4000, 5000,
       6000, 8000)  # fmt: skip
RISK = {0: (0.6, "No fighting expected"), 1: (1.0, "May come to a fight"), 2: (1.6, "Dangerous")}


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())


def _hero(party: list[Character]) -> Character | None:
    return next((one for one in party if one.role == "protagonist"), None)


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [json.loads(row) for row in rows]


def _round(gold: float) -> int:
    step = 5 if gold < 100 else 10 if gold < 1000 else 100
    return max(5, int(round(gold / step)) * step)


def _offer(job: Job, party: list[Character], dice: random.Random) -> dict[str, Any]:
    level = max((one.level for one in party), default=1)
    pay = _round(PAY[min(20, max(1, level)) - 1] * RISK[job.risk][0] * dice.choice((0.9, 1.0, 1.2)))
    foes = ""
    if job.ladder:
        from dndllm26.game.fate import PLURAL

        levels, heads = sum(one.level for one in party) or 1, len(party)
        key, count = muster(Foe(job.ladder, "", boss=job.risk == 2), levels, heads)
        foes = f"{count} {PLURAL.get(key, key)}" if count > 1 else f"one {key.replace('_', ' ')}"
    names = {"f": WOMEN, "m": MEN, "": WOMEN + MEN}.get(job.who, (job.who,))
    return {
        "key": job.key, "title": job.title, "who": dice.choice(names), "role": job.role,
        "pitch": job.pitch, "pay": pay, "risk": RISK[job.risk][1], "spot": dice.choice(job.spots),
        "twist": dice.choice(job.twists), "done": job.done, "foes": foes,
    }  # fmt: skip


def _board(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """What's on offer these days: the same until the days are over or a job is taken."""
    from dndllm26.game.clock import current_time

    party = _party(session, campaign_id)
    dice = random.Random(f"jobs:{campaign_id}:{current_time(session, campaign_id)[0] // LASTS}")
    order = dice.sample(JOBS, len(JOBS))
    had = {one["key"] for one in _events(session, campaign_id, TAKEN)}
    offers = [_offer(job, party, random.Random(f"{campaign_id}:{job.key}")) for job in order]
    fresh = [one for one in offers if one["key"] not in had]
    # A quiet errand is always among them, for a hero in no state to fight.
    quiet = next((one for one in fresh if BY_KEY[one["key"]].risk == 0), None)
    deadly = [one for one in fresh if BY_KEY[one["key"]].risk == 2][1:]  # one of those is plenty
    fresh = [one for one in fresh if one not in deadly]
    chosen = fresh[:OFFERED]
    if quiet is not None and quiet not in chosen:
        chosen[-1] = quiet
    raised = {one["key"]: one["pay"] for one in _events(session, campaign_id, HAGGLED)}
    return [{**one, "pay": raised.get(one["key"], one["pay"]), "haggled": one["key"] in raised}
            for one in chosen]  # fmt: skip


def open_jobs(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    active = {
        title
        for title in session.exec(
            select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status == "active")
        ).all()
    }
    return [one for one in _events(session, campaign_id, TAKEN) if one["title"] in active]


def jobs_view(session: Session, campaign_id: int) -> dict[str, Any]:
    """For the Journal: what's on offer, if this is a place with work, and what's been taken."""
    from dndllm26.game.progression import settled

    shown = ("key", "title", "who", "role", "pitch", "pay", "risk", "haggled")
    here = settled(session, campaign_id)
    taken = open_jobs(session, campaign_id)
    return {
        "in_town": here,
        "offers": [{name: one[name] for name in shown} for one in _board(session, campaign_id)]
        if here else [],
        "taken": [{name: one[name] for name in ("title", "who", "pay", "spot")} for one in taken],
        "full": len(taken) >= MOST,
    }  # fmt: skip


def _find(session: Session, campaign_id: int, key: str) -> dict[str, Any]:
    from dndllm26.game.progression import _require_idle, playable_campaign, settled

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if not settled(session, campaign_id):
        raise ConflictError("There's no work out here. Look for some in town.")
    offer = next((one for one in _board(session, campaign_id) if one["key"] == key), None)
    if offer is None:
        raise NotFoundError("Somebody else has taken that job.")
    return offer


def ask_for_more(
    session: Session, campaign_id: int, key: str, dice: RandomSource | None = None
) -> dict[str, Any]:
    """Haggle, once for each job: a Persuasion check for a quarter more."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.skills import skill_bonus

    offer = _find(session, campaign_id, key)
    if offer["haggled"]:
        raise ConflictError(f"{offer['who']} has made a last offer.")
    hero = _hero(_party(session, campaign_id))
    if hero is None:
        raise ConflictError("There's nobody to do the talking.")
    total = roll_formula("1d20", random_source=dice).total + skill_bonus(hero, "Persuasion")
    won = total >= HAGGLE_DC
    pay = _round(offer["pay"] * 1.25) if won else offer["pay"]
    pay = max(pay, offer["pay"] + 5) if won else pay
    add_event(session, campaign_id, HAGGLED, {"key": key, "pay": pay})
    note = (
        f"{offer['who']} sighs and goes up to {pay:,} gp (Persuasion {total}, {HAGGLE_DC} needed)."
        if won
        else f"{offer['who']} won't pay more than {pay:,} gp (Persuasion {total}, {HAGGLE_DC} needed)."
    )
    session.commit()
    return {"note": note, "pay": pay, "won": won}


def take_job(session: Session, campaign_id: int, key: str) -> dict[str, Any]:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.play import MAX_ACTIVE_QUESTS

    offer = _find(session, campaign_id, key)
    if len(open_jobs(session, campaign_id)) >= MOST:
        raise ConflictError(f"{MOST} jobs at a time is plenty. Finish one first.")
    active = session.exec(
        select(Quest.id).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all()
    if len(active) >= MAX_ACTIVE_QUESTS:
        raise ConflictError("You have too much on your plate. Finish or give up a quest first.")
    session.add(
        Quest(
            campaign_id=campaign_id,
            title=offer["title"],
            objective=f"{offer['pitch']} {offer['who']} pays {offer['pay']:,} gp when "
            f"{offer['done']}. Where: {offer['spot']}.",
            status="active",
            milestone_reward=1 if BY_KEY[key].risk else 0,
        )
    )
    add_event(session, campaign_id, TAKEN, offer)
    note = (
        f"Job taken: {offer['title']}. {offer['who']}, {offer['role']}, pays {offer['pay']:,} gp "
        f"when {offer['done']}. Where: {offer['spot']}."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
    session.commit()
    return {"note": note, "title": offer["title"], "who": offer["who"], "spot": offer["spot"]}


def pay_for(session: Session, campaign_id: int, title: str) -> str:
    """The job behind a finished quest is paid, once. Returns what to say. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.coins import _coin
    from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes
    from dndllm26.game.loot import LOOT_EVENT

    job = next((one for one in _events(session, campaign_id, TAKEN) if one["title"] == title), None)
    if job is None or any(one["title"] == title for one in _events(session, campaign_id, PAID)):
        return ""
    hero = _hero(_party(session, campaign_id))
    if hero is None:
        return ""
    add_event(session, campaign_id, PAID, {"title": title, "pay": job["pay"]})
    if job["who"] in WOMEN + MEN:
        from dndllm26.game.influence import grateful

        grateful(session, campaign_id, job["who"], "you did a good job for them")
    # The story may just have counted the same money into the hero's hand.
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id,
               col(GameEvent.event_type).in_(["inventory_changed", "dm_response"]))
        .order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    if last is not None and last.event_type == "inventory_changed":
        coins = [_coin(item) for item in json.loads(last.payload_json).get("gained", [])]
        got = sum((amount or 0) * COIN_VALUES[name] for name, amount in filter(None, coins))
        if got >= job["pay"] * COIN_VALUES["gp"] // 2:
            return f"{job['who']} has paid you for the job."
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json), [f"{job['pay']} gp"], []),
        ensure_ascii=False,
    )
    session.add(hero)
    # And the next scene may tell of the payment again.
    add_event(session, campaign_id, LOOT_EVENT, {"items": [f"{job['pay']} gp"], "claimed": False})
    return f"{job['who']} pays {hero.name} {job['pay']:,} gp for the job."


def for_the_gm(session: Session, campaign_id: int) -> tuple[str, ...]:
    """What the GM knows about the jobs in hand, the twist included."""
    lines = []
    for one in open_jobs(session, campaign_id):
        foes = f" Foes there, exactly these: {one['foes']}." if one["foes"] else ""
        lines.append(
            f"{one['title']}: {one['who']}, {one['role']}, pays {one['pay']} gp when {one['done']}. "
            f"Where: {one['spot']}.{foes} The secret behind it, the "
            f"only one (invent no other): {one['twist']} When it's done, {one['who']} "
            f"pays exactly {one['pay']} gp."
        )
    return tuple(lines)

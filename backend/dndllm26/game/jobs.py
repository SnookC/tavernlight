"""Work for hire. In town the hero can look for work: a few jobs, new ones every few days, each with
somebody who pays, a fixed sum and, for the GM alone, a twist. A job taken is a quest; when it's
completed the game pays out, so the money is always what was promised."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, GameEvent, Quest, Turn, WorldState
from dndllm26.game.dice import RandomSource
from dndllm26.game.job_list import BY_KEY, JOBS, MEN, WOMEN, Job
from dndllm26.game.stories.shape import Foe, muster

TAKEN, DONE, PAID, HAGGLED = "job_taken", "job_done", "job_paid", "job_haggled"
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


def _offer(
    job: Job, party: list[Character], dice: random.Random, met: frozenset[str] = frozenset()
) -> dict[str, Any]:
    level = max((one.level for one in party), default=1)
    pay = _round(PAY[min(20, max(1, level)) - 1] * RISK[job.risk][0] * dice.choice((0.9, 1.0, 1.2)))
    foes = ""
    if job.ladder:
        from dndllm26.game.fate import PLURAL

        levels, heads = sum(one.level for one in party) or 1, len(party)
        key, count = muster(Foe(job.ladder, "", boss=job.risk == 2), levels, heads)
        foes = f"{count} {PLURAL.get(key, key)}" if count > 1 else f"one {key.replace('_', ' ')}"
    if job.foe and foes:
        self_ = "himself" if job.foe_is == "m" else "herself"
        foes = f"{job.foe} {self_}, who fights as {foes}"
    names = {"f": WOMEN, "m": MEN, "": WOMEN + MEN}.get(job.who, (job.who,))
    # Somebody new each time: the innkeeper of last month isn't this month's moneylender.
    first = dice.randrange(len(names))
    turn = [*names[first:], *names[:first]]
    who = next((name for name in turn if name not in met), turn[0])
    done = _done_when(job, who)
    return {
        "key": job.key, "title": job.title, "who": who, "role": job.role,
        "pitch": job.pitch, "pay": pay, "risk": RISK[job.risk][1], "spot": dice.choice(job.spots),
        "twist": dice.choice(job.twists), "done": done, "foes": foes, "gives": job.gives, "wants": job.wants,
    }  # fmt: skip


_TROUBLES = re.compile(
    r"\b(ghosts?|haunt\w*|dragons?|wyrmlings?|wolves|goblins?|bandits?|rats?|bees)\b", re.I
)


def _done_when(job: Job, who: str) -> str:
    """ "The baker has the recipe": there are two bakers in it, and only one of them pays. But a bell founder
    isn't the bell, and once it was he who had to be "on the ground and silent"."""
    role = re.sub(r"^(?:an?|the) ", "", job.role).partition(",")[0]
    trade = re.split(r" (?:of|with|who|in|at|on|from) ", role)[0].split()[-1]
    done = job.done
    for word in dict.fromkeys((role, trade)):
        done = re.sub(rf"\bthe {re.escape(word)}\b", who, done)
    return done


def _same_trouble(offer: dict[str, Any], done: str) -> bool:
    """ "The Ghost Wants a Part", after "Banish the ghost"."""
    named = {one.casefold().rstrip("s") for one in _TROUBLES.findall(done)}
    return bool(named & {one.casefold().rstrip("s") for one in _TROUBLES.findall(offer["title"])})


# No wreck on the reef, half an hour from a mountain pass.
_SEA = r"sea|seaside|harbou?r|port|coast\w*|island|isle|bay|ships?|beach|ocean|reef|tide|fish\w*|docks?|pirates?|sail\w*|gulls?|lighthouse"
_HIGH = r"mountains?|pass|peaks?|snow\w*|winter|north\w*|ice|icy|frozen|frost|highlands?|cliffs?"
_WOODS = r"forest\w*|woods?|woodland|trees?|village|valley|hunt\w*|wild\w*"
_STREETS = r"city|cities|town|streets?|harbou?r|port|market|capital|quarter|guilds?|bridges"
_SANDS = r"desert|dunes?|sands?|oasis|caravan|salt flats?"
_NEEDS = {
    **dict.fromkeys(
        ("wreck", "lighthouse", "nets", "wanted_ship", "figurehead", "sand_door"), _SEA
    ),
    **dict.fromkeys(("snowed", "snow_bell", "bellwether", "footprints"), _HIGH),
    **dict.fromkeys(("kiln", "hind"), _WOODS),
    **dict.fromkeys(("forty_keys", "cats", "trunk"), _STREETS),
    **dict.fromkeys(("sandglass", "echo_well", "salt"), _SANDS),
}


def _where(session: Session, campaign_id: int) -> str:
    campaign = session.get(Campaign, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return (
        f"{campaign.title} {campaign.setting} {state.current_location if state else ''}"
        if campaign
        else ""
    )


def _fits(job: Job, where: str) -> bool:
    needs = _NEEDS.get(job.key)
    return not needs or not where.strip() or bool(re.search(rf"\b(?:{needs})\b", where, re.I))


def _of_the_adventure(session: Session, campaign_id: int) -> frozenset[str]:
    """Bettany Rook lost a brush, Old Bettany lays out the dead, and after an hour they were one and the same."""
    from dndllm26.db.models import CampaignAdventure
    from dndllm26.game.stories import story_of
    from dndllm26.game.story_people import cast

    link = session.get(CampaignAdventure, campaign_id)
    story = story_of(link.document_id) if link else None
    from dndllm26.game.behind import story_behind

    open_one = story_behind(session, campaign_id)
    if story is not None:
        names = [name for name, _word, _alive in cast(story.number)]
    elif open_one is not None:
        names = [one.partition(" (")[0] for one in open_one.people]
    else:
        return frozenset()
    theirs = {word for name in names for word in name.split()}
    return frozenset(one for one in WOMEN + MEN if set(one.split()) & theirs)


def _board(session: Session, campaign_id: int, ago: int = 0) -> list[dict[str, Any]]:
    """What's on offer these days: the same until the days are over or a job is taken. `ago`: what hung
    there so many boards back."""
    from dndllm26.game.clock import current_time

    party = _party(session, campaign_id)
    dice = random.Random(
        f"jobs:{campaign_id}:{current_time(session, campaign_id)[0] // LASTS - ago}"
    )
    where = _where(session, campaign_id)
    order = [job for job in dice.sample(JOBS, len(JOBS)) if _fits(job, where)]
    had = {one["key"] for one in _events(session, campaign_id, TAKEN)}
    met = frozenset(one["who"] for one in _events(session, campaign_id, TAKEN))
    met |= {one.name for one in party}  # the priest who walks beside you isn't also the fishwife
    met |= _of_the_adventure(session, campaign_id)
    offers = []
    for job in order:
        offers.append(_offer(job, party, random.Random(f"{campaign_id}:{job.key}"), met))
        met |= {offers[-1]["who"]} if job.key not in had else set()
    # Nobody looks for help with a ghost that the hero has just laid to rest.
    from dndllm26.game.play import _same_subject

    over = session.exec(
        select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status == "complete")
    ).all()
    fresh = [
        one for one in offers
        if one["key"] not in had
        and not any(_same_subject(one["title"], title) or _same_trouble(one, title) for title in over)
    ]  # fmt: skip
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


def open_offers(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """What's on the board, with where it is, which the player's view leaves out."""
    return _board(session, campaign_id)


def names_about(session: Session, campaign_id: int) -> set[str]:
    """Everybody who has work to give these days, or has given some."""
    return {
        str(one["who"])
        for one in [*_board(session, campaign_id), *_events(session, campaign_id, TAKEN)]
    }


REMEMBERED = 4  # boards back that somebody may still ask about: nearly two weeks


def earlier(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Work that hung on the board lately and that nobody else has done: not shown any more, but whoever
    asks for it by name can have it."""
    from dndllm26.game.clock import current_time

    now = {one["key"] for one in _board(session, campaign_id)}
    boards = current_time(session, campaign_id)[0] // LASTS
    found: dict[str, dict[str, Any]] = {}
    for ago in range(1, min(REMEMBERED, boards) + 1):
        for one in _board(session, campaign_id, ago):
            if one["key"] not in now:
                found.setdefault(one["key"], one)
    return list(found.values())


def open_jobs(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    active = {
        title
        for title in session.exec(
            select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status == "active")
        ).all()
    }
    return [
        {**one, "done": _done_when(BY_KEY[one["key"]], one["who"])} if one.get("key") in BY_KEY else one
        for one in _events(session, campaign_id, TAKEN) if one["title"] in active
    ]  # fmt: skip


def on_offer(session: Session, campaign_id: int) -> tuple[tuple[str, str, str], ...]:
    """The board, for the GM: so that Garrick Stone in the story wants what he wants on the board."""
    from dndllm26.game.progression import settled

    if not settled(session, campaign_id) or len(open_jobs(session, campaign_id)) >= MOST:
        return ()
    return tuple(_told(one) for one in _board(session, campaign_id))


def _told(one: dict[str, Any]) -> tuple[str, str, str]:
    return (
        one["who"], one["title"],
        f"{one['who']}, {one['role']}, offers a job, \"{one['title']}\": \"{one['pitch']}\" Pays "
        f"{one['pay']:,} gp when {one['done']}. Where: {one['spot']}.",
    )  # fmt: skip


_ABOUT_WORK = re.compile(
    r"\b(?:work|jobs?|hir(?:e|ing)|employ\w*|earn|errands?|bount(?:y|ies)|notice board|need(?:s)? (?:a hand|help))\b", re.I,
)  # fmt: skip


def names_in(who: str) -> list[str]:
    """The parts of a name somebody is called by: not "old" or "captain"."""
    return [one for one in who.split() if one.casefold() not in _NOT_A_NAME and len(one) > 2]


_BEFORE_A_NAME = set(
    "mr mrs ms miss but and ask tell then is find see meet visit pay call give thank thanks dear hello hey hi yes no "
    "deal with from for to by if when while as so well now good all right okay".split()
)


def is_called(who: str, text: str) -> bool:
    """Whether somebody is named in a text. "Elara Voss" isn't Edric Voss: a surname counts by itself,
    after "Mr.", or after its own first name."""
    parts = names_in(who)
    for part in parts:
        for found in re.finditer(rf"\b{re.escape(part)}\b", text, re.I):
            before = re.search(r"([A-Z][\w'’-]+)\.? $", text[: found.start()])
            if part == parts[0] or before is None or before[1] in who.split():
                return True
            if before[1].casefold() in _NOT_A_NAME | _BEFORE_A_NAME:
                return True
    return False


def meant(said: str, offers: Sequence[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The offers whose client is named."""
    return [
        one for one in offers
        if is_called(one[0], said)
    ]  # fmt: skip


_ANYBODY = {"nobody", "somebody", "there", "before", "about", "after", "likes", "wants", "sleeps", "every",
            "under", "other", "which", "their", "night"}  # fmt: skip


def _about(said: str, offers: Sequence[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The offers whose title shares a telling word with what's asked: the tax collector."""
    words = set(re.findall(r"[a-z]{5,}", said.casefold())) - _ANYBODY
    return [one for one in offers if words & set(re.findall(r"[a-z]{5,}", one[1].casefold()))]


def work_line(action: str, offers: Sequence[tuple[str, str, str]], last_scene: str = "") -> str:
    """For the GM, when the player asks for work or speaks to somebody who offers some."""
    about_work = bool(_ABOUT_WORK.search(action))
    chosen = meant(action, offers) or (_about(action, offers) if about_work else [])
    chosen = chosen or (list(offers)[:OFFERED] if about_work else [])
    if not chosen:
        return ""
    asked = meant(action, offers)
    in_person = ""
    if asked and is_called(asked[0][0], last_scene):
        in_person = f"{asked[0][0]} is right here, and says in person what the work is. Nobody else answers for them. "
    elif asked:
        # “You enter the manor, and the servant guides you to the playhouse”: two places had become one.
        in_person = (
            f"{asked[0][0]} isn't here. The hero leaves this place for now and walks through the streets, in half a sentence, to where {asked[0][0]} is at home or at work: the scene opens "
            f"there, in a place of its own, with one thing that belongs to that trade. {asked[0][0]} says in person what the work is. Nobody and nothing from the last scene is there, nobody "
            "else answers for them, and nobody holds the hero back. "
        )
    return (
        f"{in_person}Work on offer here, for the hero to take or leave: {' '.join(one[2] for one in chosen)} Keep "
        "to these people, sums and facts. The money comes when the work is done, and not a coin before. Ask around for work and the one who offers it steps up and explains it, and "
        "nothing is agreed until the hero says yes."
    )


def jobs_view(session: Session, campaign_id: int) -> dict[str, Any]:
    """For the Journal: what's on offer, if this is a place with work, and what's been taken."""
    from dndllm26.game.progression import settled

    shown = ("key", "title", "who", "role", "pitch", "pay", "risk", "haggled")
    from dndllm26.game.wanted import wanted

    here = settled(session, campaign_id)
    taken = open_jobs(session, campaign_id)
    has = {one.title: one.thing for one in wanted(session, campaign_id) if one.held}
    return {
        "in_town": here,
        "offers": [{name: one[name] for name in shown} for one in _board(session, campaign_id)]
        if here else [],
        "taken": [
            {**{name: one[name] for name in ("title", "who", "pay", "spot")}, "has": has.get(one["title"], "")}
            for one in taken
        ],
        "owed": [
            {name: one[name] for name in ("title", "who", "pay")}
            for one in owed(session, campaign_id)
        ],
        "full": len(taken) >= MOST,
    }  # fmt: skip


def _find(
    session: Session, campaign_id: int, key: str, *, in_a_move: bool = False
) -> dict[str, Any]:
    from dndllm26.game.progression import _require_idle, playable_campaign, settled

    playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    if not settled(session, campaign_id):
        raise ConflictError("There's no work out here. Look for some in town.")
    offer = next((one for one in _board(session, campaign_id) if one["key"] == key), None)
    if offer is None and in_a_move:  # asked for by name, a few days late
        offer = next((one for one in earlier(session, campaign_id) if one["key"] == key), None)
    if offer is None:
        raise NotFoundError("Somebody else has taken that job.")
    return offer


def ask_for_more(
    session: Session, campaign_id: int, key: str, dice: RandomSource | None = None
) -> dict[str, Any]:
    """Haggle, once for each job: a Persuasion check for a quarter more."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.plain_checks import skill_check

    offer = _find(session, campaign_id, key)
    if offer["haggled"]:
        raise ConflictError(f"{offer['who']} has made a last offer.")
    hero = _hero(_party(session, campaign_id))
    if hero is None:
        raise ConflictError("There's nobody to do the talking.")
    total, _natural, _shown = skill_check(hero, "Persuasion", dice)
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


def take_job(
    session: Session, campaign_id: int, key: str, *, in_a_move: bool = False
) -> dict[str, Any]:
    offer = _find(session, campaign_id, key, in_a_move=in_a_move)
    if len(open_jobs(session, campaign_id)) >= MOST:
        raise ConflictError(f"{MOST} jobs at a time is plenty. Finish one first.")
    note = give(session, campaign_id, offer, milestone=1 if BY_KEY[key].risk else 0)
    if not in_a_move:
        session.commit()
    return {"note": note, "title": offer["title"], "who": offer["who"], "spot": offer["spot"]}


def give(session: Session, campaign_id: int, offer: dict[str, Any], *, milestone: int) -> str:
    """Put a job in the hero's hands: the quest, and what the GM and the paymaster know. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.play import _same_subject

    # What the story had already begun about it becomes the job, and not a second quest beside it.
    active = session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all()
    taken = {one["title"] for one in open_jobs(session, campaign_id)}
    begun = [
        one for one in active
        if one.title not in taken and _same_subject(one.title, offer["title"])
    ]  # fmt: skip
    quest = begun[0] if begun else Quest(campaign_id=campaign_id, title="", objective="")
    quest.title = offer["title"]
    quest.objective = (
        f"{offer['pitch']} {offer['who']} pays {offer['pay']:,} gp when {offer['done']}. "
        f"Where: {offer['spot']}."
    )
    quest.milestone_reward = milestone
    session.add(quest)
    add_event(session, campaign_id, TAKEN, offer)
    note = (
        f"Job taken: {offer['title']}. {offer['who']}, {offer['role']}, pays {offer['pay']:,} gp "
        f"when {offer['done']}. Where: {offer['spot']}."
    )
    if thing := offer.get("gives"):
        _carry(session, campaign_id, [thing], [])
        note += f" In your pack: the {thing}."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
    return note


LONG_ENOUGH = 4


def under_way(session: Session, campaign_id: int, title: str, place: str) -> bool:
    """“We leave at first light,” said the tax collector, and paid for the day that hadn't been. A job isn't done in the scene that it's taken in, and not
    before the hero has been where it is, unless the story has gone on for a while and may have its own name for the place."""
    from dndllm26.game.places import at_the_spot

    taken = next(
        (
            one for one in session.exec(
                select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
                .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
            ).all()
            if json.loads(one.payload_json or "{}").get("title") == title
        ), None,
    )  # fmt: skip
    if taken is None:
        return True
    spot = str(json.loads(taken.payload_json).get("spot") or "")
    scenes = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated", GameEvent.id > taken.id,  # type: ignore[operator]
        )
    ).all()  # fmt: skip
    if not scenes:
        return False
    been = [place, *(str(json.loads(one or "{}").get("location") or "") for one in scenes)]
    return not spot or len(scenes) >= LONG_ENOUGH or any(at_the_spot(spot, one) for one in been)


LONG_AT_IT = 8  # scenes at the place of a job


def time_to_end(session: Session, campaign_id: int, job: dict[str, Any]) -> str:
    """Eighteen moves in the right attic, and nothing came of any of them: at a table the GM would have seen it on the clock."""
    from dndllm26.game.places import at_the_spot

    taken = next(
        (
            one.id for one in session.exec(
                select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
                .order_by(col(GameEvent.id).desc())
            ).all()
            if json.loads(one.payload_json or "{}").get("title") == job["title"]
        ), None,
    )  # fmt: skip
    if taken is None:
        return ""
    scenes = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated", col(GameEvent.id) > taken,
        )
    ).all()  # fmt: skip
    there = [
        at_the_spot(job["spot"], str(json.loads(one or "{}").get("location") or ""))
        for one in scenes
    ]
    if sum(there) < LONG_AT_IT or not there[-1]:
        return ""
    return (
        f" The hero has been at this place for {sum(there)} scenes, and it's time for the end: what the job is about (the thing, the one behind it, or the hour that was "
        "waited for) is right here in this scene, in plain sight, and the next move can settle it. A failed roll costs something, but it takes this away from nobody."
    )


def _carry(session: Session, campaign_id: int, into: list[str], out: list[str]) -> None:
    from dndllm26.game.inventory import apply_inventory_changes

    hero = _hero(_party(session, campaign_id))
    if hero is not None:
        pack = apply_inventory_changes(json.loads(hero.inventory_json or "[]"), into, out)
        hero.inventory_json = json.dumps(pack, ensure_ascii=False)
        session.add(hero)


_NOT_A_NAME = set(
    "old captain professor brother sister mother father the lord lady dame sir master mistress".split()
)


# "Sabine's face brightens" has Sabine in the room; "Sabine's house" may not.
_OF_A_FACE = (
    r"(?:\w+ )?(?:face|eyes?|expression|voice|smile|hands?|fingers|shoulders|brows?|eyebrows?|gaze|lips|"
    r"mouth|jaw|cheeks|head|hair|laugh|breath|tone|grin|frown|demeanor|arms?|look|stare|ears)\b"
)


def _here(who: str, told: str, action: str = "") -> bool:
    """Whether somebody is in a scene, and not only spoken of. When the hero went looking for them
    and somebody answers, it's them."""
    names = [
        re.escape(name)
        for name in dict.fromkeys((who, who.split()[0]))
        if name[:1].isupper() and name.casefold() not in _NOT_A_NAME
    ] or [re.escape(who)]
    scene = re.sub(r"[\"“][^\"“”]*[\"”]", " ", told)
    # "A strongbox the size of a pig, just as Edric Voss described": he's in town, behind his counter.
    scene = re.sub(
        rf"\b(?:as|what|that|which|who|whom|where|like|than|one) (?:{'|'.join(names)})(?: [A-Z][\w-]+)? (?:had |has |have )?(?:\w+ly )?(?:describ|said|says|told|tells|promis|mention|want|ask|warn|hir|sent|fear|instruct|request|spoke|need|pay|lost|miss)\w*",
        " ", scene,
    )  # fmt: skip
    if any(
        re.search(
            rf"(?<!for )(?<!from )(?<!of )(?<!about )\b{name}\b(?!(?: [A-Z][\w-]+)?['’]s (?!{_OF_A_FACE}))",
            scene,
            re.I,
        )
        for name in names
    ):
        return True
    if not re.search(r"[\"“]", told):
        return False
    # Gone to, or spoken to: "I ask Marta", "It's done, Marta." Not "Marta wants you gone, Annis."
    return any(
        re.search(
            rf"\b(?:to|find|see|visit|meet|for|tell|ask|with|thank|approach|greet|show|give|hand|bring|call|"
            rf"at|seek(?: out)?) (?:the |old |my )?(?:\w+ )?{name}\b|(?:^|[\"“,.!] ?){name}(?=\s*[,.!?:;\"”]|\s*$)",
            action, re.I,
        )
        for name in names
    )  # fmt: skip


def owed(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Jobs that are done, whose paymaster doesn't know it yet."""
    paid = {one["title"] for one in _events(session, campaign_id, PAID)}
    done = {one["title"] for one in _events(session, campaign_id, DONE)} - paid
    return [one for one in _events(session, campaign_id, TAKEN) if one["title"] in done]


# Work that is only ever something to say: done when it has been said, there, and not before.
TO_BE_SAID = {
    "An Audience with King Osmund": re.compile(
        r"\brich(?:er|est)?\b|\bwealth\w*\b|\bledgers?\b|\bmore (?:gold|money|coin) than\b|\bfortune\b", re.I
    ),
}  # fmt: skip
_SAYS_IT = re.compile(
    r"\b(?:tell|say|speak|announce|whisper|shout|inform|declare|show|read|explain|introduce|answer|reply|"
    r"let (?:him|her|them|the king) know)\b|[\"“]", re.I,
)  # fmt: skip


def said_there(session: Session, campaign_id: int, action: str, place: str, told: str) -> str:
    """The title of the job that was done by saying it, out loud and in the right place."""
    from dndllm26.game.open_air import place_of
    from dndllm26.game.places import same_place

    for job in open_jobs(session, campaign_id):
        words = TO_BE_SAID.get(str(job["title"]))
        if words is None or not (words.search(action) and _SAYS_IT.search(action)):
            continue
        here = place or place_of(session, campaign_id)
        if same_place(str(job["spot"]), here) and _here(job["who"], told, action):
            return str(job["title"])
    return ""


_IS_TAKEN = re.compile(
    r"\b(?:takes?|taking|accepts?|accepting|receives?|receiving|unfolds?|opens?|opening|breaks? the seal|slips? (?:it|the ring) on|"
    r"(?:fingers|hands?) (?:close|closing|tighten|tightening|reach|reaching))\b",
    re.I,
)


def delivered(session: Session, campaign_id: int, action: str, place: str, told: str) -> str:
    """The title of the job that was only to carry something, when it has been handed over in the right place and taken.
    Whatever becomes of the letter then is no business of the messenger."""
    from dndllm26.game.coins import _quiet, gave_in_words
    from dndllm26.game.open_air import place_of
    from dndllm26.game.places import at_the_spot

    for job in open_jobs(session, campaign_id):
        thing = str(job.get("gives") or "")
        if not thing or not _HANDS_OVER.search(action):
            continue
        noun = thing.split()[-1] if " and " not in thing else thing.split()[0]
        if not re.search(rf"\b{re.escape(noun)}\b", action, re.I):
            continue
        here = place or place_of(session, campaign_id)
        refused = not gave_in_words(f"I give her the {thing}.", told, [thing])
        if at_the_spot(str(job["spot"]), here) and _IS_TAKEN.search(_quiet(told)) and not refused:
            return str(job["title"])
    return ""


_HANDS_OVER = re.compile(
    r"\b(?:give|hand|pass|deliver|hold|offer|put|place|present|bring|set|return|slip|slide)\w*\b",
    re.I,
)
CLAIMS_COUNT = 6  # moves


def claimed_twice(session: Session, campaign_id: int) -> tuple[str, ...]:
    """Said to be done twice in the last few moves, and not believed: then the story has moved on."""
    moves = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .order_by(col(GameEvent.id).desc())
        .limit(CLAIMS_COUNT)
    ).all()
    claims = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "job_not_done",
            col(GameEvent.id)
            > (min(one or 0 for one in moves) if len(moves) == CLAIMS_COUNT else 0),
        )
    ).all()
    titles = [json.loads(one)["title"] for one in claims]
    return tuple(sorted({title for title in titles if titles.count(title) >= 2}))


def been_there(session: Session, campaign_id: int) -> tuple[str, ...]:
    """Jobs in hand whose place has been the scene since they were taken."""
    from dndllm26.game.places import at_the_spot

    taken = {
        json.loads(row.payload_json)["title"]: int(row.id or 0)
        for row in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
            .order_by(col(GameEvent.id))
        ).all()
    }
    found = []
    for job in open_jobs(session, campaign_id):
        scenes = session.exec(
            select(GameEvent.payload_json)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated",
                   col(GameEvent.id) > taken.get(job["title"], 0))
        ).all()  # fmt: skip
        places = {str(json.loads(one or "{}").get("location") or "") for one in scenes}
        if any(at_the_spot(job["spot"], place) for place in places if place):
            found.append(job["title"])
    return tuple(found)


def collect(session: Session, campaign_id: int, told: str, action: str = "") -> list[str]:
    """After a scene: whoever owes the hero for a job and is there pays up. No commit."""
    lines = []
    for job in owed(session, campaign_id):
        if _here(job["who"], told, action) and (line := _pay(session, campaign_id, job)):
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
            lines.append(line)
    if lines:
        from dndllm26.game.deeds import award_deeds

        award_deeds(session, campaign_id)
    return lines


def pay_for(session: Session, campaign_id: int, title: str, told: str = "") -> str:
    """The job behind a finished quest: paid on the spot when the one it was for is there (or
    nobody can say), and otherwise owed until the hero reports back. No commit."""
    from dndllm26.game.campaigns import add_event

    job = next((one for one in _events(session, campaign_id, TAKEN) if one["title"] == title), None)
    if job is None or any(one["title"] == title for one in _events(session, campaign_id, PAID)):
        return ""
    if job.get("gives"):  # delivered, whether or not the story took it out of the pack
        _carry(session, campaign_id, [], [job["gives"]])
    if (
        known := BY_KEY.get(str(job.get("key")))
    ) and known.wants:  # and so is what they wanted back
        _carry(session, campaign_id, [], [known.wants])
    if told and not _here(job["who"], told) and not _just_got(session, campaign_id, job["pay"]):
        add_event(session, campaign_id, DONE, {"title": title})
        return f"{job['who']} owes you {job['pay']:,} gp: go and tell them it's done."
    return _pay(session, campaign_id, job)


_UP_FRONT = re.compile(
    r"\b(?:in advance|up ?front|beforehand|an advance|before you (?:start|go|begin|leave)|pay(?:s|ing)? you now|"
    r"(?:i|we) trust you|already|now rather than later)\b", re.I,
)  # fmt: skip


def after_advances(
    session: Session, campaign_id: int, gained: Sequence[str], told: str, *, done: bool
) -> list[str]:
    """The story pays for a job before it's done: then that was the pay, and whoever hands over the
    same sum at the end is telling it again. Returns the finds that count. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.coins import _coin
    from dndllm26.game.inventory import COIN_VALUES

    def worth(item: str) -> int:
        coin = _coin(item)
        return (coin[1] or 0) * COIN_VALUES[coin[0]] if coin else 0

    kept = list(gained)
    paid = {one["title"] for one in _events(session, campaign_id, PAID)}
    for job in open_jobs(session, campaign_id):
        same = next((one for one in kept if worth(one) == job["pay"] * COIN_VALUES["gp"]), None)
        if same is None:
            continue
        if job["title"] in paid:
            kept.remove(same)
        elif not done and _here(job["who"], told):
            if not _UP_FRONT.search(told.replace("’", "'")):
                kept.remove(same)  # "Pocketing the gold, you step outside": not before it's earned
                line = (
                    f"{job['who']} pays when it's done: the {job['pay']:,} gp stay here until then."
                )
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
                return kept
            add_event(session, campaign_id, PAID, {"title": job["title"], "pay": job["pay"]})
            return kept
    # And a job that is over, paid a few moves ago: the same coins from the same hand.
    lately = _paid_lately(session, campaign_id)
    for job in _events(session, campaign_id, TAKEN):
        if job["title"] not in lately or not _here(job["who"], told):
            continue
        same = next((one for one in kept if worth(one) == job["pay"] * COIN_VALUES["gp"]), None)
        if same is not None:
            kept.remove(same)
    return kept


def _paid_lately(session: Session, campaign_id: int, moves: int = 8) -> set[str]:
    ids = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .order_by(col(GameEvent.id).desc())
        .limit(moves)
    ).all()
    since = min(one or 0 for one in ids) if len(ids) == moves else 0
    rows = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == PAID,
            col(GameEvent.id) >= since,
        )
    ).all()
    open_now = {one["title"] for one in open_jobs(session, campaign_id)}
    return {str(json.loads(row)["title"]) for row in rows} - open_now


def _just_got(session: Session, campaign_id: int, pay: int) -> bool:
    """The story may just have counted the same money into the hero's hand."""
    from dndllm26.game.coins import _coin
    from dndllm26.game.inventory import COIN_VALUES

    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id,
               col(GameEvent.event_type).in_(["inventory_changed", "dm_response"]))
        .order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    if last is None or last.event_type != "inventory_changed":
        return False
    coins = [_coin(item) for item in json.loads(last.payload_json).get("gained", [])]
    got = sum((amount or 0) * COIN_VALUES[name] for name, amount in filter(None, coins))
    return got >= pay * COIN_VALUES["gp"] // 2


def _pay(session: Session, campaign_id: int, job: dict[str, Any]) -> str:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.loot import LOOT_EVENT

    hero = _hero(_party(session, campaign_id))
    if hero is None:
        return ""
    alive = brought_in_alive(session, campaign_id, job)
    if alive:
        job = {**job, "pay": job["pay"] + job["pay"] // 2}
    add_event(session, campaign_id, PAID, {"title": job["title"], "pay": job["pay"]})
    if job["who"] in WOMEN + MEN:
        from dndllm26.game.influence import grateful

        grateful(session, campaign_id, job["who"], "you did a good job for them")
    if _just_got(session, campaign_id, job["pay"]):
        return f"{job['who']} has paid you for the job."
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json), [f"{job['pay']} gp"], []),
        ensure_ascii=False,
    )
    session.add(hero)
    # And the next scene may tell of the payment again.
    add_event(session, campaign_id, LOOT_EVENT, {"items": [f"{job['pay']} gp"], "claimed": False})
    more = f": half as much again, as {alive} is alive" if alive else ""
    return f"{job['who']} pays {hero.name} {job['pay']:,} gp for the job{more}."


def brought_in_alive(session: Session, campaign_id: int, job: dict[str, Any]) -> str:
    """The name on the notice, when that very one was taken alive (mercy.py) and the notice pays for it."""
    from dndllm26.game.foes_at_large import fallen_foes

    notice = BY_KEY.get(str(job.get("key")))
    if notice is None or not notice.alive:
        return ""
    caught = {one.casefold() for one in fallen_foes(session, campaign_id, limit=100)}
    return notice.foe if f"{notice.foe} (captured)".casefold() in caught else ""


def _with_the_client(session: Session, campaign_id: int, job: dict[str, Any]) -> bool:
    """The job was only just taken, or the move is a word with whoever gave it."""
    taken = [
        row for row in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
            .order_by(col(GameEvent.id).desc())
        ).all()
        if json.loads(row.payload_json).get("title") == job["title"]
    ]  # fmt: skip
    since = select(Turn.id).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
    if (
        taken
        # An owner who starts by searching the cellar is past the talking.
        and not str(job.get("key", "")).startswith("holding:")
        and not session.exec(
            since.where(col(Turn.created_at) > taken[0].created_at).limit(1)
        ).first()
    ):
        return True
    move = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
        .order_by(col(Turn.id).desc())
    ).first()
    return any(re.search(rf"\b{re.escape(name)}\b", move or "") for name in names_in(job["who"]))


def _carried(job: dict[str, Any]) -> str:
    if not job.get("gives"):
        return ""
    return (
        f" The hero carries the {job['gives']} already, handed over when the job was taken, and it goes "
        f"to that place; it isn't waiting there. {job['who']} isn't at that place: somebody else is, and it's for them."
    )


# A baker threw the hero out of the bakery ten times, who had been sent there to mend his chimney.
_LET_IN = (
    " Whoever honestly keeps that place has heard from {who} that the hero is coming, is glad of it and lets them look and work; "
    "only somebody whom the secret makes guilty stands in the way."
)
_HAS_A_KEEPER = re.compile(
    r"\b(?:oven|bakery|kitchen|cellar|shop|inn|tavern|tap|mill|stables?|barn|farm|house|library|theater|workshop|smithy|brewery|attic|chapel|temple|school|bath\w*|laundry|market|warehouse|hall)\b", re.I,
)  # fmt: skip


# Where nobody would hold the door: a theft, a debt, a secret errand.
_UNBIDDEN = frozenset(
    "recipe ledger_job debt crate bells gambler coins leaflets strongbox outlaw trunk inkwell song parrot letter taxes".split()
)


def _let_in(job: dict[str, Any]) -> str:
    key = str(job.get("key"))
    if key not in BY_KEY or key in _UNBIDDEN or key.startswith("wanted"):
        return ""
    if job["foes"] and not _HAS_A_KEEPER.search(job["spot"]):
        return ""
    return _LET_IN.format(who=job["who"])


def for_the_gm(session: Session, campaign_id: int) -> tuple[str, ...]:
    """What the GM knows about the jobs in hand, the twist included."""
    from dndllm26.game.wanted import wanted, wanted_line

    lines = []
    things = wanted(session, campaign_id)
    for one in open_jobs(session, campaign_id):
        foes = f" Foes there, exactly these: {one['foes']}." if one["foes"] else ""
        # A small model that knows a secret tells it at the first question. So while the hero talks to
        # the one who pays, who doesn't know it either, neither does the model.
        secret = (
            f"What is behind it, nobody here knows: {one['who']} can only say what they have seen, that is: "
            f"{one['pitch']} Name no culprit and no reason; finding that out is the job."
            if _with_the_client(session, campaign_id, one)
            else "The secret behind it, the only one (invent no other), which nobody tells at the start and "
            f"the hero has to find out: {one['twist']}"
        )
        lines.append(
            f"{one['title']}: {one['who']}, {one['role']}, pays the hero {one['pay']} gp when {one['done']}. "
            f"Where: {one['spot']}.{foes}{_carried(one)}{wanted_line(one, things)} {secret} "
            f"{one['who']} pays the hero exactly {one['pay']} gp when it's done, nothing before, and asks no money for it."
            f"{_let_in(one)}{time_to_end(session, campaign_id, one)}"
        )
    for one in owed(session, campaign_id):
        lines.append(
            f"{one['title']} is done. {one['who']}, {one['role']}, doesn't know it yet, and gladly "
            f"pays the hero exactly {one['pay']} gp when they meet."
        )
    return tuple(lines)


def least_dc(session: Session, campaign_id: int) -> int:
    """Where the hero stands at the place of a dangerous job, no roll is an ordinary one: 20 by the book for what's hard,
    and 25 for what's very hard, when the stakes are a dragon's. 0 anywhere else."""
    from dndllm26.game.places import at_the_spot

    jobs = open_jobs(session, campaign_id)
    hero = _hero(_party(session, campaign_id)) if jobs else None
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first() if jobs else None  # fmt: skip
    if hero is None or state is None:
        return 0
    fair = PAY[min(20, max(1, hero.level)) - 1]
    here = [one for one in jobs if at_the_spot(one["spot"], state.current_location)]
    if any(one["pay"] >= 10 * fair and hero.level >= 11 for one in here):
        return 25
    return 20 if any(one.get("risk") == RISK[2][1] for one in here) else 0


# Who can have a name, a shop and a face. A baker who was in the way once fought as the demon in his own oven.
_WALKS_AS_ONE = frozenset(
    "acolyte archmage assassin bandit bandit_captain berserker commoner crime_boss cultist cultist_fanatic druid foot_soldier gladiator "
    "guard guard_captain knight mage noble pirate pirate_captain priest scout spy thug vampire_familiar veteran doppelganger vampire "
    "vampire_spawn werebear wereboar wererat weretiger werewolf succubus incubus green_hag sea_hag night_hag oni rakshasa".split()
)


def foes_of_the_job(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> list[str]:
    """The man behind it all fights like the foe the job is about, not like any bandit: somebody with
    a name, alone, who has only been heard of since the job was taken."""
    from dndllm26.game.combat import ENEMIES, PLAIN_FOLK
    from dndllm26.game.fate import PLURAL

    who = names[0].strip() if names else ""
    if len(keys) != 1 or keys[0] not in PLAIN_FOLK or not who[:1].isupper():
        return list(keys)
    if who.casefold() in {str(one["name"]).casefold() for one in ENEMIES.values()} | {"opponent"}:
        return list(keys)
    known = session.exec(
        select(Turn)
        .where(
            Turn.campaign_id == campaign_id, Turn.speaker == "DM", col(Turn.content).contains(who)
        )
        .order_by(col(Turn.id))
    ).first()
    open_now = {one["title"] for one in open_jobs(session, campaign_id)}
    for taken in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
        .order_by(col(GameEvent.id).desc())
    ).all():
        one = json.loads(taken.payload_json)
        if one["title"] not in open_now or not one["foes"]:
            continue
        if known is None or known.created_at < taken.created_at:
            continue
        said = one["foes"].casefold()
        key = next(
            (key for key in sorted(ENEMIES, key=len, reverse=True)
             if re.search(rf"\b(?:{re.escape(key.replace('_', ' '))}|{re.escape(PLURAL.get(key, key))})\b", said)),
            "",
        )  # fmt: skip
        if key in _WALKS_AS_ONE:
            return [key]
    return list(keys)


def foe_names(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> list[str]:
    """The outlaw on the notice is the one in the fight, by her own name."""
    named = [*names, *([""] * (len(keys) - len(names)))]
    for one in open_jobs(session, campaign_id):
        foe = BY_KEY[one["key"]].foe if one.get("key") in BY_KEY else ""
        if not foe or any(foe.casefold() == name.casefold() for name in named):
            continue
        at = next((at for at, key in enumerate(keys) if key.replace("_", " ") in one["foes"]), None)
        if at is not None:
            named[at] = foe
    return named

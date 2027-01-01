"""Money at work. In town there are always people with a plan and no gold: a mill, a caravan, a ship
with an unlucky name. The hero puts up a stake, waits some weeks, and a d20 says how it went. When
it goes as badly as it can, finding out why is a job of its own."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula

STAKED, SETTLED = "venture_staked", "venture_settled"
OFFERED, LASTS = 3, 7  # ventures at a time, and days before there are others
MOST = 2  # at once
# The most a hero of each level is trusted with, in gold.
CAP = (50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 4000, 5000, 7500, 10000, 15000, 20000,
       30000, 40000, 60000, 100000)  # fmt: skip
# How it went: up to this on the d20, the stake is worth this much in hundredths.
TABLES: dict[str, tuple[tuple[int, int], ...]] = {
    "Safe": ((1, 50), (4, 100), (16, 110), (20, 120)),
    "A fair risk": ((1, 0), (5, 75), (14, 120), (19, 140), (20, 180)),
    "A wild gamble": ((3, 0), (8, 50), (14, 130), (19, 200), (20, 400)),
}
# Cargo on boats of the hero's own: nobody else takes a share of it.
OWN_BOATS = "Your own boats"
WORTH = {**TABLES, OWN_BOATS: ((1, 0), (4, 90), (12, 120), (18, 140), (20, 170))}


@dataclass(frozen=True)
class Venture:
    key: str
    title: str
    who: str
    role: str
    pitch: str
    risk: str
    weeks: int
    lost: str  # what is known when it fails
    twist: str  # and what is behind it, for the GM alone
    spot: str


VENTURES = (
    Venture("mill", "A Third of a Mill", "Hesper Rudd", "a miller",
            "New stones, twice the flour. Everyone eats bread.", "Safe", 1,
            "the new stones cracked on the first day",
            "The stones were cracked on purpose, by the miller across the river.",
            "a mill by the weir"),
    Venture("wool", "Wool for the Winter", "Old Benna", "a shepherd",
            "Buy it at the shearing, sell it at the first frost. It isn't clever, it's wool.", "Safe",
            2, "the barn with the wool burned down",
            "The wool was moved out before the fire: a cousin is selling it two valleys away.",
            "a burned barn in the hills"),
    Venture("candles", "Candles for the Temple", "Brother Aldous", "a chandler in holy orders",
            "Eight hundred candles by the festival. The temple always pays. Eventually.", "Safe", 1,
            "the temple says the candles never came",
            "They came, and the sexton sold them to pay a debt he is ashamed of.",
            "the temple's back rooms"),
    Venture("ferry", "The Ferry's New Rope", "Pol Ganter", "a ferryman",
            "A penny a head, and the bridge fell down in spring.", "Safe", 2,
            "the ferry broke loose and is somewhere downstream",
            "It was cut loose to hide who crossed that night.", "the reeds below the landing"),
    Venture("caravan", "The Spice Caravan", "Yasmira Dove", "a caravan master",
            "Six mules out with tin, six mules back with pepper. I've done it nine times.",
            "A fair risk", 2, "the caravan never reached the last inn",
            "The mules know the way home. The drovers were paid to forget it.",
            "the road past the last inn"),
    Venture("play", "A Tragedy in Five Acts", "Lucan Bright", "a playwright",
            "There's a ghost, a duel and a dog. Everybody loves the dog.", "A fair risk", 2,
            "the theater was dark on opening night, and the takings gone",
            "The leading man ran off with the cash box and the dog.", "a shuttered theater"),
    Venture("glass", "Blue Glass", "Mirela Osk", "a glassblower",
            "Nobody else can get this blue. I can get it one time in three.", "A fair risk", 3,
            "the workshop is empty and the furnace cold",
            "She was taken by somebody who wants the secret of the blue.", "a cold glassworks"),
    Venture("vineyard", "Wine on the Vine", "Serafin Gault", "a vintner",
            "Pay for the grapes now and drink your interest in autumn.", "A fair risk", 3,
            "the whole harvest was picked in one night, and not by him",
            "The pickers came by moonlight and have hooves.", "a stripped vineyard"),
    Venture("widow", "The Merry Widow", "Captain Jory Teague", "a sea captain",
            "She's sunk twice, so she knows how not to. Silk, if the wind is kind.", "A wild gamble",
            3, "the ship is a month overdue",
            "The crew sold ship and silk to smugglers in a cove an hour from port.",
            "a smugglers' cove"),
    Venture("mine", "A Map of a Silver Mine", "Osgar Flint", "a prospector",
            "My grandfather drew it. He was sober that week.", "A wild gamble", 4,
            "the diggers downed tools and won't say why",
            "There is silver, and something that was there first.", "a new shaft in the old hills"),
    Venture("wings", "The Flying Barrel", "Tilly Copperpot", "a gnomish inventor",
            "It has flown. It has also landed. We're working on doing both the same day.",
            "A wild gamble", 2, "the barrel flew, and nobody has seen it since",
            "It landed in the garden of somebody who won't give it back.", "a walled garden"),
    Venture("tomb", "Shares in a Tomb", "Professor Ambrose Vell", "a scholar with muddy boots",
            "Strictly for scholarship. The gold plates are a complication.", "A wild gamble", 3,
            "the diggers opened the wrong door",
            "The professor knew exactly which door it was.", "a tomb with its door open"),
)  # fmt: skip
# By the business the boats belong to.
CARGO = {
    "barges": Venture(
        "cargo:barges", "Salt on Your Barges", "Tam Weir", "a bargeman",
        "They go upstream as slowly full as empty. You buy the salt, we sell it where there isn't any.",
        OWN_BOATS, 2, "one barge lies on the river bed, with your salt in it",
        "Only an empty barge went down. The salt is in the lock keeper's barn, and so is his new boat.",
        "a lock with a very new boathouse"),
    "ship": Venture(
        "cargo:ship", "Silk in Your Hold", "Captain Roz Tarn", "a sea captain",
        "She's fast, she's dry, and the customs men are fond of me. Fill her up.",
        OWN_BOATS, 3, "she was boarded off the cape, and the hold is empty",
        "The pirates were very polite, and knew which chest to open first. The mate drew them a list.",
        "a cove with a well-kept jetty"),
    "fleet": Venture(
        "cargo:fleet", "Amber for a King", "Admiral Odo Vance", "a retired admiral",
        "Thirty sails and one good customer. He pays by weight, his own included.",
        OWN_BOATS, 4, "the king says that the amber is glass",
        "It is, now. His goldsmith changed it in one night, and is packing.",
        "a goldsmith's workshop behind a palace"),
}  # fmt: skip
BY_KEY = {one.key: one for one in (*VENTURES, *CARGO.values())}


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [{**json.loads(row.payload_json), "id": row.id} for row in rows]


def at_work(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Stakes that haven't come back yet."""
    done = {one["staked"] for one in _events(session, campaign_id, SETTLED)}
    return [one for one in _events(session, campaign_id, STAKED) if one["id"] not in done]


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def _offers(session: Session, campaign_id: int) -> list[Venture]:
    """One of each kind of risk, other ones every week."""
    from dndllm26.game.clock import current_time

    week = current_time(session, campaign_id)[0] // LASTS
    dice = random.Random(f"ventures:{campaign_id}:{week}")
    busy = {one["key"] for one in at_work(session, campaign_id)}
    offers = [
        dice.choice([one for one in VENTURES if one.risk == risk]) for risk in TABLES
    ]  # fmt: skip
    return [one for one in offers if one.key not in busy][:OFFERED]


def _cargo(session: Session, campaign_id: int) -> list[tuple[Venture, int]]:
    """What the hero's own boats could carry today, and for how much gold: half of what they cost."""
    from dndllm26.game.holdings import owned

    out = {one["key"] for one in at_work(session, campaign_id)}
    return [
        (CARGO[one.key], one.price // 2) for one, bad in owned(session, campaign_id)
        if one.key in CARGO and not bad and CARGO[one.key].key not in out
    ]  # fmt: skip


def _borrowed(running: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Money in other people's plans: two at a time. The hero's own boats don't count."""
    own = {one.key for one in CARGO.values()}
    return [one for one in running if one["key"] not in own]


def cap_for(level: int) -> int:
    return CAP[min(20, max(1, level)) - 1]


def ventures_view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.progression import settled

    hero = _hero(session, campaign_id)
    here = settled(session, campaign_id) and hero is not None
    running = at_work(session, campaign_id)
    return {
        "in_town": here,
        "most": cap_for(hero.level) if hero else 0,
        "full": len(_borrowed(running)) >= MOST,
        "offers": [
            {"key": one.key, "title": one.title, "who": one.who, "role": one.role,
             "pitch": one.pitch, "risk": one.risk, "weeks": one.weeks}
            for one in _offers(session, campaign_id)
        ] if here else [],
        "cargo": [
            {"key": one.key, "title": one.title, "who": one.who, "role": one.role,
             "pitch": one.pitch, "risk": one.risk, "weeks": one.weeks, "most": most}
            for one, most in _cargo(session, campaign_id)
        ] if here else [],
        "running": [
            {"title": BY_KEY[one["key"]].title, "who": BY_KEY[one["key"]].who,
             "stake": one["stake"], "due": one["due"]}
            for one in running
        ],
    }  # fmt: skip


def stake(
    session: Session, campaign_id: int, key: str, gold: int, *, in_a_move: bool = False
) -> str:
    """Put money into a venture. Returns the line written into the story."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _require_idle, playable_campaign, settled

    playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    hero = _hero(session, campaign_id)
    if hero is None or not settled(session, campaign_id):
        raise ConflictError("Nobody out here is looking for money. Try in town.")
    boats = next((pair for pair in _cargo(session, campaign_id) if pair[0].key == key), None)
    venture = boats[0] if boats else next(
        (one for one in _offers(session, campaign_id) if one.key == key), None
    )  # fmt: skip
    if venture is None:
        raise NotFoundError(
            "Your boats are out, or not fit to sail." if key.startswith("cargo:")
            else "That one has found its money elsewhere."
        )  # fmt: skip
    if boats is None and len(_borrowed(at_work(session, campaign_id))) >= MOST:
        raise ConflictError(f"You have {MOST} ventures running. Wait for one to come back.")
    most = boats[1] if boats else cap_for(hero.level)
    if not 10 <= gold <= most:
        raise ValidationError(f"Put in between 10 and {most:,} gp.")
    if gold * 100 > purse_copper(hero):
        raise ConflictError(f"{hero.name} doesn't have {gold:,} gp.")
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [], [f"{gold} gp"]),
        ensure_ascii=False,
    )
    session.add(hero)
    due = current_time(session, campaign_id)[0] + 7 * venture.weeks
    add_event(session, campaign_id, STAKED, {"key": key, "stake": gold, "due": due})
    line = (
        f"{hero.name} loads {gold:,} gp of cargo: {venture.title}, with {venture.who}, {venture.role}. "
        f"They should be back around day {due}."
        if boats
        else f"{hero.name} puts {gold:,} gp into {venture.title}, with {venture.who}, {venture.role}. "
        f"It should pay off around day {due}."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    if not in_a_move:
        session.commit()
    return line


def _worth(risk: str, roll: int) -> int:
    return next(share for top, share in WORTH[risk] if roll <= top)


def come_home(
    session: Session, campaign_id: int, day: int, dice: RandomSource | None = None
) -> list[str]:
    """A new day: settle the ventures that are due. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.owing import goods_come_in

    hero = _hero(session, campaign_id)
    news = []
    for one in at_work(session, campaign_id) if hero else []:
        if one["due"] > day:
            continue
        venture = BY_KEY[one["key"]]
        roll = roll_formula("1d20", random_source=dice).total
        gold = int(one["stake"]) * _worth(venture.risk, roll) // 100
        add_event(session, campaign_id, SETTLED, {"staked": one["id"], "roll": roll, "gold": gold})
        made = gold
        gold, taken = goods_come_in(session, campaign_id, venture.title, gold)
        if gold:
            hero.inventory_json = json.dumps(
                apply_inventory_changes(
                    json.loads(hero.inventory_json or "[]"), [f"{gold} gp"], []
                ),
                ensure_ascii=False,
            )
            session.add(hero)
        news.append(_news(venture, int(one["stake"]), made, roll) + taken)
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=news[-1]))
        if made and one["key"].startswith("cargo:"):
            from dndllm26.game.holdings import wish_come_true

            wish_come_true(session, campaign_id, venture.title,
                           r"trade|trading|cargo|sell\w*|load|voyage|venture|ship\w*")  # fmt: skip
        if roll == 1 and int(one["stake"]) >= 20:
            _what_became_of_it(session, campaign_id, venture, int(one["stake"]) - made)
    if news:
        from dndllm26.game.fortunes import climb

        climb(session, campaign_id)
    return news


def _news(venture: Venture, staked: int, gold: int, roll: int) -> str:
    start = f"A letter from {venture.who} (d20: {roll}). {venture.title}: "
    if gold > staked:
        return (
            f"{start}your {staked:,} gp have become {gold:,} gp. The coin is in the bag it came in."
        )
    if gold == staked:
        return f"{start}no better than even. Your {staked:,} gp are back."
    if gold:
        return f"{start}a bad season. Of your {staked:,} gp, {gold:,} gp are left."
    return f"{start}it's gone, all {staked:,} gp of it: {venture.lost}."


def _what_became_of_it(session: Session, campaign_id: int, venture: Venture, lost: int) -> None:
    """The worst luck is a story: whoever finds out what happened gets back what was lost."""
    from dndllm26.game.jobs import MOST as MOST_JOBS
    from dndllm26.game.jobs import give, open_jobs

    if lost < 10 or len(open_jobs(session, campaign_id)) >= MOST_JOBS:
        return
    give(session, campaign_id, {
        "key": f"venture:{venture.key}", "title": f"What Became of {venture.title}",
        "who": venture.who, "role": venture.role,
        "pitch": f"I don't understand it either: {venture.lost}. Find out why, and I'll make good "
        "your money.",
        "pay": lost, "risk": "May come to a fight", "spot": venture.spot, "twist": venture.twist,
        "done": "the truth is found and what can be saved is saved", "foes": "",
    }, milestone=1)  # fmt: skip

"""Who is rich. A ladder of the land's great fortunes, from a rag-and-bone man to the richest king
in history, with the hero somewhere on it: every rung passed is news, and the people on it hear."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn

PASSED = "fortune_passed"
TALKED_OF = 8  # moves for which a rung just passed is on the GM's mind


@dataclass(frozen=True)
class Rich:
    name: str
    worth: int
    who: str
    ways: str  # for the GM: how they take to somebody coming up


LADDER = (
    Rich("Dobbin Marsh", 250, "a rag-and-bone man who saves every copper",
         "is delighted for anyone who gets on, and always has something odd to sell"),
    Rich("Mother Tansy", 800, "a pie seller who owns the corner she stands on",
         "offers advice nobody asked for, and it's good"),
    Rich("Captain Ilse Varn", 2_000, "a ferry owner with two boats and a temper",
         "proposes a partnership, loudly, in public"),
    Rich("Corvin Ashlock", 5_000, "a salt merchant",
         "undercuts whoever crosses him, and smiles while he does it"),
    Rich("the Pell sisters", 12_000, "moneylenders who know what everybody owes",
         "send a polite letter that is not quite a threat"),
    Rich("Lord Emeric Thane", 30_000, "a landlord who can't abide new money",
         "has the hero turned away at doors, and spreads stories"),
    Rich("Orsolya Quill", 75_000, "a guildmistress who leases the mint",
         "tries to buy the hero, then the hero's friends"),
    Rich("Hadrak Goldvein", 180_000, "a dwarven mine king",
         "respects only weight: he wants to see the gold on a scale"),
    Rich("the Banker of Nine Doors", 400_000, "whom nobody has ever seen",
         "opens an account in the hero's name, with one coin in it, and a question"),
    Rich("Auremax", 1_000_000, "an old dragon whose hoard has streets",
         "takes it as a challenge, as dragons do"),
    Rich("King Osmund the Gilded", 2_500_000, "dead three hundred years, the richest in history",
         "is dead, but his heirs and his grave robbers are not"),
)  # fmt: skip


def fortune(session: Session, campaign_id: int) -> int:
    """Everything the party owns that is money or as good as money, in gold."""
    from dndllm26.game.bastions.house import read, worth
    from dndllm26.game.gems import gem_worth
    from dndllm26.game.holdings import worth_of_holdings
    from dndllm26.game.inventory import parse_entry
    from dndllm26.game.market import purse_copper
    from dndllm26.game.proposals import owed
    from dndllm26.game.realm import rule as realm
    from dndllm26.game.ships import voyage
    from dndllm26.game.trade_goods import worth_of
    from dndllm26.game.ventures import at_work

    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    packs = [str(entry) for member in party for entry in json.loads(member.inventory_json or "[]")]
    purse = (sum(purse_copper(member) for member in party) + worth_of(packs)) // 100
    level = max((member.level for member in party), default=1)
    for name, amount in filter(None, map(parse_entry, packs)):
        purse += gem_worth(name, level) * amount
    staked = sum(int(one["stake"]) for one in at_work(session, campaign_id))
    business = worth_of_holdings(session, campaign_id) - owed(session, campaign_id)
    ship = voyage.worth(voyage.read(session, campaign_id))
    land = realm.worth(session, campaign_id)
    return max(0, purse + worth(read(session, campaign_id)) + staked + business + ship + land)


def _best(session: Session, campaign_id: int) -> int:
    """How many rungs the hero has ever passed."""
    return len(
        session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == PASSED
            )
        ).all()
    )


def climb(session: Session, campaign_id: int) -> list[str]:
    """Note every rung newly passed. Returns the news. No commit."""
    from dndllm26.game.campaigns import add_event

    passed = _best(session, campaign_id)
    if passed >= len(LADDER):
        return []
    worth = fortune(session, campaign_id)
    news = []
    for rich in LADDER[passed:]:
        if worth <= rich.worth:
            break
        add_event(session, campaign_id, PASSED, {"name": rich.name})
        passed += 1
        news.append(rich)
    if not news:
        return []
    top = news[-1]
    line = f"Word gets round: you are richer than {top.name} now, {top.who}."
    if passed == len(LADDER):
        line += " Nobody in history has ever been richer."
    else:
        ahead = LADDER[passed]
        line += f" Next on the list: {ahead.name}, {ahead.who}, with {ahead.worth:,} gp."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    return [line]


def ladder_view(session: Session, campaign_id: int) -> dict[str, Any]:
    """For the Journal: what the hero is worth, and who is just above and just below."""
    worth = fortune(session, campaign_id)
    below = [one for one in LADDER if one.worth < worth]
    above = LADDER[len(below) :]
    return {
        "worth": worth,
        "rank": len(above) + 1,
        "of": len(LADDER) + 1,
        "above": [{"name": one.name, "who": one.who, "worth": one.worth} for one in above[:2]],
        "below": [{"name": one.name, "who": one.who, "worth": one.worth} for one in below[-1:]],
    }


def who_is_rich(session: Session, campaign_id: int) -> str:
    """For the GM, when the player asks: the list, and where the hero stands on it."""
    worth = fortune(session, campaign_id)
    below = [one for one in LADDER if one.worth < worth]
    ahead = LADDER[len(below) :]
    names = "; ".join(f"{one.name}, {one.who} ({one.worth:,} gp)" for one in reversed(LADDER[3:-1]))
    just = f" Next above the hero is {ahead[0].name}, {ahead[0].who}." if ahead else ""
    king = LADDER[-1]
    return (
        f"The rich of these lands, richest first: {names}. In history: {king.name}, {king.who}. The "
        f"hero is worth {worth:,} gp.{just} Whoever is asked about rich people names some of these, "
        "and says how they came by it or where to find them."
    )


_COMMON = {
    "the",
    "mother",
    "captain",
    "lord",
    "sisters",
    "king",
    "banker",
    "nine",
    "doors",
    "gilded",
}


def about_the_rich(text: str) -> str:
    """For the GM, when the player speaks of or to somebody on the list."""
    said = text.casefold()
    lines = []
    for one in LADDER:
        names = [part for part in one.name.casefold().split() if part not in _COMMON | {"of"}]
        if one.name.casefold() in said or any(re.search(rf"\b{name}\b", said) for name in names):
            head = one.name[:1].upper() + one.name[1:]
            lines.append(
                f"{head}, {one.who}, is worth {one.worth:,} gp and {one.ways}. Asked about money, "
                "they give one definite piece of advice of their own."
                if one is not LADDER[-1] else f"{head}: {one.who}."
            )  # fmt: skip
    return " ".join(lines[:2])


def talk_of_the_town(session: Session, campaign_id: int) -> str:
    """For the GM, for a while after the hero has passed somebody on the list."""
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == PASSED)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if last is None:
        return ""
    since = session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "player_action",
            col(GameEvent.id) > last.id,
        )
    ).all()
    if len(since) > TALKED_OF:
        return ""
    name = json.loads(last.payload_json)["name"]
    rich = next((one for one in LADDER if one.name == name), None)
    if rich is None:
        return ""
    return (
        f"People talk of the hero's money: they have just become richer than {rich.name}, {rich.who}, "
        f"who {rich.ways}. Let that turn up once, when it fits."
    )

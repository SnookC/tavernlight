"""Hired hands: a sword, a scout or a healer for so much a day (2024 rules: a skilled hireling costs 2 gp a day).

A hero who travels alone can find company in any town, for coin instead of friendship. They fight as companions
do, and draw their wage each morning; the morning the purse is empty, they go."""

from __future__ import annotations

import json
import random
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Campaign, Character, FallenHero, NpcMemory, Turn

HIRED = "hired"  # in the sheet: {"wage": gp a day, "since": day}
WAGE = 2  # gp a day for each level: somebody who can stand beside a hero of level 10 costs more than a porter
ON_OFFER, STAY = 3, 7  # so many at a time, and new faces every week
# What each can do for the hero, in their own words.
_TRADES = {
    "Fighter": ("a sellsword", "I hit things until they stop. You point."),
    "Barbarian": ("a pit fighter", "I don't do quiet. I do first through the door."),
    "Ranger": ("a tracker", "I'll find it, I'll follow it, and I'll shoot it if it turns round."),
    "Cleric": (
        "a mendicant priest",
        "I mend what gets broken. My god takes a tenth, you take the rest.",
    ),
    "Rogue": (
        "a picker of locks",
        "Locks, windows, pockets. Ask me no questions about the last job.",
    ),
    "Paladin": (
        "a knight without a lord",
        "My sword's for hire. My oath isn't. Keep the two apart and we'll do well.",
    ),
    "Wizard": ("a hedge wizard", "One good fire spell, two bad knees. I stay at the back."),
    "Druid": (
        "a wise woman's apprentice",
        "I'm better with wolves than with people. Give me time.",
    ),
    "Bard": (
        "a travelling player",
        "I sing them brave, I sing them sorry, and I'm cheaper than an army.",
    ),
    "Monk": (
        "a brother who left his order",
        "I need no armour and little supper. My hands will do.",
    ),
}
_QUIRKS = (
    "counts every coin twice, out loud", "never sits with their back to a door", "sends half the wage home",
    "tells the same story about a bridge, better each time", "won't fight on the day of the full moon without grumbling",
    "is learning to read, slowly, from a cookery book", "is wanted in one town, and won't say which",
    "talks to their weapon", "has sworn off drink, again", "keeps a list of everybody who has died beside them",
    "is saving for a small inn by the sea", "whistles when frightened", "has never seen the sea and asks about it",
    "used to be rich", "walks on the left, always", "writes a letter every evening and burns it",
)  # fmt: skip


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ))  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def wage_of(character: Character) -> int:
    return int((_sheet(character).get(HIRED) or {}).get("wage", 0))


def for_hire(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Who is looking for work in this town this week: the same faces until the week is over."""
    from dndllm26.game.catalog import ANCESTRIES
    from dndllm26.game.clock import current_time
    from dndllm26.game.job_list import MEN, WOMEN
    from dndllm26.game.jobs import names_about
    from dndllm26.game.open_air import place_of
    from dndllm26.game.places import place_key
    from dndllm26.game.progression import settled

    if not settled(session, campaign_id):
        return []
    party = _party(session, campaign_id)
    hero = next((one for one in party if one.role == "protagonist"), None)
    if hero is None:
        return []
    known = {
        *(one.name.casefold() for one in party),
        *(name.casefold() for name in session.exec(
            select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id))),
        *(name.casefold() for name in session.exec(
            select(FallenHero.name).where(FallenHero.campaign_id == campaign_id))),
    }  # fmt: skip
    # Nor somebody with work of their own to give, or to pay for: one fishwife, one priest.
    known |= {name.casefold() for name in names_about(session, campaign_id)}
    week = current_time(session, campaign_id)[0] // STAY
    town = place_key(place_of(session, campaign_id)).split(",")[-1]
    dice = random.Random(f"{campaign_id}:{town}:{week}:hands")
    names = [
        name for name in dice.sample(WOMEN + MEN, len(WOMEN + MEN)) if name.casefold() not in known
    ]
    # Somebody who does what the party can't comes first: a healer for a fighter, a shield for a wizard.
    held = {one.character_class for one in party}
    trades = sorted(dice.sample(list(_TRADES), len(_TRADES)), key=lambda klass: klass in held)
    found = []
    for name, klass in zip(names, trades[:ON_OFFER], strict=False):
        role, says = _TRADES[klass]
        found.append({
            "key": name.casefold().replace(" ", "_"), "name": name, "character_class": klass,
            "ancestry": dice.choice(sorted(ANCESTRIES)), "role": role, "says": says,
            "quirk": dice.choice(_QUIRKS), "wage": WAGE * hero.level,
        })  # fmt: skip
    return found


def hands_view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.recruits import MAX_PARTY

    party = _party(session, campaign_id)
    return {
        "hands": for_hire(session, campaign_id),
        "hired": [
            {"id": one.id, "name": one.name, "wage": wage_of(one)} for one in party if wage_of(one)
        ],
        "party_full": len(party) >= MAX_PARTY,
    }


def _held(entries: list[Any], item: str) -> int:
    from dndllm26.game.inventory import parse_entry

    found = [parsed for one in entries if (parsed := parse_entry(str(one)))]
    return sum(count for name, count in found if name == item)


def not_theirs_to_give(character: Character, item: str, amount: int) -> None:
    """A hired hand's own gear stays theirs: it isn't given, dropped or sold for them. Nor is a blessing."""
    from dndllm26.game.treasury import identify

    if (gift := identify(item)) and gift.kind == "gift":
        raise ConflictError(
            f"The {gift.name} is part of {character.name} now. It can't be parted with."
        )
    own = (_sheet(character).get(HIRED) or {}).get("own", [])
    spare = _held(json.loads(character.inventory_json or "[]"), item) - _held(own, item)
    if own and _held(own, item) and amount > spare:
        raise ConflictError(f"That's {character.name}'s own, not yours.")


def hand_back(session: Session, campaign_id: int, hand: Character) -> None:
    """Whoever goes leaves behind what the hero lent them."""
    from dndllm26.game.inventory import apply_inventory_changes, parse_entry

    own = (_sheet(hand).get(HIRED) or {}).get("own", [])
    hero = next((one for one in _party(session, campaign_id) if one.role == "protagonist"), None)
    lent = []
    for entry in json.loads(hand.inventory_json or "[]"):
        name, count = parse_entry(str(entry)) or ("", 0)
        if name and (spare := count - _held(own, name)) > 0:
            lent.append(f"{spare} {name}")
    if hero is None or not lent:
        return
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), lent, []),
        ensure_ascii=False,
    )
    session.add(hero)


def _quiet(session: Session, campaign_id: int) -> None:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle

    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    _require_idle(session, campaign_id)


def take_on(session: Session, campaign_id: int, key: str) -> dict[str, str]:
    """Hire one of them: the first day is paid on the spot."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.holdings import pay
    from dndllm26.game.market import purse_copper
    from dndllm26.game.recruits import MAX_PARTY, enlist, tell

    _quiet(session, campaign_id)
    one = next((hand for hand in for_hire(session, campaign_id) if hand["key"] == key), None)
    if one is None:
        raise ValidationError("They've found other work. Look again.")
    party = _party(session, campaign_id)
    if len(party) >= MAX_PARTY:
        raise ConflictError(
            f"{MAX_PARTY} is as many as can travel together. Let somebody go first."
        )
    hero = next(member for member in party if member.role == "protagonist")
    if purse_copper(hero) < one["wage"] * 100:
        raise ConflictError(f"{one['name']} wants the first day's {one['wage']} gp in hand.")
    pay(hero, one["wage"])
    session.add(hero)
    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise ValidationError("There is no such campaign.")
    recruit = enlist(
        session, campaign, one["name"], one["ancestry"], one["character_class"],
        f"{one['name']} is {one['role']}, hired for {one['wage']} gp a day, and {one['quirk']}. "
        f"\"{one['says']}\"",
    )  # fmt: skip
    recruit.resources_json = json.dumps(
        {
            **_sheet(recruit),
            HIRED: {
                "wage": one["wage"],
                "since": current_time(session, campaign_id)[0],
                "own": json.loads(recruit.inventory_json or "[]"),
            },
        }
    )
    session.add(recruit)
    note = (
        f"{one['name']}, {one['role']} ({one['ancestry']} {one['character_class']}), joins you for "
        f"{one['wage']} gp a day, the first one paid."
    )
    tell(session, campaign_id, note)
    session.commit()
    return {"note": note}


def let_go(session: Session, campaign_id: int, character_id: int) -> dict[str, str]:
    """No hard feelings: the day is paid for."""
    from dndllm26.game.recruits import dismiss

    _quiet(session, campaign_id)
    hand = session.get(Character, character_id)
    if hand is None or hand.campaign_id != campaign_id or not wage_of(hand):
        raise ValidationError("Nobody by that name works for you.")
    name = hand.name
    dismiss(session, campaign_id, name)
    session.commit()
    return {"note": f"{name} shakes your hand and goes."}


def wages(session: Session, campaign_id: int, before: int, day: int) -> None:
    """The mornings since `before`: everybody hired draws a day's wage, or goes. No commit."""
    from dndllm26.game.holdings import pay
    from dndllm26.game.market import purse_copper
    from dndllm26.game.recruits import dismiss, tell

    party = _party(session, campaign_id)
    hero = next((one for one in party if one.role == "protagonist"), None)
    hands = [one for one in party if wage_of(one)]
    if hero is None or not hands:
        return
    paid, total = [], 0
    for hand in hands:
        owed = wage_of(hand) * (day - before)
        if purse_copper(hero) < owed * 100:
            name = hand.name
            dismiss(session, campaign_id, name)
            tell(
                session,
                campaign_id,
                f"{name} looks into your empty purse, shrugs, and goes to find other work.",
            )
            continue
        pay(hero, owed)
        session.add(hero)
        paid.append(hand.name.split()[0])
        total += owed
    if paid:
        _wages_told(session, campaign_id, " and ".join(paid), total, day - before)
    session.flush()


_WAGES = re.compile(r"^Wages for (?P<who>.+?)(?:, (?P<days>\d+) days)?: (?P<gold>[\d,]+) gp\.$")


def _wages_told(session: Session, campaign_id: int, who: str, gold: int, days: int) -> None:
    """A fortnight's wages are one line, and not fourteen."""
    from dndllm26.game.recruits import tell

    for turn in session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id).order_by(col(Turn.id).desc()).limit(40)
    ).all():
        if turn.speaker != "System":
            break
        said = _WAGES.match(turn.content)
        if said and said["who"] == who:
            days += int(said["days"] or 1)
            gold += int(said["gold"].replace(",", ""))
            turn.content = f"Wages for {who}, {days} days: {gold:,} gp."
            session.add(turn)
            return
    many = f", {days} days" if days > 1 else ""
    tell(session, campaign_id, f"Wages for {who}{many}: {gold:,} gp.")

"""The way back from the dead that money buys (2024 rules, Spellcasting Services): a temple casts
Raise Dead within ten days, or Resurrection long after, for the service and the diamond. The hero
pays for a friend out of the purse; when it's the hero who lies there, those who worked for them sell
what it takes of what they owned. Whoever comes back has 1 HP and 4 off every d20 test, one less
after each long rest."""

from __future__ import annotations

import itertools
import json
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, FallenHero, GameEvent, Turn, WorldState
from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes, parse_entry

DAYS_FRESH = 10  # Raise Dead reaches no further back
RAISE, RESURRECT = ("Raise Dead", 2500), ("Resurrection", 21000)  # 2,000 + 500 and 20,000 + 1,000
ORDEAL = 4
CONDITION = "raised"
JOURNEY = 2  # days until the body has been fetched and carried in


def _day_of(session: Session, campaign_id: int, dead: FallenHero) -> int:
    told = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock",
               col(GameEvent.created_at) <= dead.died_at)
        .order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    return int(json.loads(told).get("day", 1)) if told else 1


def _purse(member: Character) -> int:
    found = [parse_entry(str(one)) for one in json.loads(member.inventory_json or "[]")]
    return (
        sum(one[1] * COIN_VALUES[one[0]] for one in found if one and one[0] in COIN_VALUES) // 100
    )


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())


def _to_sell(session: Session, campaign_id: int, short: int) -> list[Any] | None:
    """The businesses whose sale brings in what is short, with as little as can be left over."""
    from dndllm26.game.holdings import _sells_for, owned

    if short <= 0:
        return []
    held = [(one, _sells_for(one, bad)) for one, bad in owned(session, campaign_id)][:12]
    ways = (
        way for size in range(1, len(held) + 1) for way in itertools.combinations(held, size)
        if sum(price for _one, price in way) >= short
    )  # fmt: skip
    best = min(ways, key=lambda way: (sum(price for _one, price in way), len(way)), default=None)
    return list(best) if best else None


def _here(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import settled

    return settled(session, campaign_id) and not active_encounter(session, campaign_id)


def _spell_for(session: Session, campaign_id: int, dead: FallenHero) -> tuple[str, int]:
    from dndllm26.game.clock import current_time

    gone = current_time(session, campaign_id)[0] - _day_of(session, campaign_id, dead)
    return RAISE if gone + JOURNEY <= DAYS_FRESH else RESURRECT


def temple_options(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    from dndllm26.game.history import fallen_heroes, needs_successor

    fallen = fallen_heroes(session, campaign_id)
    if not fallen:
        return []
    party = _party(session, campaign_id)
    coins = sum(_purse(member) for member in party)
    names = {member.name.casefold() for member in party}
    alone = needs_successor(session, campaign_id)
    if alone:
        fallen = [one for one in fallen if one.role == "protagonist"][-1:]
    elif not _here(session, campaign_id):
        return []
    options = []
    for dead in fallen:
        if dead.name.casefold() in names:
            continue
        spell, price = _spell_for(session, campaign_id, dead)
        selling = _to_sell(session, campaign_id, price - coins) if alone else []
        can = selling is not None if alone else coins >= price
        if not alone and not can:
            continue  # a price nobody has isn't an offer; the fallen hero gets to hear it
        options.append(
            {"fallen_id": dead.id, "name": dead.name, "caster_id": 0, "caster": "The temple",
             "cost": f"{price:,} gp", "spell": spell, "can": can,
             "note": _note(dead, spell, price, coins, selling, alone=alone)}
        )  # fmt: skip
    return options


def _note(dead: FallenHero, spell: str, price: int, coins: int, selling: list[Any] | None,
          *, alone: bool) -> str:  # fmt: skip
    ordeal = f"{dead.name} wakes with 1 HP and −{ORDEAL} to every d20 roll, one less after each long rest."
    if not alone:
        return f"The temple casts {spell} for {price:,} gp, diamond included. {ordeal}"
    if selling is None:
        return (
            f"A temple would cast {spell} for {price:,} gp, diamond included, and all that is left "
            f"behind wouldn't fetch that."
        )
    sold = " and ".join(f"{one.title} ({price:,} gp)" for one, price in selling)
    paid = f"Your people sell {sold} to pay for it. " if sold else "Your friends pay for it. "
    return f"A temple casts {spell} for {price:,} gp, diamond included. {paid}{ordeal}"


def _last_town(session: Session, campaign_id: int) -> str:
    from dndllm26.game.progression import _IN_TOWN, _NOBODY_THERE
    from dndllm26.game.traders import _of_place

    for told in session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated")
        .order_by(col(GameEvent.id).desc())
        .limit(200)
    ).all():
        place = str(json.loads(told or "{}").get("location") or "")
        if (_IN_TOWN.search(place) or _of_place(place)) and not _NOBODY_THERE.search(place):
            return place
    return ""


def bring_back(
    session: Session, campaign_id: int, dead: FallenHero, *, inventory: list[str]
) -> Character:
    """The sheet as it was, at 1 HP. No commit."""
    sheet = json.loads(dead.sheet_json or "{}")
    has_hero = any(one.role == "protagonist" for one in _party(session, campaign_id))
    back = Character(
        campaign_id=campaign_id,
        name=dead.name,
        ancestry=dead.ancestry,
        character_class=dead.character_class,
        role="companion" if dead.role == "protagonist" and has_hero else dead.role,
        level=dead.level,
        backstory=dead.backstory,
        **{
            field: sheet[field]
            for field in (
                "strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma",
                "max_hp", "armor_class", "speed",
            )
            if field in sheet
        },
        current_hp=1,
        inventory_json=json.dumps(inventory, ensure_ascii=False),
        skills_json=json.dumps(sheet.get("skills") or []),
        saves_json=json.dumps(sheet.get("saves") or []),
        spells_json=json.dumps(sheet.get("spells") or []),
        resources_json=json.dumps(sheet.get("resources") or {}),
        conditions_json="[]",
    )  # fmt: skip
    session.add(back)
    session.delete(dead)
    return back


def _left_on_them(dead: FallenHero) -> list[str]:
    """Captors and robbers keep what they took; a beast has no use for a purse."""
    if dead.cause.startswith(("Died of wounds as a captive", "Robbed")):
        return []
    return [str(one) for one in json.loads(dead.sheet_json or "{}").get("inventory") or []]


def _take(party: list[Character], gold: int) -> None:
    """From the hero's purse first, then from the others'."""
    from dndllm26.game.holdings import pay

    for member in sorted(party, key=lambda one: one.role != "protagonist"):
        part = min(gold, _purse(member))
        if part > 0:
            pay(member, part)
            gold -= part


def raise_the_dead(session: Session, campaign_id: int, fallen_id: int) -> str:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.holdings import SOLD
    from dndllm26.game.history import needs_successor
    from dndllm26.game.progression import _require_idle

    _require_idle(session, campaign_id)
    dead = session.get(FallenHero, fallen_id)
    if dead is None or dead.campaign_id != campaign_id:
        raise NotFoundError("That hero is not among this campaign's fallen.")
    offer = next(
        (one for one in temple_options(session, campaign_id) if one["fallen_id"] == fallen_id), None
    )
    if offer is None:
        raise ConflictError("There's no temple here that could do that, or not enough gold for it.")
    if not offer["can"]:
        raise ConflictError(offer["note"])
    alone = needs_successor(session, campaign_id)
    spell, price = _spell_for(session, campaign_id, dead)
    party = _party(session, campaign_id)
    coins = min(price, sum(_purse(member) for member in party))
    selling = _to_sell(session, campaign_id, price - coins) or [] if alone else []
    _take(party, coins)
    for one, _price in selling:
        add_event(session, campaign_id, SOLD, {"key": one.key})
    left = coins + sum(one[1] for one in selling) - price
    pack = _left_on_them(dead)
    if left > 0:
        pack = apply_inventory_changes(pack, [f"{left} gp"], [])
    fell_at, name = dead.place, dead.name
    back = bring_back(session, campaign_id, dead, inventory=pack)
    from dndllm26.game.armor import armor_class_for

    back.armor_class = armor_class_for(back)
    resources = json.loads(back.resources_json or "{}")
    resources[CONDITION] = ORDEAL
    resources.pop("exhaustion", None)
    back.resources_json = json.dumps(resources)
    back.conditions_json = json.dumps([CONDITION])
    session.flush()
    sold = " and ".join(one.title for one, _price in selling)
    paid = (
        f"{sold} {'were' if len(selling) > 1 else 'was'} sold to pay for it"
        if sold
        else "it is paid for"
    )
    message = (
        f"{'Two days later' if alone else 'An hour later'}, by candlelight, {name} opens their eyes in the "
        f"temple. {spell} cost {price:,} gp, and {paid}. {name} has 1 HP, and −{ORDEAL} on every d20 "
        "roll until rested: one less after each long rest."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=message))
    if alone:
        _wake(session, campaign_id, name, fell_at, spell, sold)
    add_event(session, campaign_id, "revived",
              {"name": name, "spell": spell, "at": fell_at, "sold": sold, "price": price})  # fmt: skip
    award_deeds(session, campaign_id)
    session.commit()
    return message


def _wake(
    session: Session, campaign_id: int, name: str, fell_at: str, spell: str, sold: str
) -> None:
    """The story goes on in the temple, two days on."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import _set, current_time
    from dndllm26.game.fatigue import mark_rested

    town = _last_town(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    state.current_location = f"The temple near {town}" if town else "The temple"
    state.active_objective = "Get back on your feet."
    choices = [
        "I sit up. Who found me, and what happened after I fell?",
        "I thank the priest and ask for something to eat.",
        "I rest here until I'm strong again.",
    ]
    state.choices_json = json.dumps(choices)
    facts = [str(one) for one in json.loads(state.facts_json or "[]")]
    facts.append(
        f"{name} died at {fell_at}. Their people carried the body to the temple, which cast {spell}"
        + (f"; {sold} had to be sold for it." if sold else ".")
    )
    state.facts_json = json.dumps(facts[-20:], ensure_ascii=False)
    session.add(state)
    day = current_time(session, campaign_id)[0] + JOURNEY
    _set(session, campaign_id, day, "evening")
    mark_rested(session, campaign_id, day)
    add_event(session, campaign_id, "choices_updated",
              {"location": state.current_location, "choices": choices})  # fmt: skip


def first_waking(session: Session, campaign_id: int) -> str:
    """For the GM, in the first scene after the hero came back: it was death, and not a bad wound."""
    revived = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "revived")
        .order_by(col(GameEvent.id).desc())
    ).first()
    told = json.loads(revived.payload_json or "{}") if revived else {}
    if revived is None or not told.get("spell"):
        return ""
    since = session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id, Turn.speaker == "DM",
            col(Turn.created_at) > revived.created_at,
        )
    ).first()  # fmt: skip
    if since is not None:
        return ""
    sold = (
        f" {told['sold']} had to be sold to pay the {told['price']:,} gp."
        if told.get("sold")
        else ""
    )
    return (
        f"{told['name']} was dead: fell at {told.get('at')}, was carried here, and has just been called back by "
        f"the temple's {told['spell']}.{sold} Whoever speaks says so plainly, dead and not wounded, and tells "
        "what became of the body and who brought it."
    )


def raised_penalty(hero: Any) -> int:
    """What coming back from the dead still takes off a d20 test."""
    try:
        return max(0, min(ORDEAL, int(json.loads(hero.resources_json or "{}").get(CONDITION) or 0)))
    except (AttributeError, TypeError, ValueError):
        return 0

"""Handing things around the party between fights."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes, parse_entry


def _count(character: Character, item: str) -> int:
    """How many of this item (or, for coin, how much in that coin's value) they carry."""
    total = 0
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if not parsed:
            continue
        name, amount = parsed
        if item in COIN_VALUES and name in COIN_VALUES:
            total += amount * COIN_VALUES[name]
        elif name == item:
            total += amount
    return total // COIN_VALUES[item] if item in COIN_VALUES else total


def _label(item: str, amount: int) -> str:
    if item in COIN_VALUES:
        return f"{amount} {item}"
    return item if amount == 1 else f"{amount} {item}s"


def give_item(
    session: Session, campaign_id: int, giver_id: int, receiver_id: int, item: str, amount: int
) -> None:
    from dndllm26.game.combat import active_encounter

    giver = session.get(Character, giver_id)
    receiver = session.get(Character, receiver_id)
    if (
        giver is None
        or receiver is None
        or giver.campaign_id != campaign_id
        or receiver.campaign_id != campaign_id
    ):
        raise ConflictError("Both heroes need to be in this party.")
    if giver.id == receiver.id:
        raise ConflictError("Choose someone else to give it to.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Hand things around between fights.")
    item = " ".join(item.casefold().split())
    if amount < 1:
        raise ValidationError("Give at least one.")
    if _count(giver, item) < amount:
        raise ValidationError(f"{giver.name} doesn't have that many.")
    from dndllm26.game.hirelings import not_theirs_to_give

    not_theirs_to_give(giver, item, amount)
    entry = f"{amount} {item}"
    giver.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(giver.inventory_json or "[]"), [], [entry])
    )
    receiver.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(receiver.inventory_json or "[]"), [entry], [])
    )
    session.add_all([giver, receiver])
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{giver.name} gives {receiver.name} {_label(item, amount)}.",
        )
    )
    if giver.role == "protagonist":
        from dndllm26.game.bonds import a_gift

        a_gift(session, campaign_id, receiver_id, item)
    session.commit()


def drop_item(
    session: Session, campaign_id: int, character_id: int, item: str, amount: int
) -> None:
    """Leave something behind for good (junk, a burden), between fights."""
    from dndllm26.game.combat import active_encounter

    hero = session.get(Character, character_id)
    if hero is None or hero.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this party.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Sort your pack between fights.")
    item = " ".join(item.casefold().split())
    if amount < 1:
        raise ValidationError("Leave at least one.")
    if _count(hero, item) < amount:
        raise ValidationError(f"{hero.name} doesn't have that many.")
    from dndllm26.game.hirelings import not_theirs_to_give

    not_theirs_to_give(hero, item, amount)
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [], [f"{amount} {item}"])
    )
    session.add(hero)
    label = f"{amount} {item}" if amount == 1 or item in COIN_VALUES else _label(item, amount)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{hero.name} leaves behind {label}.",
        )
    )
    session.commit()

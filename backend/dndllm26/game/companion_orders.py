"""Orders for companions in a fight.

- all_out (the default): they use their spells and class powers as they see fit.
- hold_magic: they fight with weapons and cantrips and keep their spell slots for later,
  healing only someone who has dropped to 0 HP.
"""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn

ORDERS = {
    "all_out": "Go all out",
    "hold_magic": "Hold their magic",
}


def orders_of(character: Character | None) -> str:
    if character is None:
        return "all_out"
    value = json.loads(character.resources_json or "{}").get("orders")
    return value if value in ORDERS else "all_out"


def holding_magic(character: Character | None) -> bool:
    return orders_of(character) == "hold_magic"


def set_orders(session: Session, campaign_id: int, character_id: int, orders: str) -> Character:
    if orders not in ORDERS:
        raise ValidationError("Choose go all out or hold their magic.")
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That companion is not in this campaign.")
    if character.role == "protagonist":
        raise ConflictError("You give your own orders as you play.")
    resources = json.loads(character.resources_json or "{}")
    resources["orders"] = orders
    character.resources_json = json.dumps(resources)
    session.add(character)
    note = (
        f"{character.name} will keep their spells in reserve, healing only someone who falls."
        if orders == "hold_magic"
        else f"{character.name} will use everything they have."
    )
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=f"Orders: {note}"))
    session.commit()
    return character

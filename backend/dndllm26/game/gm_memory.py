"""What the GM remembers between turns (the established facts), as the player can correct it.

Local models sometimes record something wrong. The player can strike a fact out or add a
reminder; the GM sees the corrected list from the next turn on."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import now_utc
from dndllm26.game.campaigns import add_event, get_or_create_world_state

MAX_FACTS = 20
MAX_FACT_LENGTH = 160


def edit_facts(session: Session, campaign_id: int, *, add: str = "", remove: str = "") -> list[str]:
    add = " ".join(add.split())[:MAX_FACT_LENGTH]
    remove = " ".join(remove.split()).casefold()
    if not add and not remove:
        raise ValidationError("Say which fact to add or strike out.")
    state = get_or_create_world_state(session, campaign_id)
    facts = [str(fact) for fact in json.loads(state.facts_json or "[]")]
    if remove:
        facts = [fact for fact in facts if fact.casefold() != remove]
    if add:
        facts = [fact for fact in facts if fact.casefold() != add.casefold()] + [add]
    facts = facts[-MAX_FACTS:]
    state.facts_json = json.dumps(facts, ensure_ascii=False)
    state.updated_at = now_utc()
    session.add(state)
    add_event(session, campaign_id, "facts_edited", {"added": add, "removed": remove})
    session.commit()
    return facts


def forget_person(session: Session, campaign_id: int, name: str) -> None:
    """Strike someone the GM recorded by mistake from its memory and from the People list."""
    from sqlmodel import select

    from dndllm26.db.models import NpcMemory

    key = " ".join(name.split()).casefold()
    if not key:
        raise ValidationError("Say who to forget.")
    for memory in session.exec(select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)).all():
        if memory.name.casefold() == key:
            session.delete(memory)
    state = get_or_create_world_state(session, campaign_id)
    known = [str(entry) for entry in json.loads(state.npcs_json or "[]")]
    kept = [
        entry
        for entry in known
        if entry.casefold() != key and not entry.casefold().startswith((key + " ", key + ","))
    ]
    state.npcs_json = json.dumps(kept, ensure_ascii=False)
    session.add(state)
    add_event(session, campaign_id, "npc_forgotten", {"name": name.strip()[:80]})
    session.commit()

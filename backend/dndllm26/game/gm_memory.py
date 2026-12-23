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

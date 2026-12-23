"""What the GM remembers between turns (the established facts), as the player can correct it.

Local models sometimes record something wrong. The player can strike a fact out or add a
reminder; the GM sees the corrected list from the next turn on."""

from __future__ import annotations

import re

import json

from sqlmodel import Session

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import now_utc
from dndllm26.game.campaigns import add_event, get_or_create_world_state

MAX_FACTS = 20
MAX_FACT_LENGTH = 160


PIN_EVENT = "pinned_facts"
RULED_FACT_EVENT = "ruled_fact"


def rule_fact(session: Session, campaign_id: int, text: str) -> None:
    """A fact the rules settled (a surrender, a defeat). The GM's next scene can't drop it."""
    add_event(session, campaign_id, RULED_FACT_EVENT, {"text": text[:MAX_FACT_LENGTH]})


def ruled_since_last_scene(session: Session, campaign_id: int) -> list[str]:
    from sqlmodel import col, select

    from dndllm26.db.models import GameEvent

    last_scene = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "dm_response")
        .order_by(col(GameEvent.id).desc())
    ).first()
    return [
        str(json.loads(payload).get("text", ""))
        for payload in session.exec(
            select(GameEvent.payload_json)
            .where(
                GameEvent.campaign_id == campaign_id,
                GameEvent.event_type == RULED_FACT_EVENT,
                GameEvent.id > (last_scene or 0),
            )
            .order_by(col(GameEvent.id))
        ).all()
    ]


MAX_PINS = 5


def pinned_facts(session: Session, campaign_id: int) -> list[str]:
    from sqlmodel import col, select

    from dndllm26.db.models import GameEvent

    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == PIN_EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return [str(fact) for fact in json.loads(payload).get("facts", [])] if payload else []


def _set_pins(session: Session, campaign_id: int, pins: list[str]) -> None:
    add_event(session, campaign_id, PIN_EVENT, {"facts": pins})


_FILLER = frozenset(
    "is are was were remains remain now still has have had been the a an very".split()
)


def _gist(fact: str) -> str:
    words = re.findall(r"[\w']+", fact.casefold())
    return " ".join(word for word in words if word not in _FILLER)


def collapse_similar(facts: list[str]) -> list[str]:
    """'The patrol is erratic' then 'The patrol remains erratic': keep only the newest wording,
    so the GM's memory isn't filled with the same fact told twice."""
    newest: dict[str, int] = {}
    for index, fact in enumerate(facts):
        newest[_gist(fact) or fact.casefold()] = index
    return [
        fact for index, fact in enumerate(facts) if newest[_gist(fact) or fact.casefold()] == index
    ]


def keep_pinned(session: Session, campaign_id: int, facts: list[str]) -> list[str]:
    """Pinned facts stay in the GM's memory however many new ones arrive; the oldest unpinned
    facts make room for them."""
    facts = collapse_similar(facts)
    pins = pinned_facts(session, campaign_id)
    if not pins:
        return facts[-MAX_FACTS:]
    pinned = {pin.casefold() for pin in pins}
    rest = [fact for fact in facts if fact.casefold() not in pinned]
    return pins + rest[-(MAX_FACTS - len(pins)) :]


def edit_facts(
    session: Session,
    campaign_id: int,
    *,
    add: str = "",
    remove: str = "",
    pin: str = "",
    unpin: str = "",
) -> list[str]:
    add = " ".join(add.split())[:MAX_FACT_LENGTH]
    remove = " ".join(remove.split()).casefold()
    pin = " ".join(pin.split()).casefold()
    unpin = " ".join(unpin.split()).casefold()
    if not (add or remove or pin or unpin):
        raise ValidationError("Say which fact to add or strike out.")
    state = get_or_create_world_state(session, campaign_id)
    facts = [str(fact) for fact in json.loads(state.facts_json or "[]")]
    pins = pinned_facts(session, campaign_id)
    if remove or unpin:
        gone = remove or unpin
        if any(existing.casefold() == gone for existing in pins):
            pins = [existing for existing in pins if existing.casefold() != gone]
            _set_pins(session, campaign_id, pins)
    if pin:
        match = next((fact for fact in facts if fact.casefold() == pin), None)
        if match is None:
            raise ValidationError("That fact isn't in the GM's memory.")
        if not any(existing.casefold() == pin for existing in pins):
            if len(pins) >= MAX_PINS:
                raise ValidationError(f"At most {MAX_PINS} facts can be pinned. Unpin one first.")
            pins = [*pins, match]
            _set_pins(session, campaign_id, pins)
    if remove:
        facts = [fact for fact in facts if fact.casefold() != remove]
    if add:
        facts = [fact for fact in facts if fact.casefold() != add.casefold()] + [add]
    facts = keep_pinned(session, campaign_id, facts)
    state.facts_json = json.dumps(facts, ensure_ascii=False)
    state.updated_at = now_utc()
    session.add(state)
    add_event(
        session,
        campaign_id,
        "facts_edited",
        {"added": add, "removed": remove, "pinned": pin, "unpinned": unpin},
    )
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

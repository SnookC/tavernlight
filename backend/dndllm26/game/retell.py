"""Retell and take back: the player asks the GM to tell the last scene again, or didn't mean that move.

Local models sometimes write a scene badly, and sometimes the game hears a purchase, a gift or a
quest where there was none. Everything goes back to how it was before the player's move: the story,
the packs and the purse, quests, the GM's memory, people's feelings, the clock, whatever was put on the
books. What stands is what the dice have said: a roll, a fight, a wound, a day of luck in business.
Taking those back would be cheating, and not at anybody else's cost.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from sqlmodel import Session, SQLModel, col, func, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    ActionRequest,
    Campaign,
    CampaignAdventure,
    Character,
    Encounter,
    FallenHero,
    GameEvent,
    NpcMemory,
    PendingRoll,
    Quest,
    Turn,
    WorldState,
)

SNAPSHOT_EVENT = "turn_snapshot"
# Whatever a move can change, beside the story and the events, which only grow.
_KEPT: tuple[type[SQLModel], ...] = (
    Campaign, Character, Quest, NpcMemory, CampaignAdventure, WorldState, FallenHero,
)  # fmt: skip
_AT_PLAY = (
    "bones",
    "bout",
    "feast_contest",
    "chart_hole",
    "chart_found",
    "bond_done",
    "chase_over",
    "ship",
    "journey",
    "hunt",
    "realm",
    "worlds",
    "crime",
)  # money and luck in evening/
ROAD_NOTE = "Encounter check:"
# The game rolls dice of its own: for a venture, a week's takings, a night in the wild, a potion.
_DICE_SPOKE = re.compile(
    r"\bd\d+: \d|\bon a d\d+\b|week's takings|\bhit (?:die|dice)\b|\brolls?\b|\bA good day at\b",
    re.I,
)


def _max_id(session: Session, model, campaign_id: int) -> int:
    return int(
        session.exec(select(func.max(model.id)).where(model.campaign_id == campaign_id)).one() or 0
    )


def _rows(session: Session, model: Any, campaign_id: int) -> list[Any]:
    key = model.id if model is Campaign else model.campaign_id
    return list(session.exec(select(model).where(key == campaign_id)).all())


def _columns(model: Any) -> list[str]:
    return [column.key for column in model.__table__.columns]


def _key(model: Any) -> str:
    return next(column.key for column in model.__table__.primary_key.columns)


def _dump(row: Any) -> dict[str, Any]:
    values = {name: getattr(row, name) for name in _columns(type(row))}
    return {
        name: value.isoformat() if isinstance(value, datetime) else value
        for name, value in values.items()
    }


def _load(model: Any, data: dict[str, Any]) -> dict[str, Any]:
    return {
        name: datetime.fromisoformat(value) if name.endswith("_at") and value else value
        for name, value in data.items()
        if name in _columns(model)
    }


def snapshot_turn(session: Session, campaign_id: int, request_id: int) -> None:
    """Called as the player's move arrives, before anything of it is written."""
    from dndllm26.game.campaigns import add_event, get_or_create_world_state

    get_or_create_world_state(session, campaign_id)
    for older in session.exec(
        select(GameEvent).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == SNAPSHOT_EVENT
        )
    ).all():
        session.delete(older)  # only the latest move can be taken back
    add_event(
        session,
        campaign_id,
        SNAPSHOT_EVENT,
        {
            "request_id": request_id,
            "max_turn_id": _max_id(session, Turn, campaign_id),
            "max_encounter_id": _max_id(session, Encounter, campaign_id),
            "rows": {
                model.__name__: [_dump(row) for row in _rows(session, model, campaign_id)]
                for model in _KEPT
            },
        },
        action_request_id=request_id,
    )


def _latest_snapshot(session: Session, campaign_id: int) -> tuple[GameEvent, dict]:
    event = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == SNAPSHOT_EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if event is None:
        raise ConflictError("There's no move to tell again or take back yet.")
    snap = json.loads(event.payload_json)
    if "rows" not in snap:  # a snapshot from before 1.37
        raise ConflictError("That move was made before the last update, so it stands.")
    return event, snap


def _later_turns(session: Session, campaign_id: int, snap: dict) -> list[Turn]:
    return list(session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id, Turn.id > snap["max_turn_id"])
    ).all())  # fmt: skip


def why_it_stands(session: Session, campaign_id: int) -> str:
    """Why the last move can't be taken back, or "" when it can."""
    try:
        _check(session, campaign_id)
    except ConflictError as no:
        return no.message
    return ""


def _check(session: Session, campaign_id: int) -> tuple[GameEvent, dict, ActionRequest]:
    from dndllm26.game import one_life

    if one_life.vowed(session, campaign_id):
        raise ConflictError(one_life.STANDS)
    event, snap = _latest_snapshot(session, campaign_id)
    request = session.get(ActionRequest, int(snap["request_id"]))
    latest = session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .order_by(col(ActionRequest.id).desc())
    ).first()
    if latest is not None and latest.operation == "roll_resolution":
        raise ConflictError("The dice were rolled in that scene, so it stands.")
    if request is None or latest is None or latest.id != request.id:
        raise ConflictError("Only the most recent scene can be told again or taken back.")
    if session.exec(select(PendingRoll).where(PendingRoll.action_request_id == request.id)).first():
        raise ConflictError("The dice were rolled in that scene, so it stands.")
    if request.status != "complete":
        raise ConflictError("That scene hasn't finished yet.")
    if session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id, GameEvent.id > (event.id or 0),
            col(GameEvent.event_type).in_(_AT_PLAY),
        )
    ).first():  # fmt: skip
        raise ConflictError("The dice have been out in town since then, so that scene stands.")
    if _max_id(session, Encounter, campaign_id) != snap["max_encounter_id"]:
        raise ConflictError("A fight began in that scene, so it stands.")
    later = _later_turns(session, campaign_id, snap)
    if any(turn.speaker == "System" and turn.content.startswith(ROAD_NOTE) for turn in later):
        raise ConflictError("The dice were rolled for trouble on the road, so that scene stands.")
    if any(
        turn.speaker == "Roll" or (turn.speaker == "System" and _DICE_SPOKE.search(turn.content))
        for turn in later
    ):
        raise ConflictError("The dice have had their say in that scene, so it stands.")
    then = {one["id"]: one["current_hp"] for one in snap["rows"]["Character"]}
    if any(one.current_hp < then.get(one.id, 0) for one in _rows(session, Character, campaign_id)):
        raise ConflictError("Somebody was hurt in that scene, so it stands.")
    if len(_rows(session, FallenHero, campaign_id)) > len(snap["rows"]["FallenHero"]):
        raise ConflictError("Somebody died in that scene, so it stands.")
    return event, snap, request


def _put_back(session: Session, campaign_id: int, model: Any, saved: list[dict[str, Any]]) -> None:
    key = _key(model)
    now = {getattr(row, key): row for row in _rows(session, model, campaign_id)}
    for data in saved:
        values = _load(model, data)
        row = now.pop(values[key], None)
        if row is None:
            session.add(model(**values))
            continue
        for name, value in values.items():
            if getattr(row, name) != value:
                setattr(row, name, value)
        session.add(row)
    for extra in now.values():
        session.delete(extra)


def retell_last(session: Session, campaign_id: int) -> dict[str, str]:
    """Undo the last move, and return it to be sent again or changed."""
    event, snap, request = _check(session, campaign_id)
    later = _later_turns(session, campaign_id, snap)
    for model in _KEPT:
        _put_back(session, campaign_id, model, snap["rows"][model.__name__])
    session.flush()
    action = request.action_text
    with session.no_autoflush:
        request.player_turn_id = request.dm_turn_id = None
        session.add(request)
        session.flush()
        for one in session.exec(
            select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.id >= event.id)
        ).all():
            session.delete(one)
        for turn in later:
            session.delete(turn)
        session.flush()
        session.delete(request)
    session.commit()
    return {"action": action}


NOTE_EVENT = "retell_note"
MAX_NOTE = 300


def add_retell_note(session: Session, campaign_id: int, note: str) -> None:
    """What the player would like done differently in the retold scene (that scene only)."""
    from dndllm26.game.campaigns import add_event

    note = " ".join(note.split())[:MAX_NOTE]
    if note:
        add_event(session, campaign_id, NOTE_EVENT, {"text": note})
        session.commit()


def retell_note(session: Session, campaign_id: int) -> str:
    """The note for the scene being told now: given after the last scene, so it counts once."""
    last_scene = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "dm_response")
        .order_by(col(GameEvent.id).desc())
    ).first()
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == NOTE_EVENT,
            GameEvent.id > (last_scene or 0),
        )
        .order_by(col(GameEvent.id).desc())
    ).first()
    return str(json.loads(payload).get("text", "")) if payload else ""

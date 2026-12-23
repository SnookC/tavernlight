"""Retell: the player asks the GM to tell the last scene again.

Local models sometimes write a scene badly (the wrong voice, a muddle, the hero acting on their
own). If nothing but the telling changed in that scene, it can be told again: the story, the
GM's memory, people's feelings and the clock go back to how they were before the player's move,
and the same move is sent again. A scene where dice were rolled, a fight began, a quest moved, or
anyone's pack, health or level changed stands as it is: that would be a do-over, not a retelling.
"""

from __future__ import annotations

import json

from sqlmodel import Session, col, func, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    ActionRequest,
    Campaign,
    CampaignAdventure,
    Character,
    Encounter,
    GameEvent,
    NpcMemory,
    PendingRoll,
    Quest,
    Turn,
    WorldState,
)

SNAPSHOT_EVENT = "turn_snapshot"
_WORLD_FIELDS = (
    "current_location",
    "active_objective",
    "scene_summary",
    "choices_json",
    "facts_json",
    "npcs_json",
)
_HERO_FIELDS = (
    "inventory_json",
    "current_hp",
    "max_hp",
    "level",
    "conditions_json",
    "resources_json",
)
ROAD_NOTE = "Encounter check:"


def _max_id(session: Session, model, campaign_id: int) -> int:
    return int(
        session.exec(select(func.max(model.id)).where(model.campaign_id == campaign_id)).one() or 0
    )


def _heroes(session: Session, campaign_id: int) -> dict[str, dict]:
    return {
        str(hero.id): {field: getattr(hero, field) for field in _HERO_FIELDS}
        for hero in session.exec(select(Character).where(Character.campaign_id == campaign_id))
    }


def _progress(session: Session, campaign_id: int) -> list[int]:
    campaign = session.get(Campaign, campaign_id)
    adventure = session.get(CampaignAdventure, campaign_id)
    return [
        campaign.milestone_points if campaign else 0,
        adventure.current_position if adventure else -1,
    ]


def snapshot_turn(session: Session, campaign_id: int, request_id: int) -> None:
    """Called as the player's move arrives, before anything of it is written."""
    from dndllm26.game.campaigns import add_event, get_or_create_world_state

    state = get_or_create_world_state(session, campaign_id)
    for older in session.exec(
        select(GameEvent).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == SNAPSHOT_EVENT
        )
    ).all():
        session.delete(older)  # only the latest scene can be told again
    add_event(
        session,
        campaign_id,
        SNAPSHOT_EVENT,
        {
            "request_id": request_id,
            "max_turn_id": _max_id(session, Turn, campaign_id),
            "max_encounter_id": _max_id(session, Encounter, campaign_id),
            "max_quest_id": _max_id(session, Quest, campaign_id),
            "world": {field: getattr(state, field) for field in _WORLD_FIELDS},
            "heroes": _heroes(session, campaign_id),
            "progress": _progress(session, campaign_id),
            "off_plot": adventure.turns_off_plot
            if (adventure := session.get(CampaignAdventure, campaign_id))
            else None,
            "npcs": [
                {"name": npc.name, "attitude": npc.attitude, "notes_json": npc.notes_json}
                for npc in session.exec(
                    select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)
                )
            ],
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
    return event, json.loads(event.payload_json)


def retell_last(session: Session, campaign_id: int) -> dict[str, str]:
    """Undo the telling of the last scene and return the move to send again."""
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
    if _max_id(session, Encounter, campaign_id) != snap["max_encounter_id"]:
        raise ConflictError("A fight began in that scene, so it stands.")
    if (
        _max_id(session, Quest, campaign_id) != snap["max_quest_id"]
        or session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id,
                GameEvent.id > event.id,
                col(GameEvent.event_type).in_(
                    ["quest_completed", "quest_failed", "quest_started", "inspiration_awarded"]
                ),
            )
        ).first()
    ):
        raise ConflictError("A quest or Inspiration changed in that scene, so it stands.")
    later_turns = session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id, Turn.id > snap["max_turn_id"])
    ).all()
    if any(turn.speaker == "System" and turn.content.startswith(ROAD_NOTE) for turn in later_turns):
        raise ConflictError("The dice were rolled for trouble on the road, so that scene stands.")
    if _heroes(session, campaign_id) != snap["heroes"] or _progress(session, campaign_id) != list(
        snap["progress"]
    ):
        raise ConflictError(
            "Something already changed hands, health or level in that scene, so it stands."
        )
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    for field, value in snap["world"].items():
        setattr(state, field, value)
    session.add(state)
    adventure = session.get(CampaignAdventure, campaign_id)
    if adventure is not None and snap.get("off_plot") is not None:
        adventure.turns_off_plot = int(snap["off_plot"])
        session.add(adventure)
    for npc in session.exec(select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)).all():
        session.delete(npc)
    session.flush()
    for npc in snap["npcs"]:
        session.add(NpcMemory(campaign_id=campaign_id, **npc))
    action = request.action_text
    with session.no_autoflush:
        request.player_turn_id = request.dm_turn_id = None
        session.add(request)
        session.flush()
        for later in session.exec(
            select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.id >= event.id)
        ).all():
            session.delete(later)
        for turn in later_turns:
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

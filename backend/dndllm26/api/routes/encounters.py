from __future__ import annotations

from dataclasses import asdict
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from dndllm26.api.deps import get_resources
from dndllm26.api.schemas import CombatAction, validate_idempotency_key
from dndllm26.api.sse import SseEmitter, stream_headers
from dndllm26.core.resources import AppResources
from dndllm26.game.combat import prepare_combat_action
from dndllm26.game.campaigns import pending_roll_snapshot
from dndllm26.game.stunts import IMPROVISE, judge, question, rule


router = APIRouter(prefix="/campaigns/{campaign_id}/encounters", tags=["encounters"])


def _key(value: str | None) -> str:
    try:
        return validate_idempotency_key(value) if value else uuid4().hex
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{encounter_id}/actions/stream")
async def combat_action_stream(
    campaign_id: int,
    encounter_id: int,
    payload: CombatAction,
    request: Request,
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    resources: AppResources = Depends(get_resources),
) -> StreamingResponse:
    key = _key(idempotency_header)
    words = " ".join(payload.words.split())
    stunt = None
    if payload.action_id == IMPROVISE:
        with Session(resources.engine) as session:
            asked = question(session, campaign_id, encounter_id, key, words)
        if asked:  # nothing to ask when this very move was judged before
            found = await judge(resources.models, *asked, words)
            with Session(resources.engine) as session:
                stunt = rule(session, campaign_id, encounter_id, words, found, payload.target_id)
    with Session(resources.engine) as session:
        pending, replayed = prepare_combat_action(
            session,
            campaign_id=campaign_id,
            encounter_id=encounter_id,
            idempotency_key=key,
            action_id=payload.action_id,
            target_id=payload.target_id,
            destination_lane=payload.destination_lane,
            slot_level=payload.slot_level,
            also=payload.also,
            stunt=stunt,
            words=words,
        )
    emitter = SseEmitter(request.state.request_id, campaign_id)

    async def events():
        yield emitter.emit(
            "stream_started",
            {
                "operation": "combat_action",
                "operation_id": pending.action_request_id,
                "idempotency_key": key,
                "replayed": replayed,
            },
        )
        yield emitter.emit("roll_required", asdict(pending_roll_snapshot(pending)))
        yield emitter.emit("done", {"status": "roll_required", "authoritative_refresh": True})

    return StreamingResponse(
        events(), media_type="text/event-stream", headers=stream_headers(request.state.request_id)
    )

"""The speaking Game Master's endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from dndllm26.api.deps import get_session
from dndllm26.db.models import WorldState
from dndllm26.voice import VOICE_NAME, VoiceService, VoiceUnavailableError

router = APIRouter(prefix="/voice", tags=["voice"])


class SegmentsIn(BaseModel):
    campaign_id: int | None = None
    text: str = Field(max_length=20_000)


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    voice: str = Field(pattern=VOICE_NAME.pattern)
    speed: float = Field(default=1.0, ge=0.6, le=1.6)


def _service(request: Request) -> VoiceService:
    return request.app.state.voice


@router.get("/status")
def status(request: Request) -> dict[str, object]:
    return _service(request).status()


@router.post("/install", status_code=202)
def install(request: Request) -> dict[str, object]:
    service = _service(request)
    if service.status()["state"] != "missing_package":
        return service.status()
    service.start_install()
    return service.status()


@router.post("/download", status_code=202)
def download(request: Request) -> dict[str, object]:
    service = _service(request)
    if service.status()["state"] == "missing_package":
        raise HTTPException(status_code=409, detail="The voice add-on isn't installed.")
    service.start_download()
    return service.status()


@router.post("/segments")
def segments(
    payload: SegmentsIn, request: Request, session: Session = Depends(get_session)
) -> dict[str, object]:
    npcs = voice_cast(session, payload.campaign_id) if payload.campaign_id is not None else []
    return {"segments": _service(request).segments(payload.text, npcs)}


def voice_cast(session: Session, campaign_id: int) -> list[str]:
    """Everyone who may speak in the narration: known NPCs and the GM-run companions."""
    from dndllm26.db.models import Character

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    npcs = list(json.loads(state.npcs_json)) if state else []
    for companion in session.exec(
        select(Character).where(Character.campaign_id == campaign_id, Character.role == "companion")
    ).all():
        npcs.append(f"{companion.name}, {companion.ancestry} {companion.character_class}")
    return npcs


@router.post("/speak")
def speak(payload: SpeakIn, request: Request) -> Response:
    try:
        audio = _service(request).speak(payload.text, payload.voice, payload.speed)
    except VoiceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(
        content=audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"}
    )

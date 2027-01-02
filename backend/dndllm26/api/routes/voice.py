"""The speaking Game Master's endpoints."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from dndllm26.api.deps import get_session
from dndllm26.db.models import WorldState
from dndllm26.hearing import HearingService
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


def _ears(request: Request) -> HearingService:
    return request.app.state.hearing


@router.get("/hearing")
def hearing_status(request: Request) -> dict[str, object]:
    return _ears(request).status()


@router.post("/hearing/bring", status_code=202)
def bring_hearing(request: Request) -> dict[str, object]:
    """Whatever's still missing for it: the add-on first, then what it has learned."""
    ears = _ears(request)
    if ears.status()["state"] == "missing_package":
        ears.start_install()
    elif ears.status()["state"] in {"needs_download", "error"}:
        ears.start_download()
    return ears.status()


@router.post("/hear")
async def hear(
    request: Request, campaign_id: int | None = None, session: Session = Depends(get_session)
) -> dict[str, str]:
    """A few seconds of sound, and back comes what was said. The sound isn't kept."""
    people = voice_cast(session, campaign_id) if campaign_id is not None else []
    sound = await request.body()
    try:
        text = await asyncio.to_thread(_ears(request).hear, sound, people)
    except VoiceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"text": text}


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
    words = _he_or_she(session, payload.campaign_id, npcs) if payload.campaign_id is not None else {}  # fmt: skip
    return {"segments": _service(request).segments(payload.text, npcs, campaign=payload.campaign_id, genders=words)}  # fmt: skip


def _he_or_she(session: Session, campaign_id: int, npcs: list[str]) -> dict[str, str]:
    """What the game knows of them, from the adventure and from what has been told."""
    from dndllm26.game.pronouns import he_or_she
    from dndllm26.game.story_people import words_of

    names = [one.partition(",")[0].partition("(")[0].partition(" - ")[0].strip() for one in npcs]
    told = {**dict(he_or_she(session, campaign_id, names)), **dict(words_of(session, campaign_id))}
    told |= {
        name: "she" if "(a woman)" in line else "he"
        for name, line in zip(names, npcs, strict=True) if "(a woman)" in line or "(a man)" in line
    }  # fmt: skip
    return {name: "f" if word == "she" else "m" for name, word in told.items() if word in {"he", "she"}}  # fmt: skip


def voice_cast(session: Session, campaign_id: int) -> list[str]:
    """Everyone who may speak in the narration: known NPCs and the GM-run companions."""
    from dndllm26.db.models import Character

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    npcs = list(json.loads(state.npcs_json)) if state else []
    for companion in session.exec(
        select(Character).where(Character.campaign_id == campaign_id, Character.role == "companion")
    ).all():
        npcs.append(f"{companion.name}, {companion.ancestry} {companion.character_class}")
    return [*npcs, *_of_the_story(session, campaign_id, npcs)]


def _of_the_story(session: Session, campaign_id: int, known: list[str]) -> list[str]:
    """Whoever the adventure brings along has a voice from their first word on."""
    from dndllm26.db.models import CampaignAdventure
    from dndllm26.game.behind import story_behind
    from dndllm26.game.stories import story_of

    link = session.get(CampaignAdventure, campaign_id)
    people: dict[str, str] = {}
    if link is not None and (story := story_of(link.document_id)):
        for line in (one for part in story.parts for one in part.people if " and " not in one.partition(" - ")[0]):  # fmt: skip
            people.setdefault(line.partition(" - ")[0], line)
    elif behind := story_behind(session, campaign_id):
        people = {line.partition(" (")[0]: line.partition("; talks like this")[0] for line in behind.people}  # fmt: skip
    told = " ".join(known).casefold()
    return [line for name, line in people.items() if name.casefold() not in told]


@router.post("/speak")
def speak(payload: SpeakIn, request: Request) -> Response:
    try:
        audio = _service(request).speak(payload.text, payload.voice, payload.speed)
    except VoiceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(
        content=audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"}
    )

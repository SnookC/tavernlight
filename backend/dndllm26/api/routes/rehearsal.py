"""The storyteller's rehearsals: begin one, watch it, end it, and read what came of it."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from dndllm26.api.deps import get_resources
from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.core.resources import AppResources
from dndllm26.rehearsal.night import Rehearsals
from dndllm26.rehearsal.pairs import Choice

router = APIRouter(prefix="/rehearsal", tags=["rehearsal"])


class StartIn(BaseModel):
    minutes: int = Field(ge=5, le=720)


class AuditionIn(BaseModel):
    model: str = Field(min_length=1, max_length=200)


class JudgeIn(BaseModel):
    better: Choice


class LessonIn(BaseModel):
    on: bool


def _rehearsals(resources: AppResources = Depends(get_resources)) -> Rehearsals:
    if resources.rehearsals is None:
        raise ConflictError("There are no rehearsals here.")
    return resources.rehearsals


@router.get("")
async def look(rehearsals: Rehearsals = Depends(_rehearsals)) -> dict[str, Any]:
    return rehearsals.view()


@router.post("/start", status_code=202)
async def start(payload: StartIn, rehearsals: Rehearsals = Depends(_rehearsals)) -> dict[str, Any]:
    await rehearsals.start(payload.minutes)
    return rehearsals.view()


@router.post("/audition", status_code=202)
async def audition(
    payload: AuditionIn, rehearsals: Rehearsals = Depends(_rehearsals)
) -> dict[str, Any]:
    """Another storyteller that's installed tells the same scenes as yours."""
    await rehearsals.start(90, payload.model)
    return rehearsals.view()


@router.post("/stop")
async def stop(rehearsals: Rehearsals = Depends(_rehearsals)) -> dict[str, Any]:
    await rehearsals.stop()
    return rehearsals.view()


@router.get("/report")
async def report(rehearsals: Rehearsals = Depends(_rehearsals)) -> Response:
    told = rehearsals.last_report()
    if not told:
        raise NotFoundError("There hasn't been a rehearsal yet.")
    return Response(
        told, media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="rehearsal-report.md"'},
    )  # fmt: skip


@router.get("/evenings/{number}")
async def evening(number: int, rehearsals: Rehearsals = Depends(_rehearsals)) -> dict[str, Any]:
    """One of the stories that it has played."""
    told = rehearsals.evenings.read(number)
    if told is None:
        raise NotFoundError("That evening isn't on the shelf any more.")
    return told


@router.post("/pairs/{number}")
async def judge(
    number: int, payload: JudgeIn, rehearsals: Rehearsals = Depends(_rehearsals)
) -> dict[str, Any]:
    """Which of the two scenes is better."""
    told = rehearsals.judge(number, payload.better)
    if told is None:
        raise NotFoundError("Those two scenes aren't there any more.")
    return told


@router.patch("/lessons/{number}")
async def lesson(
    number: int, payload: LessonIn, rehearsals: Rehearsals = Depends(_rehearsals)
) -> dict[str, Any]:
    if not 0 <= number < len(rehearsals.book.lessons):
        raise NotFoundError("There's no such lesson.")
    rehearsals.book.set_on(number, payload.on)
    return rehearsals.view()

"""The game's own AI: is there one, which suits this PC, and how far along it is."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from dndllm26.api.deps import get_resources
from dndllm26.core.errors import ConflictError
from dndllm26.core.resources import AppResources
from dndllm26.storyteller.service import Storyteller

router = APIRouter(prefix="/storyteller", tags=["storyteller"])


class BringIn(BaseModel):
    choice: str = Field(max_length=20)
    own_engine: bool = False


def _storyteller(resources: AppResources = Depends(get_resources)) -> Storyteller:
    if resources.storyteller is None:
        raise ConflictError("The game is still starting.")
    return resources.storyteller


@router.get("")
async def look(storyteller: Storyteller = Depends(_storyteller)) -> dict[str, Any]:
    return await storyteller.view()


@router.post("/bring", status_code=202)
async def bring(
    payload: BringIn, storyteller: Storyteller = Depends(_storyteller)
) -> dict[str, Any]:
    await storyteller.bring(payload.choice, own_engine=payload.own_engine)
    return await storyteller.view()


@router.post("/back")
async def back(storyteller: Storyteller = Depends(_storyteller)) -> dict[str, Any]:
    await storyteller.go_back()
    return await storyteller.view()


@router.post("/halt")
async def halt(storyteller: Storyteller = Depends(_storyteller)) -> dict[str, Any]:
    await storyteller.halt()
    return await storyteller.view()

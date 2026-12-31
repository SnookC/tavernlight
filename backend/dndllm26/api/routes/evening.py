from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session

from dndllm26.api.deps import get_session
from dndllm26.game import charts, nemesis
from dndllm26.game.delves import sealed
from dndllm26.game.evening import bones, feasts, pit, town

router = APIRouter(prefix="/campaigns/{campaign_id}", tags=["evening"])


class BonesRequest(BaseModel):
    """One thing done at the dice table."""

    do: Literal["deal", "roll", "stand", "read", "raise", "palm", "call", "leave"]
    who: str = Field(default="", max_length=40)
    stake: int = Field(default=0, ge=0, le=100_000)
    face: int = Field(default=0, ge=0, le=6)


class BoutRequest(BaseModel):
    bet: int = Field(default=0, ge=0, le=100_000)


class ContestRequest(BaseModel):
    contest: int = Field(ge=0, le=1)
    how: Literal["steady", "all_out"] = "steady"


class NemesisRequest(BaseModel):
    """Ask around where they are, or stand before the door and call them out."""

    do: Literal["ask", "call_out"]


@router.post("/nemesis")
def an_old_score(
    campaign_id: int, payload: NemesisRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    if payload.do == "ask":
        return {"note": nemesis.ask_around(session, campaign_id)}
    return {"note": nemesis.call_out(session, campaign_id)}


class HoleRequest(BaseModel):
    map: str = Field(max_length=120)
    x: int = Field(ge=0, le=20)
    y: int = Field(ge=0, le=20)


@router.post("/dig")
def dig_here(
    campaign_id: int, payload: HoleRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": charts.dig(session, campaign_id, payload.map, payload.x, payload.y)}


class DeviceRequest(BaseModel):
    """A move on the device in this room, a closer look at it, or a hammer."""

    do: Literal["move", "hint", "force"]
    move: int | str | list[int] | list[str] | None = None


@router.post("/device")
def work_the_device(
    campaign_id: int, payload: DeviceRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": sealed.act(session, campaign_id, payload.do, payload.move)}


@router.post("/bones")
def play_bones(
    campaign_id: int, payload: BonesRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return bones.act(
        session, campaign_id, payload.do, who=payload.who, stake=payload.stake, face=payload.face
    )


@router.post("/pit")
def step_into_the_ring(
    campaign_id: int, payload: BoutRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": pit.begin(session, campaign_id, payload.bet)}


@router.post("/feast")
def one_round_of_a_contest(
    campaign_id: int, payload: ContestRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return feasts.go(session, campaign_id, payload.contest, payload.how)


@router.post("/evening/wait")
def until_the_lamps_are_lit(
    campaign_id: int, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": town.wait_for_evening(session, campaign_id)}

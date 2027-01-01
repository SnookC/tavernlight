from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session

from dndllm26.api.deps import AppResources, get_resources, get_session
from dndllm26.game import bonds, charts, chase, nemesis, spirits, townmap
from dndllm26.game.crime import trade
from dndllm26.game.delves import sealed
from dndllm26.game.evening import bones, feasts, pit, town
from dndllm26.game.hunts import run as hunts
from dndllm26.game.journeys import travel
from dndllm26.game.realm import rule as realm
from dndllm26.game.ships import voyage
from dndllm26.game.worlds import visit as worlds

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
    """Ask around where they are; before the door, call them out, or ask for peace, with money or without."""

    do: Literal["ask", "call_out", "pay", "sorry"]


@router.post("/nemesis")
def an_old_score(
    campaign_id: int, payload: NemesisRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    if payload.do == "ask":
        return {"note": nemesis.ask_around(session, campaign_id)}
    if payload.do in {"pay", "sorry"}:
        gold = nemesis.blood_price(session, campaign_id) if payload.do == "pay" else 0
        return {"note": nemesis.make_peace(session, campaign_id, gold)}
    return {"note": nemesis.call_out(session, campaign_id)}


def _seen_by_the_blade(session: Session, campaign_id: int, result: Any) -> Any:
    """A weapon with a mind of its own has watched, and has something to say about it."""
    spirits.reckon(session, campaign_id)
    session.commit()
    return result


class BondRequest(BaseModel):
    """Stand by somebody, in one of three ways."""

    who: int
    way: int = Field(ge=0, le=5)


@router.post("/bond")
def stand_by_them(
    campaign_id: int, payload: BondRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return _seen_by_the_blade(
        session, campaign_id, {"note": bonds.go(session, campaign_id, payload.who, payload.way)}
    )


class ChaseRequest(BaseModel):
    """One move in a chase."""

    do: Literal[
        "start", "first", "second", "round", "dash", "twice", "cut", "shoot", "friend", "shout", "drop", "mount",
        "hide", "stand", "stop",
    ]  # fmt: skip
    who: int = 0


@router.post("/chase")
def run_after_them(
    campaign_id: int, payload: ChaseRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return chase.go(session, campaign_id, payload.do, who=payload.who)


class TradeRequest(BaseModel):
    """The other trade: by day, by night, before the watch and before the judge."""

    do: Literal[
        "case", "crowd", "in", "try", "leave", "run", "fight", "yield", "pay", "serve", "talk", "slip",
        "fence", "table",
    ]  # fmt: skip
    what: str = Field(default="", max_length=40)
    way: int = Field(default=0, ge=0, le=5)


@router.post("/crime")
def the_other_trade(
    campaign_id: int, payload: TradeRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return _seen_by_the_blade(
        session, campaign_id,
        trade.go(session, campaign_id, payload.do, what=payload.what, way=payload.way),
    )  # fmt: skip


class ShipRequest(BaseModel):
    """Anything that's done with a ship: in the harbour, with her cargo, or at sea."""

    do: Literal[
        "buy", "sell", "rename", "repair", "leave", "load", "unload", "sail", "on", "choose"
    ]
    what: str = Field(default="", max_length=60)
    count: int = Field(default=0, ge=0, le=5000)
    way: int = Field(default=0, ge=0, le=5)


@router.post("/ship")
def the_ship(
    campaign_id: int, payload: ShipRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return voyage.go(
        session, campaign_id, payload.do, what=payload.what, count=payload.count, way=payload.way
    )


class JourneyRequest(BaseModel):
    """A journey overland: set out, walk a day, choose what to do, ask what a far place asks, turn for home."""

    do: Literal["set_out", "on", "choose", "ask", "back"]
    what: str = Field(default="", max_length=40)  # where to, or at what pace
    way: int = Field(default=0, ge=0, le=5)


@router.post("/journey")
def the_road(
    campaign_id: int, payload: JourneyRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return travel.go(session, campaign_id, payload.do, what=payload.what, way=payload.way)


class HuntRequest(BaseModel):
    """A hunt, one step at a time: the notice, what's asked about it, the trail, the ground, the fight, and after."""

    do: Literal["take", "ask", "set_out", "step", "ready", "fight", "follow", "finish", "give_up"]
    what: str = Field(default="", max_length=20)


@router.post("/hunt")
def the_hunt(
    campaign_id: int, payload: HuntRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return hunts.go(session, campaign_id, payload.do, payload.what)


class RealmRequest(BaseModel):
    """Anything that whoever holds a land does with it."""

    do: Literal["take", "answer", "build", "tax", "gold", "name", "style", "give_back", "war"]
    what: str = Field(default="", max_length=60)
    way: int = Field(default=0, ge=0, le=5)
    gold: int = Field(default=0, ge=-10_000_000, le=10_000_000)


@router.post("/realm")
def the_land(
    campaign_id: int, payload: RealmRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return realm.go(
        session, campaign_id, payload.do, what=payload.what, way=payload.way, gold=payload.gold
    )


class WorldRequest(BaseModel):
    """Through a door to another world: go in, choose what to do, ask for something, buy it, and go home."""

    do: Literal["enter", "choose", "ask", "buy", "leave"]
    what: str = Field(default="", max_length=20)
    way: int = Field(default=0, ge=0, le=5)
    sign: bool = False


@router.post("/world")
def another_world(
    campaign_id: int, payload: WorldRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return worlds.go(
        session, campaign_id, payload.do, what=payload.what, way=payload.way, sign=payload.sign
    )


class WordsRequest(BaseModel):
    words: str = Field(min_length=1, max_length=400)


@router.post("/spirit")
async def talk_to_the_blade(
    campaign_id: int, payload: WordsRequest,
    resources: AppResources = Depends(get_resources), session: Session = Depends(get_session),
) -> dict[str, str]:  # fmt: skip
    return {"answer": await spirits.talk(session, resources.models, campaign_id, payload.words)}


class HoleRequest(BaseModel):
    map: str = Field(max_length=120)
    x: int = Field(ge=0, le=20)
    y: int = Field(ge=0, le=20)


@router.post("/dig")
def dig_here(
    campaign_id: int, payload: HoleRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    note = charts.dig(session, campaign_id, payload.map, payload.x, payload.y)
    return _seen_by_the_blade(session, campaign_id, {"note": note})


class DeviceRequest(BaseModel):
    """A move on the device in this room, a closer look at it, or a hammer."""

    do: Literal["move", "hint", "force"]
    move: int | str | list[int] | list[str] | None = None


@router.post("/device")
def work_the_device(
    campaign_id: int, payload: DeviceRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    note = sealed.act(session, campaign_id, payload.do, payload.move)
    return _seen_by_the_blade(session, campaign_id, {"note": note})


@router.post("/bones")
def play_bones(
    campaign_id: int, payload: BonesRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    table = bones.act(
        session, campaign_id, payload.do, who=payload.who, stake=payload.stake, face=payload.face
    )
    return _seen_by_the_blade(session, campaign_id, table)


@router.post("/pit")
def step_into_the_ring(
    campaign_id: int, payload: BoutRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": pit.begin(session, campaign_id, payload.bet)}


@router.post("/feast")
def one_round_of_a_contest(
    campaign_id: int, payload: ContestRequest, session: Session = Depends(get_session)
) -> dict[str, Any]:
    return _seen_by_the_blade(
        session, campaign_id, feasts.go(session, campaign_id, payload.contest, payload.how)
    )


@router.post("/evening/wait")
def until_the_lamps_are_lit(
    campaign_id: int, session: Session = Depends(get_session)
) -> dict[str, str]:
    return {"note": town.wait_for_evening(session, campaign_id)}


class TownRequest(BaseModel):
    name: str = Field(default="", max_length=40)


@router.post("/town")
def the_town(
    campaign_id: int, payload: TownRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """What the town is called, when the player says so."""
    return {"note": townmap.call_it(session, campaign_id, payload.name)}

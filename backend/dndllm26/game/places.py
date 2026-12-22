"""Where the hero has been and the roads between, read from the story's location reports."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import GameEvent

MAP_LIMIT = 40
GM_PLACES = 12


def place_key(name: str) -> str:
    words = name.casefold().split()
    if words and words[0] == "the":
        words = words[1:]
    return " ".join(words)


def travel_map(session: Session, campaign_id: int, *, limit: int = MAP_LIMIT) -> dict[str, object]:
    names: dict[str, str] = {}
    first: dict[str, int] = {}
    last: dict[str, int] = {}
    visits: dict[str, int] = {}
    roads: set[tuple[str, str]] = set()
    here = ""
    step = 0
    payloads = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated")
        .order_by(GameEvent.created_at, GameEvent.id)
    ).all()
    for payload in payloads:
        place = " ".join(str(json.loads(payload or "{}").get("location") or "").split())[:120]
        key = place_key(place)
        if not key or key == "unknown" or key == here:
            continue
        step += 1
        names.setdefault(key, place)
        first.setdefault(key, step)
        last[key] = step
        visits[key] = visits.get(key, 0) + 1
        if here:
            a, b = sorted((here, key))
            roads.add((a, b))
        here = key
    kept = sorted(sorted(last, key=last.__getitem__)[-limit:], key=first.__getitem__)
    index = {key: number for number, key in enumerate(kept)}
    return {
        "places": [
            {"name": names[key], "visits": visits[key], "current": key == here} for key in kept
        ],
        "routes": sorted(
            sorted((index[a], index[b])) for a, b in roads if a in index and b in index
        ),
    }


def gm_travel(session: Session, campaign_id: int) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The most recent places and the roads between them, for the GM's sense of geography."""
    result = travel_map(session, campaign_id, limit=GM_PLACES)
    places = [str(place["name"]) for place in result["places"]]  # type: ignore[index]
    roads = tuple(f"{places[a]} to {places[b]}" for a, b in result["routes"])  # type: ignore[misc]
    return tuple(places), roads

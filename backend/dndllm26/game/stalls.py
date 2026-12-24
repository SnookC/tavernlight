"""Noticing when the story treads water: several moves in one place with nothing gained, learned or
begun. A good GM lets something give then, instead of having the same person say no once more."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent
from dndllm26.game.places import place_key

STUCK = 3  # moves without anything coming of them
_PROGRESS = frozenset({
    "inventory_changed", "quest_started", "quest_completed", "adventure_part_reached",
    "adventure_chapter_complete", "loot_found", "combat_classified", "downtime", "job_taken",
    "story_taken_up", "bastion",
})  # fmt: skip


def moves_without_progress(session: Session, campaign_id: int) -> int:
    rows = session.exec(
        select(GameEvent.event_type, GameEvent.payload_json)
        .where(
            GameEvent.campaign_id == campaign_id,
            col(GameEvent.event_type).in_([*_PROGRESS, "choices_updated"]),
        )
        .order_by(col(GameEvent.id).desc())
        .limit(12)
    ).all()
    here, count = "", 0
    for kind, payload in rows:
        if kind in _PROGRESS:
            break
        place = place_key(str(json.loads(payload or "{}").get("location") or ""))
        if here and place != here:
            break
        here, count = place, count + 1
    return count

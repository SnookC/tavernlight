"""A note of every scene that lost much of its text on the way to the player. The cleaners are only
patterns, and one of them once ate the first half of whole scenes without anybody noticing."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent

CUT = "scene_cut"
KEPT_SHARE = 0.8


def note_cut(session: Session, campaign_id: int, written: str, kept: str) -> None:
    """No commit of its own."""
    from dndllm26.game.campaigns import add_event

    if len(kept) < KEPT_SHARE * len(written.strip()):
        add_event(
            session, campaign_id, CUT, {"written": written.strip()[:4000], "kept": kept[:4000]}
        )


def cuts(session: Session, campaign_id: int, limit: int = 20) -> list[dict[str, Any]]:
    """The latest ones, newest first."""
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == CUT)
        .order_by(col(GameEvent.id).desc())
        .limit(limit)
    ).all()
    return [json.loads(row.payload_json) for row in rows]

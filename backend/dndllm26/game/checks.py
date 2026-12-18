"""Failed checks stick: the game remembers recent failures so retries can't fish for a success."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import GameEvent, WorldState

FAILED_CHECK_MEMORY = 6


def record_failed_check(session: Session, campaign_id: int, summary: str, skill: str) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    payload = {
        "summary": " ".join(summary.split())[:160],
        "skill": skill[:60],
        "location": state.current_location if state else "Unknown",
    }
    session.add(
        GameEvent(
            campaign_id=campaign_id,
            event_type="check_failed",
            payload_json=json.dumps(payload, ensure_ascii=False),
        )
    )
    session.flush()


def recent_failed_checks(
    session: Session, campaign_id: int, limit: int = FAILED_CHECK_MEMORY
) -> list[str]:
    events = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "check_failed")
        .order_by(GameEvent.created_at.desc(), GameEvent.id.desc())
        .limit(limit)
    ).all()
    checks = []
    for event in events:
        payload = json.loads(event.payload_json or "{}")
        checks.append(
            f"{payload.get('skill', 'Check')} at {payload.get('location', 'Unknown')}: "
            f"{payload.get('summary', '')}"
        )
    return checks

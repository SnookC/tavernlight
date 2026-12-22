"""Lines and veils: what the player wants kept out of their game."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import GameEvent


def avoided_topics(session: Session, campaign_id: int) -> str:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "avoid_topics")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    return str(json.loads(payload).get("text", "")) if payload else ""


def set_avoided_topics(session: Session, campaign_id: int, text: str) -> str:
    from dndllm26.game.campaigns import add_event

    cleaned = ", ".join(part.strip() for part in " ".join(text.split()).split(",") if part.strip())
    add_event(session, campaign_id, "avoid_topics", {"text": cleaned[:500]})
    session.commit()
    return cleaned[:500]


def player_notes(session: Session, campaign_id: int) -> str:
    """The player's private notes for this campaign. Never given to the GM."""
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_notes")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    return str(json.loads(payload).get("text", "")) if payload else ""


def set_player_notes(session: Session, campaign_id: int, text: str) -> str:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, "player_notes", {"text": text[:10_000]})
    session.commit()
    return text[:10_000]

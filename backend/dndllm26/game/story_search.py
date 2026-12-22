"""Find a moment in a long story: who said it, and the words around the match."""

from __future__ import annotations

from sqlalchemy import func
from sqlmodel import Session, col, select

from dndllm26.db.models import Turn

MIN_QUERY = 2
MAX_HITS = 25
CONTEXT = 80


def _snippet(content: str, query: str) -> str:
    text = " ".join(content.split())
    at = text.casefold().find(query.casefold())
    if at < 0:
        at = 0
    start = 0 if at <= CONTEXT else at - CONTEXT
    end = min(len(text), at + len(query) + CONTEXT * 2 - (at - start))
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet += "…"
    return snippet


def search_story(session: Session, campaign_id: int, query: str) -> list[dict[str, object]]:
    query = " ".join(query.split())
    if len(query) < MIN_QUERY:
        return []
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id, Turn.speaker != "System")
        .where(col(Turn.content).ilike(f"%{escaped}%", escape="\\"))
        .order_by(col(Turn.id).desc())
        .limit(MAX_HITS)
    ).all()
    hits: list[dict[str, object]] = []
    for turn in rows:
        number = session.exec(
            select(func.count())
            .select_from(Turn)
            .where(Turn.campaign_id == campaign_id, col(Turn.id) <= turn.id)
        ).one()
        hits.append(
            {
                "turn_id": turn.id,
                "turn_number": int(number),
                "speaker": turn.speaker,
                "snippet": _snippet(turn.content, query),
            }
        )
    return hits

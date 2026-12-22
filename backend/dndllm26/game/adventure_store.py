"""Small database helpers for adventure guides, shared by routes, deletion and campaigns."""

from __future__ import annotations

import json
from pathlib import PurePath

from sqlmodel import Session, select

from dndllm26.db.models import AdventureBook, AdventureSection, CampaignAdventure, LoreDocument
from dndllm26.game.types import AdventureSnapshot

OUTLINE_LIMIT = 25


def remove_adventure_guide(session: Session, document_id: int) -> None:
    """Remove a book's guide. Campaigns that played it simply continue without one."""
    for section in session.exec(
        select(AdventureSection).where(AdventureSection.document_id == document_id)
    ).all():
        session.delete(section)
    book = session.get(AdventureBook, document_id)
    if book is not None:
        session.delete(book)


def _notes(section: AdventureSection) -> dict:
    try:
        notes = json.loads(section.notes_json or "{}")
    except ValueError:
        return {}
    return notes if isinstance(notes, dict) else {}


def _strings(value: object) -> tuple[str, ...]:
    return tuple(str(item) for item in value) if isinstance(value, list) else ()


def adventure_snapshot(session: Session, campaign_id: int) -> AdventureSnapshot | None:
    """The GM-only view of where the hero is in their adventure, or None without a usable guide."""
    link = session.get(CampaignAdventure, campaign_id)
    if link is None or session.get(AdventureBook, link.document_id) is None:
        return None
    sections = session.exec(
        select(AdventureSection)
        .where(AdventureSection.document_id == link.document_id)
        .order_by(AdventureSection.position)
    ).all()
    if not sections:
        return None
    index = min(max(link.current_position, 0), len(sections) - 1)
    current = sections[index]
    following = sections[index + 1] if index + 1 < len(sections) else None
    if len(sections) <= OUTLINE_LIMIT:
        shown = list(range(len(sections)))
    else:
        shown = [n for n, section in enumerate(sections) if section.depth == 0][:OUTLINE_LIMIT]
    here = max((n for n in shown if n <= index), default=shown[0] if shown else 0)
    notes = _notes(current)
    document = session.get(LoreDocument, link.document_id)
    return AdventureSnapshot(
        book=PurePath(document.filename).stem if document else "Adventure",
        outline=tuple(sections[n].title for n in shown),
        outline_here=shown.index(here) if here in shown else 0,
        current_title=current.title,
        summary=str(notes.get("summary", "")),
        npcs=_strings(notes.get("npcs")),
        places=_strings(notes.get("places")),
        hooks=_strings(notes.get("hooks")),
        secrets=_strings(notes.get("secrets")),
        read_aloud=str(notes.get("read_aloud", "")),
        next_title=following.title if following else "",
        next_hooks=_strings(_notes(following).get("hooks")) if following else (),
        turns_off_plot=link.turns_off_plot,
        steer_gently=PULLS[adventure_pull(session, campaign_id)][0],
        steer_strongly=PULLS[adventure_pull(session, campaign_id)][1],
        notes_ready=current.status == "ready",
        section_titles=tuple(section.title for section in sections),
    )


# How many turns off the plot before the GM brings a hook, then brings the plot to the hero.
PULLS: dict[str, tuple[int, int]] = {"loose": (14, 28), "normal": (8, 16), "firm": (4, 8)}


def adventure_pull(session: Session, campaign_id: int) -> str:
    from dndllm26.db.models import GameEvent

    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "adventure_pull")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    pull = str(json.loads(payload).get("pull", "normal")) if payload else "normal"
    return pull if pull in PULLS else "normal"


def set_adventure_pull(session: Session, campaign_id: int, pull: str) -> str:
    from dndllm26.core.errors import NotFoundError
    from dndllm26.game.campaigns import add_event

    if session.get(CampaignAdventure, campaign_id) is None:
        raise NotFoundError("This campaign is not playing a published adventure.")
    if pull not in PULLS:
        raise ValueError(f"Unknown plot pull: {pull}")
    add_event(session, campaign_id, "adventure_pull", {"pull": pull})
    session.commit()
    return pull


def adventure_detail(session: Session, campaign_id: int) -> dict[str, str] | None:
    """What the player may see: the book and the pull, never the chapters."""
    link = session.get(CampaignAdventure, campaign_id)
    if link is None:
        return None
    document = session.get(LoreDocument, link.document_id)
    return {
        "book": PurePath(document.filename).stem if document else "Adventure",
        "pull": adventure_pull(session, campaign_id),
    }

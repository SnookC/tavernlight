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
        notes_ready=current.status == "ready",
        section_titles=tuple(section.title for section in sections),
    )

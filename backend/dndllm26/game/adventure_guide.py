"""Background builder for GM-only adventure guides.

A lore PDF marked as an adventure is split into sections (bookmarks, else chapter headings); the
utility model then writes short private notes for each section, one section per step, so play is
never blocked. If the model is unavailable a section still gets plain notes from its own text.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from dndllm26.core.errors import AppError
from dndllm26.core.settings import Settings
from dndllm26.db.models import AdventureBook, AdventureSection, LoreDocument, now_utc
from dndllm26.game.adventure import (
    Section,
    section_text,
    sections_from_headings,
    sections_from_outline,
)
from dndllm26.game.schemas import AdventureNotesOutput
from dndllm26.rag.pages import load_page_cache

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService
    from dndllm26.rag.worker import LoreIndexWorker

logger = logging.getLogger(__name__)

NOTES_SYSTEM = (
    "You prepare private notes for a Game Master who is running a published adventure. The notes "
    "are never shown to the player. Be concrete and faithful to the text; do not invent. Return "
    "only data matching the supplied JSON schema."
)


def notes_prompt(title: str, part: str, index: int, total: int) -> str:
    return f"""Adventure section: {title}
Text (part {index} of {total}):
{part}

Write GM notes for this section:
- summary: 2-4 sentences on what happens here and what the heroes can do.
- npcs: up to 6 entries, "Name - who they are and what they want".
- places: up to 6 important locations in this section.
- hooks: up to 4 leads that point the heroes onward to other parts of the adventure.
- secrets: up to 4 things the heroes must discover in play (traps, twists, true identities).
- read_aloud: the boxed read-aloud text if the section has one, shortened; otherwise empty."""


def _merge(notes: list[AdventureNotesOutput]) -> dict[str, object]:
    merged: dict[str, object] = {
        "summary": " ".join(note.summary for note in notes if note.summary)[:900],
        "read_aloud": next((note.read_aloud for note in notes if note.read_aloud), ""),
    }
    for key in ("npcs", "places", "hooks", "secrets"):
        seen: list[str] = []
        for note in notes:
            for value in getattr(note, key):
                if value.casefold() not in {item.casefold() for item in seen}:
                    seen.append(value)
        merged[key] = seen[:6]
    return merged


def plain_notes(parts: list[str]) -> dict[str, object]:
    text = " ".join(" ".join(parts).split())
    return {
        "summary": text[:600],
        "npcs": [],
        "places": [],
        "hooks": [],
        "secrets": [],
        "read_aloud": "",
    }


class AdventureWorker:
    def __init__(
        self,
        engine: Engine,
        settings: Settings,
        models: ModelService,
        *,
        lore_worker: LoreIndexWorker | None = None,
        poll_seconds: float = 5.0,
    ) -> None:
        self._engine = engine
        self._settings = settings
        self._models = models
        self._lore_worker = lore_worker
        self._poll_seconds = poll_seconds
        self._task: asyncio.Task[None] | None = None
        self._running = False

    async def start(self) -> None:
        if self._task is not None:
            return
        self._running = True
        self._task = asyncio.create_task(self._run(), name="tavernlight-adventure-guide")

    async def stop(self) -> None:
        self._running = False
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        finally:
            self._task = None

    async def _run(self) -> None:
        while self._running:
            try:
                worked = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Adventure guide step failed")
                worked = False
            if not worked:
                await asyncio.sleep(self._poll_seconds)

    async def run_once(self) -> bool:
        """Do one small piece of work. Returns False when there is nothing to do right now."""
        with Session(self._engine) as session:
            books = session.exec(
                select(AdventureBook)
                .where(AdventureBook.status.in_(["waiting", "building"]))  # type: ignore[attr-defined]
                .order_by(AdventureBook.created_at)
            ).all()
            for book in books:
                document = session.get(LoreDocument, book.document_id)
                if document is None or document.status == "deleting":
                    continue
                cache = load_page_cache(self._settings, book.document_id)
                if cache is None:
                    if document.status == "ready":
                        # Read before page caching existed: read it once more to get its pages.
                        document.status = "queued"
                        document.attempts = 0
                        document.error = None
                        document.updated_at = now_utc()
                        session.add(document)
                        book.status = "waiting"
                        book.updated_at = now_utc()
                        session.add(book)
                        session.commit()
                        if self._lore_worker is not None:
                            self._lore_worker.enqueue_pending()
                    continue
                pages, outline = cache
                if book.status == "waiting" or book.sections_total == 0:
                    self._create_sections(session, book, pages, outline)
                    return True
                section = session.exec(
                    select(AdventureSection)
                    .where(AdventureSection.document_id == book.document_id)
                    .where(AdventureSection.status == "pending")
                    .order_by(AdventureSection.position)
                ).first()
                if section is None:
                    book.status = "ready"
                    book.updated_at = now_utc()
                    session.add(book)
                    session.commit()
                    return True
                section_id = section.id
                bounds = Section(section.title, section.depth, section.start_page, section.end_page)
                break
            else:
                return False

        parts = section_text(pages, bounds) or [bounds.title]
        notes = await self._notes(bounds.title, parts)
        with Session(self._engine) as session:
            section = session.get(AdventureSection, section_id)
            book = session.get(AdventureBook, section.document_id) if section else None
            if section is None or book is None:
                return True
            section.notes_json = json.dumps(notes, ensure_ascii=False)
            section.status = "ready"
            book.sections_done = min(book.sections_total, book.sections_done + 1)
            book.updated_at = now_utc()
            session.add_all([section, book])
            session.commit()
        return True

    def _create_sections(
        self,
        session: Session,
        book: AdventureBook,
        pages: tuple[str, ...],
        outline: tuple[tuple[str, int, int], ...],
    ) -> None:
        for old in session.exec(
            select(AdventureSection).where(AdventureSection.document_id == book.document_id)
        ).all():
            session.delete(old)
        sections = sections_from_outline(outline, len(pages)) or sections_from_headings(pages)
        for position, section in enumerate(sections):
            session.add(
                AdventureSection(
                    document_id=book.document_id,
                    position=position,
                    title=section.title,
                    depth=section.depth,
                    start_page=section.start_page,
                    end_page=section.end_page,
                )
            )
        book.sections_total = len(sections)
        book.sections_done = 0
        book.status = "building"
        book.updated_at = now_utc()
        session.add(book)
        session.commit()

    async def _notes(self, title: str, parts: list[str]) -> dict[str, object]:
        collected: list[AdventureNotesOutput] = []
        try:
            for index, part in enumerate(parts, start=1):
                collected.append(
                    await self._models.chat_structured(
                        NOTES_SYSTEM,
                        notes_prompt(title, part, index, len(parts)),
                        AdventureNotesOutput,
                        model=self._models.utility_model,
                        temperature=0.1,
                        num_predict=1300,  # full notes reach ~1,200 tokens of JSON
                    )
                )
        except AppError as exc:
            logger.warning("Adventure notes fell back to plain text for %s: %s", title, exc)
            return plain_notes(parts)
        return _merge(collected)

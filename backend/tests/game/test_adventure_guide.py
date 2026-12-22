"""Marking a lore PDF as an adventure builds a GM-only guide in the background."""

from __future__ import annotations

import asyncio
import hashlib
import json

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError
from dndllm26.db.models import AdventureBook, AdventureSection, LoreDocument
from dndllm26.game.adventure_guide import AdventureWorker
from dndllm26.game.schemas import AdventureNotesOutput
from dndllm26.main import create_app
from dndllm26.rag.pages import save_page_cache
from dndllm26.rag.pdf import ExtractedPdf

BOOK = ExtractedPdf(
    text="x",
    page_count=4,
    truncated=False,
    pages=(
        "Intro: Gundren hires you.",
        "Goblins ambush the wagon. Klarg leads them.",
        "Phandalin. The Redbrands bully the town.",
        "Tresendar Manor hides Glasstaff.",
    ),
    outline=(("Goblin Arrows", 0, 0), ("Phandalin", 0, 2)),
)


class NotesModel:
    utility_model = "helper"

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[str] = []
        self.fail = fail

    async def chat_structured(self, _system, user, *_args, **_kwargs) -> AdventureNotesOutput:
        self.calls.append(user)
        if self.fail:
            raise ModelUnavailableError("model offline")
        title = "Phandalin" if "Phandalin" in user.split("\n", 2)[0] else "Goblin Arrows"
        return AdventureNotesOutput(
            summary=f"{title} summary.",
            npcs=["Klarg - goblin boss who wants loot"],
            places=["Cragmaw Hideout"],
            hooks=["The goblins took Gundren to Cragmaw Castle"],
            secrets=["Glasstaff is Iarno"],
            read_aloud="",
        )


def _document(engine, status: str = "ready") -> int:
    with Session(engine) as session:
        document = LoreDocument(
            filename="Lost Mine.pdf",
            storage_name="c" * 32 + ".pdf",
            content_sha256=hashlib.sha256(b"lmop").hexdigest(),
            status=status,
        )
        session.add(document)
        session.commit()
        assert document.id is not None
        return document.id


def test_marking_a_book_builds_notes_for_each_section(settings) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        document_id = _document(resources.engine)
        save_page_cache(resources.settings, document_id, BOOK)
        assert client.post(f"/api/lore/{document_id}/adventure").status_code == 200

        model = NotesModel()
        worker = AdventureWorker(
            resources.engine, resources.settings, model, lore_worker=resources.lore_worker
        )
        while asyncio.run(worker.run_once()):
            pass

        with Session(resources.engine) as session:
            book = session.get(AdventureBook, document_id)
            sections = session.exec(
                select(AdventureSection)
                .where(AdventureSection.document_id == document_id)
                .order_by(AdventureSection.position)
            ).all()
        assert book is not None and book.status == "ready"
        assert (book.sections_done, book.sections_total) == (2, 2)
        assert [section.title for section in sections] == ["Goblin Arrows", "Phandalin"]
        assert json.loads(sections[1].notes_json)["summary"] == "Phandalin summary."
        assert "Glasstaff" in sections[1].notes_json
        listed = next(item for item in client.get("/api/lore").json() if item["id"] == document_id)
        assert (
            listed["adventure_status"],
            listed["adventure_done"],
            listed["adventure_total"],
        ) == ("ready", 2, 2)
        assert "Glasstaff" not in json.dumps(listed)  # the guide never reaches the player


def test_a_book_read_before_this_release_is_read_again(settings) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        document_id = _document(resources.engine)
        client.post(f"/api/lore/{document_id}/adventure")

        class Reader:
            """Stands in for the lore reader so the real one can't race the check below."""

            asked = 0

            def enqueue_pending(self) -> None:
                Reader.asked += 1

        worker = AdventureWorker(
            resources.engine,
            resources.settings,
            NotesModel(),
            lore_worker=Reader(),  # type: ignore[arg-type]
        )
        asyncio.run(worker.run_once())
        with Session(resources.engine) as session:
            document = session.get(LoreDocument, document_id)
            book = session.get(AdventureBook, document_id)
        assert document is not None and document.status == "queued"
        assert book is not None and book.status == "waiting"
        assert Reader.asked == 1


def test_model_trouble_still_finishes_the_guide_with_plain_notes(settings) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        document_id = _document(resources.engine)
        save_page_cache(resources.settings, document_id, BOOK)
        client.post(f"/api/lore/{document_id}/adventure")
        worker = AdventureWorker(
            resources.engine,
            resources.settings,
            NotesModel(fail=True),
            lore_worker=resources.lore_worker,
        )
        while asyncio.run(worker.run_once()):
            pass
        with Session(resources.engine) as session:
            book = session.get(AdventureBook, document_id)
            section = session.exec(
                select(AdventureSection).where(AdventureSection.document_id == document_id)
            ).first()
        assert book is not None and book.status == "ready"
        assert section is not None and "Gundren" in json.loads(section.notes_json)["summary"]


def test_unmarking_removes_the_guide(settings) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        document_id = _document(resources.engine)
        save_page_cache(resources.settings, document_id, BOOK)
        client.post(f"/api/lore/{document_id}/adventure")
        assert client.delete(f"/api/lore/{document_id}/adventure").status_code == 200
        with Session(resources.engine) as session:
            assert session.get(AdventureBook, document_id) is None
        listed = next(item for item in client.get("/api/lore").json() if item["id"] == document_id)
        assert listed["adventure_status"] is None

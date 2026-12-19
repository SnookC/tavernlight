"""While a book is being read, the Lore panel can show how far along it is."""

from __future__ import annotations

import asyncio
import hashlib

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.core.errors import LoreProcessingError
from dndllm26.db.models import LoreDocument
from dndllm26.main import create_app
from dndllm26.rag import worker as worker_module


def _add_document(engine, status: str = "indexing") -> int:
    with Session(engine) as session:
        document = LoreDocument(
            filename="Monster Manual.pdf",
            storage_name="a" * 32 + ".pdf",
            content_sha256=hashlib.sha256(b"monsters").hexdigest(),
            status=status,
        )
        session.add(document)
        session.commit()
        assert document.id is not None
        return document.id


def test_lore_list_shows_reading_progress(settings) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        document_id = _add_document(resources.engine)
        resources.lore_worker.note_progress(document_id, 12, 360, True)
        listed = client.get("/api/lore").json()
    entry = next(item for item in listed if item["id"] == document_id)
    assert (entry["progress_done"], entry["progress_total"], entry["reading_scans"]) == (
        12,
        360,
        True,
    )


def test_documents_not_being_read_show_no_progress(settings) -> None:
    with TestClient(create_app(settings)) as client:
        document_id = _add_document(client.app.state.resources.engine, status="ready")
        entry = next(item for item in client.get("/api/lore").json() if item["id"] == document_id)
    assert entry["progress_done"] is None and entry["reading_scans"] is False


def test_progress_is_cleared_when_reading_ends_even_after_a_failure(settings, monkeypatch) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        lore_worker = resources.lore_worker
        document_id = _add_document(resources.engine, status="queued")
        pdf = resources.settings.resolved_upload_dir / ("a" * 32 + ".pdf")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF-1.4")
        seen: list[tuple[int, int, bool] | None] = []

        async def fake_extract(_path, *, on_progress=None, **_kwargs):
            on_progress(1, 3, True)
            seen.append(lore_worker.progress(document_id))
            raise LoreProcessingError("blurry")

        monkeypatch.setattr(worker_module, "extract_pdf_isolated", fake_extract)
        monkeypatch.setattr(type(lore_worker._rag), "enabled", property(lambda _self: True))
        asyncio.run(lore_worker._process(document_id))
        assert seen == [(1, 3, True)]
        assert lore_worker.progress(document_id) is None

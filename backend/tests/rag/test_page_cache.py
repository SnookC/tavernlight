"""Each read book keeps its page texts and bookmarks so an adventure guide can be built later."""

from __future__ import annotations

import asyncio
import hashlib

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.db.models import LoreDocument
from dndllm26.main import create_app
from dndllm26.rag import worker as worker_module
from dndllm26.rag.pages import delete_page_cache, load_page_cache, save_page_cache
from dndllm26.rag.pdf import ExtractedPdf

BOOK = ExtractedPdf(
    text="a\nb",
    page_count=2,
    truncated=False,
    pages=("Chapter 1 text", "Chapter 2 text"),
    outline=(("Chapter 1", 0, 0), ("Chapter 2", 0, 1)),
)


def test_saved_pages_load_back(settings) -> None:
    save_page_cache(settings, 7, BOOK)
    assert load_page_cache(settings, 7) == (BOOK.pages, BOOK.outline)
    delete_page_cache(settings, 7)
    assert load_page_cache(settings, 7) is None


def test_missing_or_damaged_cache_loads_as_nothing(settings) -> None:
    assert load_page_cache(settings, 99) is None
    save_page_cache(settings, 8, BOOK)
    path = settings.resolve_path(settings.lore_index_dir).parent / "lore_pages" / "8.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_page_cache(settings, 8) is None


def test_the_lore_worker_saves_pages_while_reading(settings, monkeypatch) -> None:
    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            document = LoreDocument(
                filename="Adventure.pdf",
                storage_name="b" * 32 + ".pdf",
                content_sha256=hashlib.sha256(b"adv").hexdigest(),
                status="queued",
            )
            session.add(document)
            session.commit()
            document_id = document.id
        pdf = resources.settings.resolved_upload_dir / ("b" * 32 + ".pdf")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF-1.4")

        async def fake_extract(_path, **_kwargs):
            return BOOK

        monkeypatch.setattr(worker_module, "extract_pdf_isolated", fake_extract)
        monkeypatch.setattr(
            type(resources.lore_worker._rag), "enabled", property(lambda _self: True)
        )
        asyncio.run(resources.lore_worker._process(document_id))
        assert load_page_cache(resources.settings, document_id) == (BOOK.pages, BOOK.outline)

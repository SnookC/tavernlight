"""Per-book cache of page texts and bookmarks, kept so an adventure guide can be built later
without reading (and possibly OCR-ing) the PDF again."""

from __future__ import annotations

import json
from pathlib import Path

from dndllm26.core.settings import Settings
from dndllm26.rag.pdf import ExtractedPdf

PageCache = tuple[tuple[str, ...], tuple[tuple[str, int, int], ...]]


def page_cache_path(settings: Settings, document_id: int) -> Path:
    return settings.resolved_lore_index_dir.parent / "lore_pages" / f"{int(document_id)}.json"


def save_page_cache(settings: Settings, document_id: int, extracted: ExtractedPdf) -> None:
    path = page_cache_path(settings, document_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(
            {"pages": list(extracted.pages), "outline": [list(item) for item in extracted.outline]}
        ),
        encoding="utf-8",
    )
    temporary.replace(path)


def load_page_cache(settings: Settings, document_id: int) -> PageCache | None:
    try:
        data = json.loads(page_cache_path(settings, document_id).read_text(encoding="utf-8"))
        pages = tuple(str(page) for page in data["pages"])
        outline = tuple(
            (str(title), int(depth), int(page)) for title, depth, page in data["outline"]
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return pages, outline


def delete_page_cache(settings: Settings, document_id: int) -> None:
    page_cache_path(settings, document_id).unlink(missing_ok=True)

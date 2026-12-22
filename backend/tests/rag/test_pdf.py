from __future__ import annotations

import asyncio
from pathlib import Path
import subprocess
import sys

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from dndllm26.core.errors import LoreProcessingError
from dndllm26.rag.pdf import extract_pdf_isolated


def write_lore_pdf(path: Path) -> None:
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {
                    NameObject("/F1"): DictionaryObject(
                        {
                            NameObject("/Type"): NameObject("/Font"),
                            NameObject("/Subtype"): NameObject("/Type1"),
                            NameObject("/BaseFont"): NameObject("/Helvetica"),
                        }
                    ),
                }
            ),
        }
    )
    contents = DecodedStreamObject()
    contents.set_data(b"BT /F1 18 Tf 30 600 Td (A bell rings at the Lantern Gate.) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(contents)
    with path.open("wb") as output:
        writer.write(output)


def test_worker_extracts_real_pdf_text(tmp_path: Path) -> None:
    path = tmp_path / "lore.pdf"
    write_lore_pdf(path)
    result = asyncio.run(extract_pdf_isolated(path, max_pages=3, max_characters=300, timeout=6))
    assert "Lantern Gate" in result.text
    assert result.page_count == 1


def test_extraction_kills_stalled_worker(tmp_path: Path, monkeypatch) -> None:
    create = asyncio.create_subprocess_exec
    children = []

    async def launch(*_args, **_kwargs):
        child = await create(
            sys.executable, "-c", "import time; time.sleep(30)", stdout=subprocess.PIPE
        )
        children.append(child)
        return child

    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)

    async def run():
        with pytest.raises(LoreProcessingError, match="time limit"):
            await extract_pdf_isolated(
                tmp_path / "lore.pdf", max_pages=3, max_characters=300, timeout=0.4
            )
        assert children[0].returncode is not None

    asyncio.run(run())


def write_blank_pdf(path: Path, pages: int) -> None:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=600, height=800)
    with path.open("wb") as output:
        writer.write(output)


def write_scanned_pdf(path: Path, text: str) -> None:
    """A picture-only page, like a scanned book: the words exist only as pixels."""
    from PIL import Image, ImageDraw, ImageFont

    page = Image.new("L", (1275, 1650), 255)
    ImageDraw.Draw(page).text((120, 200), text, fill=0, font=ImageFont.load_default(size=44))
    page.save(path, "PDF", resolution=150)


class FakeScanReader:
    def __init__(self, texts: dict[int, str]) -> None:
        self.texts = texts
        self.read_pages: list[int] = []
        self.closed = False

    def __call__(self, _path: Path) -> FakeScanReader:
        return self

    def read(self, index: int) -> str:
        self.read_pages.append(index)
        return self.texts.get(index, "")

    def close(self) -> None:
        self.closed = True


def test_text_pages_are_never_sent_to_ocr(tmp_path: Path) -> None:
    from dndllm26.rag.pdf import extract_pdf_text

    path = tmp_path / "lore.pdf"
    write_lore_pdf(path)
    reader = FakeScanReader({})
    result = extract_pdf_text(path, max_pages=3, max_characters=300, scan_reader=reader)
    assert "Lantern Gate" in result.text
    assert reader.read_pages == []


def test_pages_without_text_are_read_with_ocr_and_report_progress(tmp_path: Path) -> None:
    from dndllm26.rag.pdf import extract_pdf_text

    path = tmp_path / "scan.pdf"
    write_blank_pdf(path, 2)
    reader = FakeScanReader(
        {0: "The goblins wait in the thicket.", 1: "Cragmaw Hideout lies north."}
    )
    progress: list[tuple[int, int, bool]] = []
    result = extract_pdf_text(
        path,
        max_pages=5,
        max_characters=500,
        scan_reader=reader,
        on_progress=lambda done, total, scanned: progress.append((done, total, scanned)),
    )
    assert result.text == "The goblins wait in the thicket.\nCragmaw Hideout lies north."
    assert reader.read_pages == [0, 1] and reader.closed
    assert progress == [(1, 2, True), (2, 2, True)]


def test_scans_where_ocr_finds_nothing_explain_why(tmp_path: Path) -> None:
    from dndllm26.rag.pdf import extract_pdf_text

    path = tmp_path / "scan.pdf"
    write_blank_pdf(path, 1)
    with pytest.raises(LoreProcessingError, match="even after reading the page images"):
        extract_pdf_text(path, max_pages=5, max_characters=500, scan_reader=FakeScanReader({}))


def test_a_real_scanned_page_is_read(tmp_path: Path) -> None:
    from dndllm26.rag.pdf import extract_pdf_text

    path = tmp_path / "scan.pdf"
    write_scanned_pdf(path, "A bell rings at the Lantern Gate.")
    result = extract_pdf_text(path, max_pages=3, max_characters=500)
    assert "Lantern Gate" in result.text


def test_isolated_reader_reports_progress_for_each_page(tmp_path: Path) -> None:
    path = tmp_path / "lore.pdf"
    write_lore_pdf(path)
    seen: list[tuple[int, int, bool]] = []
    result = asyncio.run(
        extract_pdf_isolated(
            path,
            max_pages=3,
            max_characters=300,
            timeout=6,
            on_progress=lambda done, total, scanned: seen.append((done, total, scanned)),
        )
    )
    assert "Lantern Gate" in result.text
    assert seen == [(1, 1, False)]


def test_a_slow_reader_that_keeps_making_progress_is_not_cut_off(
    tmp_path: Path, monkeypatch
) -> None:
    """Each page takes 0.3 s and the idle limit is 0.6 s, but the whole book takes 1.5 s."""
    create = asyncio.create_subprocess_exec
    script = (
        "import json, sys, time\n"
        "for page in range(1, 6):\n"
        "    time.sleep(0.3)\n"
        "    print(json.dumps({'progress': [page, 5, True]}), flush=True)\n"
        "print(json.dumps({'text': 'slow but steady', 'page_count': 5, 'truncated': False}), flush=True)\n"
    )

    async def launch(*_args, **kwargs):
        return await create(
            sys.executable, "-c", script, stdout=subprocess.PIPE, limit=kwargs.get("limit", 2**16)
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)
    seen: list[int] = []
    result = asyncio.run(
        extract_pdf_isolated(
            tmp_path / "lore.pdf",
            max_pages=10,
            max_characters=300,
            timeout=0.6,
            on_progress=lambda done, _total, _scanned: seen.append(done),
        )
    )
    assert result.text == "slow but steady"
    assert seen == [1, 2, 3, 4, 5]


def test_a_huge_book_comes_back_in_one_piece(tmp_path: Path, monkeypatch) -> None:
    create = asyncio.create_subprocess_exec
    script = (
        "import json\n"
        "print(json.dumps({'text': 'x' * 3_000_000, 'page_count': 900, 'truncated': False}), flush=True)\n"
    )

    async def launch(*_args, **kwargs):
        return await create(
            sys.executable, "-c", script, stdout=subprocess.PIPE, limit=kwargs.get("limit", 2**16)
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)
    result = asyncio.run(
        extract_pdf_isolated(
            tmp_path / "lore.pdf", max_pages=2000, max_characters=12_000_000, timeout=10
        )
    )
    assert len(result.text) == 3_000_000


def test_extraction_keeps_each_pages_text_and_the_bookmarks(tmp_path: Path) -> None:
    from dndllm26.rag.pdf import extract_pdf_text

    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=600, height=800)
    chapter = writer.add_outline_item("Chapter 1: Goblin Arrows", 0)
    writer.add_outline_item("Goblin Ambush", 1, parent=chapter)
    writer.add_outline_item("Chapter 2: Phandalin", 2)
    path = tmp_path / "adventure.pdf"
    with path.open("wb") as output:
        writer.write(output)
    pages = {
        0: "The road is quiet.",
        1: "Four goblins wait in ambush.",
        2: "Phandalin is a small town.",
    }
    result = extract_pdf_text(
        path, max_pages=5, max_characters=5000, scan_reader=FakeScanReader(pages)
    )
    assert result.pages == (
        "The road is quiet.",
        "Four goblins wait in ambush.",
        "Phandalin is a small town.",
    )
    assert result.outline == (
        ("Chapter 1: Goblin Arrows", 0, 0),
        ("Goblin Ambush", 1, 1),
        ("Chapter 2: Phandalin", 0, 2),
    )


def test_isolated_reader_returns_pages_and_bookmarks(tmp_path: Path) -> None:
    path = tmp_path / "lore.pdf"
    write_lore_pdf(path)
    result = asyncio.run(extract_pdf_isolated(path, max_pages=3, max_characters=300, timeout=6))
    assert len(result.pages) == 1 and "Lantern Gate" in result.pages[0]
    assert result.outline == ()

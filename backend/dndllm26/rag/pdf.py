from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sys
from typing import Any

from pypdf import PdfReader

from dndllm26.core.errors import LoreProcessingError


@dataclass(frozen=True, slots=True)
class ExtractedPdf:
    text: str
    page_count: int
    truncated: bool
    pages: tuple[str, ...] = ()
    # (title, depth, page index) for each PDF bookmark, in reading order
    outline: tuple[tuple[str, int, int], ...] = ()

    def __post_init__(self) -> None:  # JSON from the worker gives lists
        object.__setattr__(self, "pages", tuple(self.pages))
        object.__setattr__(self, "outline", tuple(tuple(item) for item in self.outline))  # type: ignore[misc]


def _outline(reader: PdfReader) -> tuple[tuple[str, int, int], ...]:
    """The PDF's bookmarks (title, depth, page index), skipping any that are broken."""
    found: list[tuple[str, int, int]] = []

    def walk(items: list, depth: int) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            try:
                title = " ".join(str(item.title).split())
                page = reader.get_destination_page_number(item)
            except Exception:
                continue
            if title and page is not None and page >= 0:
                found.append((title[:200], depth, int(page)))

    try:
        walk(reader.outline, 0)
    except Exception:
        return ()
    return tuple(found[:2000])


OCR_MIN_CHARACTERS = 25
ProgressCallback = Callable[[int, int, bool], None]


def extract_pdf_text(
    path: Path,
    *,
    max_pages: int,
    max_characters: int,
    on_progress: ProgressCallback | None = None,
    scan_reader: Callable[[Path], Any] | None = None,
) -> ExtractedPdf:
    """Pull the text out of a PDF. Pages that are only pictures (scans) are read with OCR.

    on_progress gets (pages done, total pages, whether any page needed OCR) after each page.
    """
    scans: Any = None
    scanned = False
    try:
        with path.open("rb") as stream:
            reader = PdfReader(stream, strict=False)
            if reader.is_encrypted:
                result = reader.decrypt("")
                if not result:
                    raise LoreProcessingError("Password-protected PDFs are not supported.")
            page_count = len(reader.pages)
            if page_count > max_pages:
                raise LoreProcessingError(
                    f"PDF contains {page_count} pages; the configured limit is {max_pages}."
                )
            parts: list[str] = []
            total = 0
            truncated = False
            for index, page in enumerate(reader.pages):
                remaining = max_characters - total - bool(parts)
                if remaining <= 0:
                    truncated = True
                    break
                value = page.extract_text() or ""
                if len("".join(value.split())) < OCR_MIN_CHARACTERS:
                    if scans is None:
                        scans = (scan_reader or _default_scan_reader)(path)
                    value = scans.read(index) or value
                    scanned = True
                if len(value) > remaining:
                    value = value[:remaining]
                    truncated = True
                total += len(value) + bool(parts)
                parts.append(value)
                if on_progress is not None:
                    on_progress(index + 1, page_count, scanned)
            text = "\n".join(part for part in parts if part.strip()).strip()
            outline = _outline(reader)
    except LoreProcessingError:
        raise
    except Exception as exc:
        raise LoreProcessingError("The PDF could not be parsed safely.") from exc
    finally:
        if scans is not None:
            scans.close()

    if not text:
        raise LoreProcessingError(
            "No readable text was found, even after reading the page images. "
            "The scan may be too blurry or faint."
            if scanned
            else "No extractable text was found in this PDF."
        )
    return ExtractedPdf(
        text=text,
        page_count=page_count,
        truncated=truncated,
        pages=tuple(parts),
        outline=outline,
    )


def _default_scan_reader(path: Path) -> Any:
    from dndllm26.rag.ocr import ScanReader

    return ScanReader(path)


def chunk_text(
    text: str,
    *,
    words_per_chunk: int,
    overlap_words: int,
    max_chunks: int,
) -> list[str]:
    if not 0 <= overlap_words < words_per_chunk:
        raise ValueError("Lore chunk overlap must be below the chunk size.")
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words) and len(chunks) < max_chunks:
        end = min(start + words_per_chunk, len(words))
        chunk = " ".join(words[start:end]).strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(words):
            break
        start = end - overlap_words
    return chunks


_PACKAGE_ROOT = Path(__file__).resolve().parents[2]
_WORKER_BOOTSTRAP = (
    "import sys; sys.path.insert(0, sys.argv.pop(1)); "
    "from dndllm26.rag.pdf import _run_worker; raise SystemExit(_run_worker())"
)


async def extract_pdf_isolated(
    path: Path,
    *,
    max_pages: int,
    max_characters: int,
    timeout: float,
    on_progress: ProgressCallback | None = None,
) -> ExtractedPdf:
    """Read a PDF in a separate, isolated process.

    timeout is an idle limit: it restarts every time a page finishes, so a long scanned book is
    never cancelled while it is still making progress.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL"}
    }
    # The desktop app is not pip-installed: its code is found through the launcher's sys.path,
    # which isolated mode (-I) drops. Hand the worker the package location explicitly.
    worker = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-c",
        _WORKER_BOOTSTRAP,
        str(_PACKAGE_ROOT),
        str(path),
        str(max_pages),
        str(max_characters),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=env,
        limit=max_characters * 4 + 1024 * 1024,
    )
    result: dict | None = None
    try:
        assert worker.stdout is not None
        while True:
            line = await asyncio.wait_for(worker.stdout.readline(), timeout)
            if not line:
                break
            try:
                message = json.loads(line)
            except (ValueError, UnicodeError) as exc:
                raise LoreProcessingError(
                    "The PDF could not be parsed within the worker limits."
                ) from exc
            if "progress" in message:
                if on_progress is not None:
                    done, total, scanned = message["progress"]
                    on_progress(int(done), int(total), bool(scanned))
                continue
            result = message
        await asyncio.wait_for(worker.wait(), timeout)
    except TimeoutError as exc:
        raise LoreProcessingError(
            "PDF extraction exceeded its time limit without making progress."
        ) from exc
    except ValueError as exc:  # a line longer than the stream limit
        raise LoreProcessingError("The PDF could not be parsed within the worker limits.") from exc
    finally:
        if worker.returncode is None:
            with suppress(ProcessLookupError):
                worker.kill()
            await worker.wait()
    if result is None:
        raise LoreProcessingError("The PDF could not be parsed within the worker limits.")
    if worker.returncode != 0:
        raise LoreProcessingError(result.get("error", "The PDF could not be parsed safely."))
    return ExtractedPdf(**result)


def _run_worker() -> int:
    if sys.platform == "linux":
        import resource

        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = min(n for n in (soft, hard, 3 * 1024 * 1024 * 1024) if n >= 0)
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    try:
        result = extract_pdf_text(
            Path(sys.argv[1]),
            max_pages=int(sys.argv[2]),
            max_characters=int(sys.argv[3]),
            on_progress=lambda done, total, scanned: print(
                json.dumps({"progress": [done, total, scanned]}), flush=True
            ),
        )
    except LoreProcessingError as exc:
        print(json.dumps({"error": exc.message}))
        return 1
    print(json.dumps(asdict(result), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(_run_worker())

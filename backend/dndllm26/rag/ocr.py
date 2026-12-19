"""Read scanned (picture-only) PDF pages with OCR and put the lines in reading order.

Rulebooks use two columns, but OCR returns lines in screen order, mixing both columns. Lines that
cross the middle of the page (headings, single-column text) split the page into bands; inside a
band the left column is read before the right one.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

RENDER_SCALE = 1.5
_engine: Any = None


@dataclass(frozen=True)
class OcrLine:
    text: str
    left: float
    top: float
    right: float
    bottom: float

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2


def _rows(lines: list[OcrLine]) -> list[str]:
    """Group lines that sit on the same row (left to right), then rows top to bottom."""
    rows: list[list[OcrLine]] = []
    for item in sorted(lines, key=lambda entry: entry.top):
        if rows:
            last = rows[-1]
            height = max(1.0, min(entry.bottom - entry.top for entry in last))
            if abs(item.middle - sum(entry.middle for entry in last) / len(last)) < height / 2:
                last.append(item)
                continue
        rows.append([item])
    return [
        " ".join(entry.text for entry in sorted(row, key=lambda entry: entry.left)) for row in rows
    ]


def order_lines(lines: list[OcrLine], page_width: float) -> str:
    middle = page_width / 2
    gutter = page_width * 0.03
    ordered: list[str] = []
    band: list[OcrLine] = []

    def flush() -> None:
        left = [entry for entry in band if (entry.left + entry.right) / 2 < middle]
        right = [entry for entry in band if (entry.left + entry.right) / 2 >= middle]
        ordered.extend(_rows(left))
        ordered.extend(_rows(right))
        band.clear()

    for item in sorted(lines, key=lambda entry: entry.top):
        spans_middle = item.left < middle - gutter and item.right > middle + gutter
        if spans_middle:
            flush()
            ordered.extend(_rows([item]))
        else:
            band.append(item)
    flush()
    return "\n".join(text for text in ordered if text.strip())


class ScanReader:
    """Keeps one PDF open and reads its pages with OCR. Imports stay inside so text PDFs never load OCR."""

    def __init__(self, pdf_path: Path) -> None:
        import pypdfium2 as pdfium

        self._document = pdfium.PdfDocument(str(pdf_path))

    def read(self, index: int) -> str:
        global _engine
        if _engine is None:
            from rapidocr import RapidOCR

            _engine = RapidOCR()
        image = self._document[index].render(scale=RENDER_SCALE).to_numpy()
        result = _engine(image)
        boxes = result.boxes if result.boxes is not None else []
        lines = [
            OcrLine(
                text=str(text),
                left=float(min(point[0] for point in box)),
                top=float(min(point[1] for point in box)),
                right=float(max(point[0] for point in box)),
                bottom=float(max(point[1] for point in box)),
            )
            for box, text in zip(boxes, result.txts or (), strict=False)
            if str(text).strip()
        ]
        return order_lines(lines, float(image.shape[1]))

    def close(self) -> None:
        self._document.close()

"""Adventure books: split a PDF into sections for the GM-only guide.

Structure comes from the PDF's bookmarks when it has them (exact), otherwise from chapter, part
and appendix headings found at the top of pages (scans usually have no bookmarks).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

MAX_SECTIONS = 80
# Scans often lose the space before a chapter number ("CHAPTER2"), so digits may follow directly.
_HEADING = re.compile(
    r"^(?:chapter|part|appendix|episode|act)(?:\s*\d+|\s+(?:[ivxlc]+|[a-z]|one|two|three|four|"
    r"five|six|seven|eight|nine|ten))\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Section:
    title: str
    depth: int
    start_page: int  # first page (0-based)
    end_page: int  # one past the last page


def _with_ends(items: Sequence[tuple[str, int, int]], page_count: int) -> list[Section]:
    sections: list[Section] = []
    for index, (title, depth, start) in enumerate(items):
        following = items[index + 1][2] if index + 1 < len(items) else page_count
        sections.append(Section(title, depth, start, max(start + 1, following)))
    return sections


def sections_from_outline(
    outline: Sequence[tuple[str, int, int]], page_count: int, *, limit: int = MAX_SECTIONS
) -> list[Section]:
    """Bookmarks in page order. Too many bookmarks keep only the top levels that fit the limit."""
    items = sorted(
        ((title, depth, page) for title, depth, page in outline if 0 <= page < max(page_count, 1)),
        key=lambda item: item[2],
    )
    if not items:
        return []
    depth = max(item[1] for item in items)
    while depth > 0 and sum(item[1] <= depth for item in items) > limit:
        depth -= 1
    kept = [item for item in items if item[1] <= depth][:limit]
    return _with_ends(kept, page_count)


def sections_from_headings(pages: Sequence[str], *, limit: int = MAX_SECTIONS) -> list[Section]:
    """Chapter/part/appendix headings near the top of a page start a new section."""
    found: list[tuple[str, int, int]] = []
    for number, page in enumerate(pages):
        lines = [line.strip() for line in page.splitlines() if line.strip()][:5]
        heading = next((line for line in lines if _HEADING.match(line) and len(line) <= 80), None)
        if heading:
            found.append((" ".join(heading.split()), 0, number))
    if not found:
        return [Section("Adventure", 0, 0, max(1, len(pages)))]
    if found[0][2] > 0:
        found.insert(0, ("Introduction", 0, 0))
    return _with_ends(found[:limit], len(pages))


def section_text(
    pages: Sequence[str], section: Section, *, limit: int = 6000, max_parts: int = 4
) -> list[str]:
    """The section's text in parts of at most `limit` characters, split on page boundaries.

    Very long sections keep `max_parts` parts spread evenly from beginning to end, so the notes
    cover the whole section rather than only its opening.
    """
    parts: list[str] = []
    current = ""
    for page in pages[section.start_page : section.end_page]:
        page = page.strip()[:limit]
        if not page:
            continue
        if current and len(current) + 1 + len(page) > limit:
            parts.append(current)
            current = page
        else:
            current = f"{current}\n{page}" if current else page
    if current:
        parts.append(current)
    if len(parts) <= max_parts:
        return parts
    if max_parts == 1:
        return parts[:1]
    picks = sorted(
        {round(index * (len(parts) - 1) / (max_parts - 1)) for index in range(max_parts)}
    )
    return [parts[index] for index in picks]

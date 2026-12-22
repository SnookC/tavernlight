from __future__ import annotations

from dndllm26.game.adventure import (
    Section,
    section_text,
    sections_from_headings,
    sections_from_outline,
)


def test_bookmarks_become_sections_in_page_order() -> None:
    outline = (
        ("Introduction", 0, 0),
        ("Chapter 1: Goblin Arrows", 0, 2),
        ("Goblin Ambush", 1, 3),
        ("Cragmaw Hideout", 1, 5),
        ("Chapter 2: Phandalin", 0, 9),
    )
    assert sections_from_outline(outline, page_count=12) == [
        Section("Introduction", 0, 0, 2),
        Section("Chapter 1: Goblin Arrows", 0, 2, 3),
        Section("Goblin Ambush", 1, 3, 5),
        Section("Cragmaw Hideout", 1, 5, 9),
        Section("Chapter 2: Phandalin", 0, 9, 12),
    ]


def test_bookmarks_on_the_same_page_each_get_that_page() -> None:
    outline = (("Area 1", 1, 4), ("Area 2", 1, 4), ("Area 3", 1, 6))
    assert sections_from_outline(outline, page_count=8) == [
        Section("Area 1", 1, 4, 5),
        Section("Area 2", 1, 4, 6),
        Section("Area 3", 1, 6, 8),
    ]


def test_too_many_bookmarks_keep_the_top_levels() -> None:
    outline = tuple(("Chapter %d" % c, 0, c * 10) for c in range(5)) + tuple(
        ("Room %d" % r, 1, r // 2) for r in range(100)
    )
    sections = sections_from_outline(outline, page_count=60, limit=20)
    assert [section.title for section in sections] == [f"Chapter {c}" for c in range(5)]


def test_no_bookmarks_means_no_outline_sections() -> None:
    assert sections_from_outline((), page_count=10) == []


def test_chapter_headings_in_the_text_become_sections() -> None:
    pages = (
        "Credits\nWelcome to the adventure.",
        "CHAPTER 1: GOBLIN ARROWS\nThe road is quiet.",
        "More road.",
        "Part 2 - Phandalin\nA small town.",
        "APPENDIX A: MAGIC ITEMS\nA sword.",
    )
    assert sections_from_headings(pages) == [
        Section("Introduction", 0, 0, 1),
        Section("CHAPTER 1: GOBLIN ARROWS", 0, 1, 3),
        Section("Part 2 - Phandalin", 0, 3, 4),
        Section("APPENDIX A: MAGIC ITEMS", 0, 4, 5),
    ]


def test_a_book_without_any_headings_is_one_section() -> None:
    pages = ("just text", "more text")
    assert sections_from_headings(pages) == [Section("Adventure", 0, 0, 2)]


def test_long_sections_are_split_into_parts_spread_through_the_section() -> None:
    pages = tuple(f"page {n} " + "x" * 2990 for n in range(20))
    parts = section_text(pages, Section("Chapter", 0, 0, 20), limit=6000, max_parts=4)
    assert len(parts) == 4
    assert all(len(part) <= 6000 for part in parts)
    assert parts[0].startswith("page 0") and "page 19" in parts[-1]


def test_short_sections_are_one_part() -> None:
    assert section_text(("a", "b", "c"), Section("S", 0, 1, 3)) == ["b\nc"]


def test_scanned_headings_with_a_missing_space_still_count() -> None:
    pages = (
        "CHAPTER 1: GOBLIN ARROWS\ntext",
        "more",
        "CHAPTER2: PHANDALIN\ntext",
        "Partial cover rules apply.",
    )
    assert [section.title for section in sections_from_headings(pages)] == [
        "CHAPTER 1: GOBLIN ARROWS",
        "CHAPTER2: PHANDALIN",
    ]

from __future__ import annotations

from dndllm26.rag.ocr import OcrLine, order_lines

WIDTH = 1000


def line(text: str, left: int, top: int, right: int) -> OcrLine:
    return OcrLine(text=text, left=left, top=top, right=right, bottom=top + 18)


def test_two_columns_read_left_column_then_right() -> None:
    lines = [
        line("CHAPTER 1: GOBLIN ARROWS", 80, 90, 420),
        line("Goblin Small humanoid", 520, 88, 900),
        line("The adventurers are escorting", 80, 120, 470),
        line("Armor Class 15", 520, 118, 880),
        line("a wagon of supplies.", 80, 140, 400),
        line("Hit Points 7 (2d6)", 520, 140, 760),
    ]
    assert order_lines(lines, WIDTH) == (
        "CHAPTER 1: GOBLIN ARROWS\nThe adventurers are escorting\na wagon of supplies.\n"
        "Goblin Small humanoid\nArmor Class 15\nHit Points 7 (2d6)"
    )


def test_full_width_heading_splits_the_page_into_bands() -> None:
    lines = [
        line("left top", 80, 100, 450),
        line("right top", 520, 100, 900),
        line("A HEADING ACROSS THE WHOLE PAGE", 80, 300, 920),
        line("left bottom", 80, 400, 450),
        line("right bottom", 520, 400, 900),
    ]
    assert order_lines(lines, WIDTH).split("\n") == [
        "left top",
        "right top",
        "A HEADING ACROSS THE WHOLE PAGE",
        "left bottom",
        "right bottom",
    ]


def test_single_column_reads_top_to_bottom_and_left_to_right() -> None:
    lines = [
        line("second", 100, 200, 600),
        line("first", 100, 100, 600),
        line("third", 100, 300, 700),
    ]
    assert order_lines(lines, WIDTH) == "first\nsecond\nthird"


def test_words_on_one_row_join_in_order() -> None:
    lines = [line("world", 300, 100, 380), line("hello", 100, 102, 180)]
    assert order_lines(lines, WIDTH) == "hello world"


def test_no_lines_gives_empty_text() -> None:
    assert order_lines([], WIDTH) == ""

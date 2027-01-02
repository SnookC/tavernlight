"""“Examine the note on her desk”, the game proposed, and she snatched it back. Then it proposed the map."""

from __future__ import annotations

import pytest

from dndllm26.game.prompts import _read_line


@pytest.mark.parametrize(
    ("move", "what"),
    [
        ("Examine the note on her desk", "reads the note"),
        ("Search the logbook for clues", "reads the logbook"),
        ("I carefully read the letter.", "reads the letter"),
        ("Examine the map of Brinehaven", "good look at the map"),
        ("I look at the chart on the wall.", "good look at the chart"),
        ("Examine the door", ""),
        ("I note that she is lying.", ""),
        ("Ask her about the map", ""),
        ("I check whether she will help.", ""),
    ],
)
def test_what_the_hero_looks_at_is_shown(move, what) -> None:
    line = _read_line(move)
    assert what in line and bool(line) == bool(what)

from __future__ import annotations

import pytest

from dndllm26.game.catalog import ANCESTRIES, build_hero_sheet
from dndllm26.game.prompts import DARKVISION


@pytest.mark.parametrize(
    ("ancestry", "speed"),
    [
        ("Half-Elf", 30),
        ("Half-Orc", 30),
        ("Gnome", 30),
        ("Goliath", 35),
        ("Aasimar", 30),
        ("Orc", 30),
        ("Halfling", 30),
        ("Tiefling", 30),
        ("Dragonborn", 30),
    ],
)
def test_the_players_handbook_ancestries_can_be_chosen(ancestry, speed) -> None:
    assert ancestry in ANCESTRIES
    sheet = build_hero_sheet(ancestry, "Fighter")
    assert sheet["speed"] == speed


def test_darkvision_follows_the_ancestry() -> None:
    for ancestry in (
        "Elf",
        "Dwarf",
        "Half-Elf",
        "Half-Orc",
        "Gnome",
        "Tiefling",
        "Orc",
        "Dragonborn",
    ):
        assert ancestry.casefold() in DARKVISION
    for ancestry in ("Human", "Halfling", "Goliath"):
        assert ancestry.casefold() not in DARKVISION

from __future__ import annotations

import pytest

from dndllm26.game.catalog import ANCESTRIES, build_hero_sheet
from dndllm26.game.prompts import DARKVISION


@pytest.mark.parametrize(
    ("ancestry", "bonus", "speed"),
    [
        ("Half-Elf", "charisma", 30),
        ("Half-Orc", "strength", 30),
        ("Gnome", "intelligence", 25),
        ("Tiefling", "charisma", 30),
        ("Dragonborn", "strength", 30),
    ],
)
def test_the_players_handbook_ancestries_can_be_chosen(ancestry, bonus, speed) -> None:
    assert ANCESTRIES[ancestry]["bonuses"][bonus] == 2
    sheet = build_hero_sheet(ancestry, "Fighter")
    assert sheet["speed"] == speed


def test_darkvision_follows_the_ancestry() -> None:
    for ancestry in ("Elf", "Dwarf", "Half-Elf", "Half-Orc", "Gnome", "Tiefling"):
        assert ancestry.casefold() in DARKVISION
    for ancestry in ("Human", "Halfling", "Dragonborn"):
        assert ancestry.casefold() not in DARKVISION

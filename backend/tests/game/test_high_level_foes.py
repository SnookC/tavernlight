"""Threats for heroes past level 10: the fire giant and the adult dragon."""

from __future__ import annotations

import pytest

from dndllm26.game.bestiary import TRAITS as BESTIARY
from dndllm26.game.bosses import SAVE_BONUS, resistance_uses
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import ENEMY_COSTS, _enemy_template, fight_danger
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import GREAT_FOES, LOOT

NEW = ("fire_giant", "adult_dragon")


@pytest.mark.parametrize("key", NEW)
def test_each_is_complete(key: str) -> None:
    assert {"name", "hp", "ac", "attack", "damage", "lane"} <= set(ENEMIES[key])
    for table in (ENEMY_GUIDE, FATE_BY_ENEMY, PLURAL, LOOT, ENEMY_COSTS, BESTIARY, SAVE_BONUS):
        assert key in table, (key, table)


def test_names_find_them() -> None:
    assert _enemy_template("Fire Giant") == "fire_giant"
    assert _enemy_template("the adult red dragon") == "adult_dragon"
    assert _enemy_template("an ancient wyrm") == "adult_dragon"
    assert _enemy_template("Hill Giant") == "hill_giant"
    assert _enemy_template("a young red dragon") == "young_dragon"


def test_the_adult_dragon_is_a_great_foe() -> None:
    from types import SimpleNamespace
    import json

    assert "adult_dragon" in GREAT_FOES
    foe = SimpleNamespace(side="enemy", resources_json=json.dumps({"enemy_key": "adult_dragon"}))
    assert resistance_uses(foe) >= 2


def test_they_are_deadly_for_a_level_ten_hero_and_fair_for_a_strong_party() -> None:
    assert fight_danger(["adult_dragon"], [10]) == "Deadly"
    assert fight_danger(["adult_dragon"], [17, 17, 17, 17]) in {"Easy", "Fair"}
    assert fight_danger(["fire_giant"], [12, 12]) in {"Fair", "Hard"}

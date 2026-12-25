"""Dragons of five colours, each with its own breath."""

from __future__ import annotations

import json
import typing

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import _enemy_template, dragon_breath
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import GREAT_FOES, LOOT
from dndllm26.game.schemas import EnemyKey

COLOURS = ("young_white_dragon", "young_blue_dragon", "young_green_dragon", "young_black_dragon")


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(key: str, side: str = "enemy", hp: int = 60, lane: str = "front", dex: int = 0) -> Combatant:
    return Combatant(
        encounter_id=1,
        name=key.replace("_", " ").title(),
        side=side,
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=14,
        lane=lane,
        dexterity_modifier=dex,
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
    )


def test_every_colour_is_a_full_monster() -> None:
    allowed = set(typing.get_args(EnemyKey))
    for key in COLOURS:
        assert {key} <= set(ENEMIES) & set(ENEMY_GUIDE) & set(LOOT) & set(FATE_BY_ENEMY) & set(
            PLURAL
        )
        assert key in allowed and key in GREAT_FOES


def test_names_pick_the_colour() -> None:
    assert _enemy_template("Young White Dragon") == "young_white_dragon"
    assert _enemy_template("a frost wyrm") == "young_white_dragon"
    assert _enemy_template("Blue Dragon") == "young_blue_dragon"
    assert _enemy_template("Green Dragon") == "young_green_dragon"
    assert _enemy_template("Black Dragon") == "young_black_dragon"
    assert _enemy_template("Red Dragon") == "young_dragon"
    assert _enemy_template("a dragon") == "young_dragon"


def test_a_blue_dragons_lightning_only_hits_the_front_line() -> None:
    dragon = _c("young_blue_dragon", hp=150)
    front = _c("Tank", side="party", lane="front")
    back = _c("Mage", side="party", lane="back")
    events: list[str] = []
    assert dragon_breath(dragon, [front, back], events, dice=Rolls(2, *[3] * 10)) is True
    assert front.current_hp == 60 - 30 and back.current_hp == 60
    assert any("lightning" in e for e in events)


def test_a_green_dragons_poison_breath_is_held_off_with_the_body() -> None:
    dragon = _c("young_green_dragon", hp=136)
    hero = _c("Hero", side="party", dex=0)
    friend = _c("Friend", side="party", dex=0)
    events: list[str] = []
    hero.id, friend.id = 1, 2
    hero.resources_json = json.dumps({"dex_save": {"bonus": 20, "evasion": True}})
    tough = {1: (0, False), 2: (5, False)}  # Constitution: quick feet don't help
    dice = Rolls(9, 9, *[3] * 12)  # 9 fails DC 14, 9 + 5 makes it; 12d6 at 3s = 36
    assert dragon_breath(dragon, [hero, friend], events, bodily=tough, dice=dice) is True
    assert hero.max_hp - hero.current_hp == 36 and friend.max_hp - friend.current_hp == 18
    assert "poisoned" not in json.loads(hero.conditions_json or "[]")
    assert any("(half)" in e for e in events)

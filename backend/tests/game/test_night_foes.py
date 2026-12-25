"""Four tougher foes for higher levels: werewolf, vampire spawn, bandit captain and ettin."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import (
    FEARLESS,
    UNDEAD,
    _enemy_template,
    regenerate,
)
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import GREAT_FOES, LOOT, PEOPLE
from dndllm26.game.schemas import EnemyKey

NEW = ("werewolf", "vampire_spawn", "bandit_captain", "ettin")


def _c(key: str, hp: int = 40) -> Combatant:
    return Combatant(
        encounter_id=1,
        name=key.replace("_", " ").title(),
        side="enemy",
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=12,
        resources_json=json.dumps({"enemy_key": key}),
    )


def test_they_are_complete_monsters() -> None:
    import typing

    allowed = set(typing.get_args(EnemyKey))
    for key in NEW:
        assert key in ENEMIES and key in ENEMY_GUIDE and key in LOOT
        assert key in FATE_BY_ENEMY and key in PLURAL and key in allowed
    assert "bandit_captain" in PEOPLE and {"vampire_spawn", "ettin"} <= GREAT_FOES
    assert "vampire_spawn" in UNDEAD and "vampire_spawn" in FEARLESS


def test_names_find_them() -> None:
    assert _enemy_template("Werewolf") == "werewolf"
    assert _enemy_template("the lycanthrope") == "werewolf"
    assert _enemy_template("Vampire Spawn") == "vampire_spawn"
    assert _enemy_template("Bandit Captain") == "bandit_captain"
    assert _enemy_template("bandit") == "bandit"
    assert _enemy_template("Two-headed Ettin") == "ettin"
    assert _enemy_template("Dire Wolf") == "dire_wolf"  # werewolf words don't steal wolves


def test_vampire_spawn_do_not_knit_their_wounds_any_more() -> None:
    spawn = _c("vampire_spawn", hp=90)
    spawn.current_hp = 50
    regenerate(spawn, [])
    assert spawn.current_hp == 50

"""Trolls regenerate 10 hit points a turn unless fire burned them since their last turn."""

from __future__ import annotations

import json


from dndllm26.db.models import Combatant
from dndllm26.game.combat import FIRE_ACTIONS, regenerate


def _troll(conditions=()):
    return Combatant(
        encounter_id=1,
        name="Troll",
        side="enemy",
        initiative=1,
        max_hp=84,
        current_hp=40,
        armor_class=15,
        resources_json=json.dumps({"enemy_key": "troll"}),
        conditions_json=json.dumps(list(conditions)),
    )


def test_a_troll_knits_its_wounds_each_turn() -> None:
    troll, events = _troll(), []
    regenerate(troll, events)
    assert troll.current_hp == 50 and any("regenerates" in e for e in events)


def test_fire_stops_the_regeneration_for_one_turn() -> None:
    troll, events = _troll(["burned"]), []
    regenerate(troll, events)
    assert troll.current_hp == 40 and "burned" not in json.loads(troll.conditions_json)
    assert any("fire" in e for e in events)


def test_other_monsters_do_not_regenerate_and_fire_spells_are_known() -> None:
    bandit = _troll()
    bandit.resources_json = json.dumps({"enemy_key": "bandit"})
    regenerate(bandit, [])
    assert bandit.current_hp == 40
    assert {
        "fire_bolt",
        "fireball",
        "burning_hands",
        "produce_flame",
        "scorching_ray",
    } <= FIRE_ACTIONS

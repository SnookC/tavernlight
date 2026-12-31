"""The rolls that the game makes by itself keep to the same rules as the player's."""

from __future__ import annotations

import json

import pytest

from dndllm26.db.models import Character
from dndllm26.game.plain_checks import check_bonus, skill_check
from tests.game.test_bones import Dice


def somebody(**facts) -> Character:
    base = {
        "campaign_id": 1, "name": "Pell", "ancestry": "Human", "character_class": "Fighter", "level": 5, "role": "protagonist",
        "strength": 10, "dexterity": 10, "constitution": 10, "intelligence": 10, "wisdom": 10, "charisma": 10, "max_hp": 20,
        "current_hp": 20, "armor_class": 12, "speed": 30, "inventory_json": "[]", "skills_json": "[]", "saves_json": "[]",
        "spells_json": "[]", "conditions_json": "[]", "resources_json": "{}", "backstory": "",
    }  # fmt: skip
    return Character(**{**base, **facts})


def test_an_ordinary_one() -> None:
    hero = somebody(skills_json=json.dumps(["Insight"]))
    assert skill_check(hero, "Insight", Dice(11)) == (14, 11, "Insight 11 + 3 = 14")


def test_exhaustion_costs_two_a_level() -> None:
    hero = somebody(conditions_json='["exhausted"]', resources_json='{"exhaustion": 2}')
    assert check_bonus(hero, "Insight") == -4
    assert skill_check(hero, "Insight", Dice(11))[0] == 7


@pytest.mark.parametrize("state", ["poisoned", "frightened"])
def test_a_sick_or_scared_hero_keeps_the_worse_of_two(state: str) -> None:
    hero = somebody(conditions_json=json.dumps([state]))
    total, natural, shown = skill_check(hero, "Persuasion", Dice(17, 4))
    assert (total, natural) == (4, 4) and f"the worse of 17 and 4 ({state})" in shown


def test_help_and_harm_cancel_out() -> None:
    hero = somebody(conditions_json='["poisoned"]')
    assert skill_check(hero, "Persuasion", Dice(9), edge=True)[1] == 9


def test_a_halfling_rolls_a_one_again() -> None:
    assert skill_check(somebody(ancestry="Halfling"), "Insight", Dice(1, 15))[1] == 15


def test_a_rogues_talent_is_reliable() -> None:
    hero = somebody(character_class="Rogue", level=7, skills_json='["Deception"]')
    total, natural, shown = skill_check(hero, "Deception", Dice(3))
    assert natural == 10 and total >= 13 and "Reliable Talent" in shown
    assert skill_check(hero, "Religion", Dice(3))[1] == 3


def test_loud_armour_is_no_help_with_stealth() -> None:
    hero = somebody(inventory_json='["plate armor"]')
    assert skill_check(hero, "Stealth", Dice(12, 6))[1] == 6

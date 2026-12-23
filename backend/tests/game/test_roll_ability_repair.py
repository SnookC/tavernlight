"""A check the GM calls without naming a real ability ("Ability") used to roll with no bonus at
all: Mira hid from the guards on a bare d20, losing her +5 Stealth. The ability is now worked
out from the skill, or from what the player is doing."""

from __future__ import annotations

from dndllm26.game.schemas import RollDecisionOutput, normalise_roll_decision


def _fix(action: str, **fields) -> RollDecisionOutput:
    decision = RollDecisionOutput(requires_roll=True, dc=10, **fields)
    return normalise_roll_decision(decision, action=action)


def test_a_known_skill_brings_its_ability() -> None:
    fixed = _fix("I creep past", ability="Ability", skill="Stealth")
    assert (fixed.ability, fixed.skill) == ("Dexterity", "Stealth")


def test_no_skill_is_read_from_the_action() -> None:
    fixed = _fix("Hide in the shadows until the guards pass", ability="Ability")
    assert (fixed.ability, fixed.skill) == ("Dexterity", "Stealth")


def test_a_real_ability_is_left_alone() -> None:
    fixed = _fix("I shove the crate", ability="Strength", skill=None)
    assert (fixed.ability, fixed.skill) == ("Strength", None)


def test_something_unreadable_still_gets_a_real_ability() -> None:
    fixed = _fix("I ponder the riddle", ability="Ability")
    assert fixed.ability.casefold() in {
        "strength",
        "dexterity",
        "constitution",
        "intelligence",
        "wisdom",
        "charisma",
    }

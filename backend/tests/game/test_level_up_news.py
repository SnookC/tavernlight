"""A level-up says what's new: abilities unlocked and new spell slot levels."""

from __future__ import annotations

from dndllm26.game.progression import new_at_level


def test_a_paladin_at_level_two_learns_smite_and_gets_slots() -> None:
    news = new_at_level("Paladin", 1, 2)
    assert "Divine Smite" in news and "1st-level spell slots" in news


def test_a_wizard_at_level_three_gets_second_level_spells() -> None:
    news = new_at_level("Wizard", 2, 3)
    assert "Scorching Ray" in news and "2nd-level spell slots" in news


def test_extra_attack_at_five_and_nothing_to_report_otherwise() -> None:
    assert "Extra Attack" in new_at_level("Fighter", 4, 5)
    assert new_at_level("Rogue", 3, 4) == ""
    assert "Steady Aim" in new_at_level("Rogue", 2, 3)


def test_rogues_learn_uncanny_dodge_at_five() -> None:
    assert "Uncanny Dodge" in new_at_level("Rogue", 4, 5)

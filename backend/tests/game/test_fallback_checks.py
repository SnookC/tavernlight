"""When the model's rules reply can't be used, the game picks the check from the player's words.
It used to match pieces of words ("lie" in "believe", "break" in "breakfast") and knew only five
skills."""

from __future__ import annotations

import pytest

from dndllm26.game.schemas import fallback_roll_decision


@pytest.mark.parametrize(
    ("action", "ability", "skill"),
    [
        ("I lie to the guard about my name", "Charisma", "Deception"),
        ("I threaten the smuggler until he talks", "Charisma", "Intimidation"),
        ("I leap across the gap", "Dexterity", "Acrobatics"),
        ("I pick the lock", "Dexterity", "Sleight of Hand"),
        ("I follow the tracks into the woods", "Wisdom", "Survival"),
        ("I bandage Brin's wound", "Wisdom", "Medicine"),
        ("I try to tell if she is lying", "Wisdom", "Insight"),
        ("I recall what I know of the old empire", "Intelligence", "History"),
        ("I sneak past the sentries", "Dexterity", "Stealth"),
        ("I climb the wall", "Strength", "Athletics"),
    ],
)
def test_the_right_skill_for_the_words(action: str, ability: str, skill: str) -> None:
    decision = fallback_roll_decision(action)
    assert decision.requires_roll, action
    assert (decision.ability, decision.skill) == (ability, skill)


@pytest.mark.parametrize(
    "action",
    ["I believe her and walk on", "I eat breakfast at the inn", "I walk to the spotless hall"],
)
def test_pieces_of_words_do_not_trigger_checks(action: str) -> None:
    assert not fallback_roll_decision(action).requires_roll

"""What the GM may write, and lost all the same: found in the rehearsals of New Year's Day."""

from __future__ import annotations

import pytest

from dndllm26.game.text import leave_to_player

REST = (
    " The villagers scatter as the storm gets worse, and somebody pulls a handcart under the eaves of the mill. "
    "“The well has run dry,” says the old man, and he points at the rope with his stick."
)


def test_somebody_who_arrives_while_the_hero_thinks_still_arrives() -> None:
    scene = "As you ponder your next move, Harrow, the old man near the well, comes over with his cloak pulled tight."
    told = leave_to_player(scene + REST, "Take a moment to plan your next move.")
    assert told == scene + REST, "thinking was the player's own choice"
    told = leave_to_player(scene + REST, "I look at the well.")
    assert told.startswith("Harrow, the old man near the well, comes over"), told


@pytest.mark.parametrize(
    "scene,left",
    [
        ("Eamon watches from the deck, his grip on the knife loosening as he sees you accept the lantern.",
         "Eamon watches from the deck, his grip on the knife loosening."),
        ("She folds the map away when you nod.", "She folds the map away."),
        ("While you consider your options, the barge drifts against the pier.", "The barge drifts against the pier."),
    ],
)  # fmt: skip
def test_only_the_heros_part_goes(scene: str, left: str) -> None:
    assert leave_to_player(scene + REST, "I look at the boats.") == left + REST


@pytest.mark.parametrize(
    "scene",
    [
        "The coins stay on the table until you agree.",
        "If you accept, the boat leaves with the tide, and the ferryman won't wait.",
        "He won't open the gate unless you nod to the guard above it.",
        "Her hand stays out, whether you accept it or not.",
    ],
)
def test_what_depends_on_the_player_is_no_decision(scene: str) -> None:
    assert leave_to_player(scene + REST, "I look at the boats.") == scene + REST


def test_a_real_decision_still_goes() -> None:
    for scene in (
        "You decide to follow the snake below the deck.",
        "You nod, and the old man nods back.",
        "With a sigh, you agree to pay him.",
    ):
        told = leave_to_player("The rain drums on the deck." + REST + " " + scene, "I look at the boats.")  # fmt: skip
        assert "decide" not in told and "You nod" not in told and "agree" not in told

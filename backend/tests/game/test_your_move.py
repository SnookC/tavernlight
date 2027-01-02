"""The player knows what they've just done."""

from __future__ import annotations

import pytest

from dndllm26.game.deals import _goes_for_it
from dndllm26.game.text import (
    is_placeholder_choice,
    plainly_noticed,
    without_stock_endings,
    without_your_move,
)

REST = " The hold is dark, and it smells of lamp oil and wet rope. Wooden crates stand along the walls, and one of them has been opened from the inside."


@pytest.mark.parametrize(
    ("move", "told", "left"),
    [
        ("I climb up the ladder with care, nodding to Finnick. Once on deck, I take a deep breath and head straight for the cargo hold.",
         "You climb up the ladder with care, nodding to Finnick as you go. Once on deck, you take a deep breath and head straight for the cargo hold.", ""),
        ("I climb the sea stack towards the chapel.", "As you climb the sea stack towards the chapel, the hum grows louder.", "The hum grows louder."),
        ("I secure the rope with steady hands.", "As you secure the rope with steady hands, Finnick Bow spots a small boat.", "Finnick Bow spots a small boat."),
    ],
)  # fmt: skip
def test_it_isnt_told_back(move, told, left) -> None:
    assert without_your_move(told + REST, move) == (left + REST).strip()


@pytest.mark.parametrize(
    ("move", "told"),
    [
        ("I climb the sea stack towards the chapel.", "As you climb, the rope gives way."),
        ("I open the cask.", "You open the cask, and green powder runs over your hands."),
        ("I climb the sea stack towards the chapel.", "As you climb the sea stack towards the chapel, you slip."),
        ("I ask Mira about the missing carts.", "“The missing carts?” Mira asks. “Four of them, and all the drivers.”"),
    ],
)  # fmt: skip
def test_what_is_new_stays(move, told) -> None:
    assert without_your_move(told + REST, move) == told + REST


def test_you_notice_things_without_keen_senses() -> None:
    assert plainly_noticed("Your keen senses detect a pouch.") == "You notice a pouch."
    assert plainly_noticed("Then your keen eyes pick out a door.") == "Then you pick out a door."
    assert plainly_noticed("Her keen eyes spot you.") == "Her keen eyes spot you."


def test_the_basket_in_your_hands_is_a_yes() -> None:
    job = {"title": "The House with Bells", "spot": "the old rope works by the river",
           "pitch": "Eleven people laughing behind a barred door, and no food since Sunday. Get this basket in, and come out clean."}  # fmt: skip
    for move in (
        "I grab the basket and nod to Lorcan.",
        "“Lead the way, healer.”",
        "I'll get the food inside.",
    ):
        assert _goes_for_it(job, move), move
    for move in (
        "What's in the basket?",
        "I take a seat.",
        "I'm not sure that I'll take the basket.",
        "I look at the river.",
    ):
        assert not _goes_for_it(job, move), move


def test_noticing_is_nothing_that_one_does() -> None:
    assert is_placeholder_choice("Notice the ship's cleanliness")
    assert is_placeholder_choice("Take a moment to plan your next move.")
    for choice in ("Look at the ship's galley", "See the harbormaster", "Listen at the door"):
        assert is_placeholder_choice(choice) is (choice.startswith("See ")), choice


def test_an_opening_ends_before_the_question() -> None:
    told = "The ground shakes, and Sergeant Pell shouts orders. She needs somebody to hold the crowd back while she gets the stall off old Hobb."
    for ask in ("What do you do?", "What would you like to do?", "What will you do?"):
        assert without_stock_endings(f"{told}\n\n{ask}") == told

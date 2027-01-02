"""What a hero misses, nobody tells them about."""

from __future__ import annotations

from dataclasses import replace

import pytest

from dndllm26.game.honest import asks_around
from dndllm26.game.missed import nobody_says_what_was_missed
from dndllm26.game.types import WorldSnapshot
from dndllm26.game.world import _errands

MORE = " Hanne Brod shifts beside you and wipes her hands on her apron. “I don’t know what to look for,” she says, and looks at the clock over the oven."


@pytest.mark.parametrize(
    ("told", "then"),
    [
        ("The draft from the door is warm, but you fail to notice it." + MORE, MORE.strip()),
        ("As you examine the kitchen more closely, you fail to notice anything out of the ordinary.", "As you examine the kitchen more closely, you notice nothing out of the ordinary."),
        ("As you search for another entrance, your investigation fails to reveal anything hidden.", "As you search for another entrance, your investigation reveals nothing hidden."),
        ("However, you fail to notice any other signs around it.", "However, you notice no other signs around it."),
        ("You don’t see anything but moss.", "You see nothing but moss."),
        ("The guard yawns. You realize that your attempt to gain more information has failed." + MORE, "The guard yawns." + MORE),
        ("You miss the ferry by a minute." + MORE, "You miss the ferry by a minute." + MORE),
        ("“You fail to notice the obvious,” he says." + MORE, "“You fail to notice the obvious,” he says." + MORE),
        ("You don’t know the man.", "You don’t know the man."),
    ],
)  # fmt: skip
def test_what_was_missed(told, then) -> None:
    assert nobody_says_what_was_missed(told) == then


def test_something_stays() -> None:
    assert nobody_says_what_was_missed("You miss the clue.") == "You miss the clue."


def test_asking_for_clues_is_asking() -> None:
    assert asks_around("Persuasion", "Ask Goodwife Sorrel for clues")
    assert not asks_around("Persuasion", "Ask Goodwife Sorrel for money")


def test_the_ferry_can_wait_while_the_dead_climb_out() -> None:
    offer = ("Marta Quill", "No Lamp, No Questions", "Marta Quill offers a job.")
    calm = WorldSnapshot("Market", "", "It is quiet.", (), work_on_offer=(offer,))
    assert any("Marta" in one for one in _errands(calm))
    assert not any("Marta" in one for one in _errands(replace(calm, on_a_story=True)))
    assert any("Marta" in one for one in _errands(replace(calm, on_a_story=True, stalled=3)))

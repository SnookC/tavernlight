"""“We need to secure this area,” says the sergeant, for the fourth time."""

from __future__ import annotations

import pytest

from dndllm26.game.gestures import nothing_twice, without_old_words
from dndllm26.game.narration import came_to_nothing
from dndllm26.game.rules import _only_asks
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.text import trim_dm_text

LAST = [
    'Sergeant Pell steps closer. "We need to secure this area now," she says. "Can you help us move this cart over the crack?"',
    'Hobb sits up. "They were made by a professional, not by anyone from here."',
]


def test_what_was_said_isnt_said_again_when_there_is_something_new() -> None:
    told = 'She points at the stone. "We need to secure this area. My grandmother laid that stone," she says.'
    assert (
        without_old_words(told, LAST)
        == 'She points at the stone. "My grandmother laid that stone," she says.'
    )
    told = '"Those marks are important. They were made by a professional, not someone from around here," he says.'
    assert without_old_words(told, LAST) == '"Those marks are important," he says.'


def test_somebody_has_to_say_something() -> None:
    told = 'She points at the stone. "We need to secure this area," she says. The crowd is quiet.'
    assert without_old_words(told, LAST) == told
    assert without_old_words(
        '"Ten gold, as promised," she says. "Mind the step."', LAST
    ).startswith('"Ten gold')


def test_it_doesnt_end_on_an_old_line() -> None:
    new = "The cart rolls over the crack and comes to rest with one wheel in the gutter. " * 3
    told = f'{new}Hobb laughs until he coughs. "We need to secure this area now," she says.'
    assert nothing_twice(told, LAST).endswith("Hobb laughs until he coughs.")


@pytest.mark.parametrize(
    ("told", "left"),
    [
        ('The boy darts off.\n\nNessa Underhill: "Good timing. Let’s go."', 'The boy darts off.\n\nNessa Underhill says, "Good timing. Let’s go."'),
        ("The road is quiet. Nessa: “Keep up.”", "The road is quiet. Nessa says, “Keep up.”"),
        ("The sign reads: “Closed.”", "The sign reads: “Closed.”"),
    ],
)  # fmt: skip
def test_a_story_isnt_a_play(told, left) -> None:
    assert trim_dm_text(told) == left


def test_a_success_finds_something() -> None:
    rain = (
        "As you step outside the Warm Corner Inn, the rain pelts down in sheets, and you quickly make your way to the edge of the city. "
        "Your eyes scan the bustling streets and narrow alleyways, searching for another bridge."
    )
    assert came_to_nothing(rain)
    assert not came_to_nothing(f"{rain} A rope bridge hangs between two warehouses.")
    assert not came_to_nothing("You search the alley and find a rope bridge.")


@pytest.mark.parametrize(
    ("move", "free"),
    [
        ("Ask locals for directions", True),
        ("I ask around for news.", True),
        ("I take the parchment. 'I'll speak with the bridge-warden and see what I can do,' I say, nodding to Darrick.", True),
        ("\"I'll help you, but only for twenty gold,\" I say.", False),
        ("I'll talk to the warden and convince him.", False),
    ],
)  # fmt: skip
def test_no_dice_for_a_yes_or_for_directions(move, free) -> None:
    asks = RollDecisionOutput(action_summary="", requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="", lore_query="")  # fmt: skip
    assert _only_asks(asks, move) is free


def test_whoever_is_asked_again_says_it_again() -> None:
    told = '"They were made by a professional, not someone from around here. Look at the edges," he says.'
    assert "professional" not in without_old_words(told, LAST)
    assert "professional" in without_old_words(told, LAST, "Were they made by a professional?")
    price = '"Thirty-five silver, no haggling. But you can look for free," he says.'
    assert without_old_words(price, ['"Thirty-five silver, no haggling," he says.']) == price


def test_word_for_word_is_enough() -> None:
    last = ['Thad narrows his eyes. "What are you up to now?" he calls out.']
    told = 'Thad steps closer. "What are you up to now? That box belongs to my aunt," he says.'
    assert (
        without_old_words(told, last)
        == 'Thad steps closer. "That box belongs to my aunt," he says.'
    )


def test_the_tower_looms_twice_and_then_it_just_stands_there() -> None:
    from dndllm26.game.gestures import without_the_same_mood

    last = [
        "The Old Finger, the solitary tower of the burnt castle, stands dark and foreboding against the gray clouds.",
        "You notice the Old Finger, the last standing tower of a burnt castle, its silhouette stark against the sky.",
        "The rain is falling softly outside.",
    ]
    talk = "“Look, Tilda, I’m trying to keep this place safe,” Jarek says. Gil is still nearby, and he hops from one foot to the other while he waits for you."
    told = f"{talk} The Old Finger looms ahead, its dark silhouette standing out against the gray clouds."
    assert without_the_same_mood(told, last) == talk
    assert without_the_same_mood(told, last[1:]) == told  # once is allowed
    news = f"{talk} The Old Finger looms ahead, and its silhouette suddenly has a light in it."
    assert without_the_same_mood(news, last) == news

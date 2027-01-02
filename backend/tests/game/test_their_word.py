"""Ten gold if he stays calm. He stayed calm."""

from __future__ import annotations

from dataclasses import replace

import pytest

from dndllm26.game.their_word import asks_for_it, their_word_line, words_given
from dndllm26.game.types import Word, WorldSnapshot
from dndllm26.game.world import _errands

NAMES = ["Elara", "Thaddeus", "Mother Quill"]
ASKS = (
    'Elara approaches you with a worried expression. "Corin, I appreciate your effort, but Thaddeus is a difficult one," she says. '
    '"If you could find a way to keep the peace, I’d be in your debt. And if you manage to keep Thaddeus calm for the night, I’ll pay you ten gold pieces." She looks at you.'
)
PLAYS = ("Roll", "Charisma (Performance): 1d20+5 -> [10] +5 = 15 vs DC 15: success")
NICE = 'As you play, the guests relax. Elara offers you a grateful nod. "Thank you, Corin. Your music is doing wonders," she says.'
PAID = 'Elara counts ten gold pieces into your hand. "You have earned it," she says.'


def test_what_was_promised_is_written_down() -> None:
    (one,) = words_given([("DM", ASKS)], NAMES)
    assert (one.who, one.pay, one.earned) == ("Elara", "ten gold pieces", False)
    assert "keep Thaddeus calm for the night" in one.said


def test_it_may_be_earned_once_something_went_well_and_is_gone_once_its_paid() -> None:
    (one,) = words_given([("DM", ASKS), ("Player", "Play music"), PLAYS, ("DM", NICE)], NAMES)
    assert one.earned
    assert words_given([("DM", ASKS), PLAYS, ("DM", NICE), ("DM", PAID)], NAMES) == ()


@pytest.mark.parametrize(
    "scene",
    [
        'Elara shrugs. "A room is two gold pieces a night, if you want one," she says.',
        'Elara shrugs. "If you break it, you owe me ten gold pieces," she says.',
        'Elara sighs. "He lost ten gold pieces at cards last night," she says.',
        'Elara leans in. "If you find the crown, I\'ll pay you nine thousand gold pieces," she says.',
        'Elara counts ten gold into your hand. "I said I would pay you ten gold if you kept him calm," she says.',
    ],
)  # fmt: skip
def test_not_every_sum_is_a_promise(scene) -> None:
    assert words_given([("DM", scene)], NAMES) == ()


WORD = (
    Word("Elara", "ten gold pieces", "If you keep Thaddeus calm, I’ll pay you ten gold pieces."),
)
EARNED = (replace(WORD[0], earned=True),)


def test_the_storyteller_hears_of_it_when_it_may_be_time() -> None:
    assert their_word_line("I look around", WORD, NICE) == ""
    assert their_word_line("I play on", WORD, NICE, won=False) == ""
    assert "ten gold pieces, all of it" in their_word_line("I play on", WORD, NICE, won=True)
    assert "ten gold pieces, all of it" in their_word_line(
        "I talk to Elara", EARNED, "An empty road."
    )
    assert their_word_line("I walk on", EARNED, "An empty road.") == ""
    assert "what is still missing" in their_word_line("Elara, where is my money?", WORD, NICE)


def test_nobody_rolls_to_be_paid() -> None:
    assert asks_for_it("Ask Elara for the ten gold pieces you were promised.", WORD)
    assert not asks_for_it("Ask Elara for the ten gold pieces you were promised.", ())
    assert not asks_for_it("Ask Elara about Thaddeus.", WORD)


def test_asking_for_it_is_an_idea() -> None:
    here = WorldSnapshot(
        "The inn", "", "Elara wipes the bar and smiles at you.", (), words_given=EARNED
    )
    due = "Ask Elara for the ten gold pieces you were promised."
    assert due in _errands(here)
    assert due not in _errands(replace(here, scene_summary="An empty road."))
    assert due not in _errands(replace(here, words_given=WORD))

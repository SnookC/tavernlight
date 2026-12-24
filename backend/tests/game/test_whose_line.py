"""What the hero says is the player's to write."""

from __future__ import annotations

from dndllm26.game.text import (
    called_rightly,
    leave_to_player,
    stop_where_the_hero_speaks,
    without_stock_endings,
)

MOVE = "I lower my rapier. Dobbin! It's me, Cora. What are you doing in here, and what's in that notebook?"
FIRST = (
    "Dobbin Marsh regards you warily but his demeanor softens as he recognizes you. \"Cora, I didn't "
    'expect to see you here," he says, lowering the notebook. "I was following up on some leads."'
)


def test_a_scene_ends_where_the_hero_would_answer() -> None:
    told = (
        f'{FIRST}\n\n"What leads, Dobbin? And why at night?"\n\n'
        'Dobbin gestures to the notebook. "These notes contain sightings."'
    )
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST
    assert leave_to_player(told, MOVE) == FIRST


def test_you_consider_and_then_offer() -> None:
    told = f'{FIRST}\n\nYou consider his words, then offer a compromise. "Let\'s work together."\n\nHe nods.'
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST


def test_a_bare_line_that_gets_an_answer_was_the_heros() -> None:
    told = f'{FIRST}\n\n"Tell me more about it."\n\n"Bits and pieces," he replies.'
    assert stop_where_the_hero_speaks(told, MOVE) == FIRST


def test_others_may_talk_on() -> None:
    goes_on = f'{FIRST}\n\n"It is a long story."\n\nRain drums on the roof.'
    assert stop_where_the_hero_speaks(goes_on, MOVE) == goes_on
    another = f'{FIRST}\n\nA rat runs over your boot. "Shoo," says Dobbin.'
    assert stop_where_the_hero_speaks(another, MOVE) == another
    # What the player really wrote may be told.
    own = f'{FIRST}\n\n"What are you doing in here, and what\'s in that notebook?"\n\nHe sighs.'
    assert stop_where_the_hero_speaks(own, MOVE) == own
    short = 'Dobbin nods. "Yes."\n\n"Why, Dobbin?"\n\n"Because," he says.'
    assert stop_where_the_hero_speaks(short, MOVE) == short


def test_endings_that_say_nothing_are_left_out() -> None:
    told = (
        'You hold the map up to the light. "Worth fifty gold," says Dobbin, and his eyes narrow.\n\n'
        "You and Dobbin now stand ready to delve deeper into the mystery.\n\n"
        "The ancient map and your new ally await your next move."
    )
    assert without_stock_endings(told).endswith("his eyes narrow.")
    ghost = "The ghost vanishes into the wall, leaving you with no answers and a sense of unease."
    assert without_stock_endings(ghost) == "The ghost vanishes into the wall."
    mill = (
        '"I was waiting for a scholar named Elric," says Dobbin. "He didn\'t come."\n\nYou and Dobbin '
        "now stand ready to explore the mill, the map in hand. The rain falls outside, its gentle "
        "patter a reminder of the mystery that lies within."
    )
    assert without_stock_endings(mill).endswith('"He didn\'t come."')
    ponder = "She closes the door, leaving you to ponder the strange encounter. Rain falls."
    assert without_stock_endings(ponder) == "She closes the door. Rain falls."


def test_other_endings_stay() -> None:
    for told in (
        'The captain folds his arms. "We await your answer," he says.',
        "A long table, and at its end a chair that is far too small. Somebody has just left it.",
        "The mystery deepens.",
        "He is gone, leaving you the key.",
    ):
        assert without_stock_endings(told) == told


def test_a_halfling_is_called_a_halfling() -> None:
    told = (
        '"What do you want, human?" it asks. A human, tall and thin, looks up. "Come in, Halfling."'
    )
    assert called_rightly(told, "Halfling") == (
        '"What do you want, halfling?" it asks. A human, tall and thin, looks up. "Come in, Halfling."'
    )
    assert called_rightly(told, "") == told

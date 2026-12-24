"""What the hero says is the player's to write."""

from __future__ import annotations

from dndllm26.game.text import leave_to_player, stop_where_the_hero_speaks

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

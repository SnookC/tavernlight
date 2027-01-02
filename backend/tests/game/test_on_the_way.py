"""A way is as long as it's told."""

from __future__ import annotations

from dndllm26.game.missed import nobody_says_what_was_missed
from dndllm26.game.on_the_way import there_at_last

DOWN = [
    ("Player", "I grasp the lantern tightly and begin to descend the steps, my footsteps echoing in the silence."),
    ("DM", "The steps continue downward."),
    ("Player", "I hold the lantern high and step carefully down the next set of steps."),
    ("Roll", "Strength (Athletics): failure"),
    ("DM", "The steps go on."),
]  # fmt: skip


def test_on_the_third_move_the_hero_is_there() -> None:
    move = "I grip the torch and descend the final steps."
    assert "for 3 moves" in there_at_last(move, DOWN)
    assert there_at_last(move, [*DOWN, ("Player", move)]), "the move itself doesn't count twice"
    assert not there_at_last(move, DOWN[:2])
    assert not there_at_last("I search the steps for marks.", DOWN)
    talked = [*DOWN, ("Player", '"Who is down there, and what do you want from us?"')]
    assert not there_at_last(move, talked)


def test_unsure_what_was_missed() -> None:
    told = "A small rat scurries across the floor, and its feet are the only sound in the whole long tunnel under the well. You pause, unsure if you missed something crucial in the darkness."
    assert nobody_says_what_was_missed(told).endswith("under the well.")

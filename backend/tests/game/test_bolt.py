"""A wizard who raises a hand against a rat is in a fight, and so is whoever the rat leaps at."""

from __future__ import annotations

import pytest

from dndllm26.game.combat import assess_combat

SCENE = (
    "A giant rat sits under a pile of sacks and bares its teeth. Brock Larkin keeps to the door."
)


@pytest.mark.parametrize(
    ("move", "fight"),
    [
        ("I approach the giant rat slowly, raising my hand to summon a bolt of lightning.", True),
        ("I raise my staff and send a ray of frost at the giant rat.", True),
        ('"I raise my staff and send a ray of frost at the giant rat."', True),
        ("I hurl a bolt of fire at Brock.", True),
        ("I summon a ball of light.", False),
        ("I summon a bolt of lightning into the air to scare the giant rat.", False),
        ("I summon a bolt of lightning to light the candle.", False),
        ("I ask Brock whether he could throw fire at the rat.", False),
        ("I cast a spell to start the fire for the cook.", False),
    ],
)
def test_a_bolt_is_a_blow(move, fight) -> None:
    found = assess_combat(move, known_npcs=["Brock Larkin, a rat catcher"], context_text=SCENE)
    assert found.starts is fight


def test_a_rat_that_leaps_is_a_fight() -> None:
    told = "The giant rat bursts out from the undercroft. It leaps towards you with a menacing growl, its claws extended."
    assert assess_combat("Ask what is cheap today.", told, context_text=SCENE).starts
    assert not assess_combat(
        "I wait.", "The boy leaps over the wall and runs toward you.", context_text=SCENE
    ).starts

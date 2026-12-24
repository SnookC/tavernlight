"""A fight starts when the player says so, not when the word turns up in what they say."""

import pytest

from dndllm26.game.combat import assess_combat


@pytest.mark.parametrize(
    "move",
    [
        "A dragon?! What do baby dragons like? I'd rather bribe it with food than fight it.",
        "I don't want to fight.",
        "I try to calm him down before they attack.",
        "I ask what happened in the fight.",
        "Should I attack? What would happen?",
        "I hide until the men who fight in the yard are gone.",
        "I would never strike a child.",
        "I tell the guard I'm not here to kill anybody.",
        "I ask if the wolves attack at night.",
        "If they attack, I run.",
        "I sneak past instead of fighting.",
        "I avoid the fight and slip out.",
        "I study how they fight.",
        "Is there a way to win without a fight?",
        'I read the note aloud: "Kill the king at dawn."',
        "I follow the guards into the fight club and watch.",
    ],
)
def test_talk_of_a_fight_is_no_fight(move: str) -> None:
    assert not assess_combat(move).starts


@pytest.mark.parametrize(
    "move",
    [
        "I attack the goblin!",
        "I want to attack him.",
        "Can I attack the goblin with my rapier?",
        "I shoot the wolf.",
        "I don't care who he is. I stab him.",
        "If that's how he wants it, fine: I strike first.",
        "Enough talk! I fight them.",
        "I start a fight with the biggest one.",
        "I jump down and kill the bandit.",
        "I charge.",
        "I accept the duel.",
        "I'll fight you!",
        "We attack at dawn. I attack the first guard I see.",
        "Without another word I stab the cultist.",
    ],
)
def test_meaning_it_is(move: str) -> None:
    assert assess_combat(move).starts

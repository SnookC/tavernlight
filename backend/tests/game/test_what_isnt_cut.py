"""What the GM may write, and lost all the same: found in the rehearsals of New Year's Day."""

from __future__ import annotations

import pytest

from dndllm26.game.telling import sound_until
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


@pytest.mark.parametrize(
    "action,sentence",
    [
        ("Help Wat set up", "You nod and start to help him set up, your movements steady and quiet."),
        ("Accept the role.", "You nod to Margret, accepting the role of juror."),
        ("Talk to another guest", "You decide to approach another guest, a woman with a worn book beside her plate."),
        ("I offer to carry the basket.", "You nod and take the basket from her."),
    ],
)  # fmt: skip
def test_doing_what_the_player_chose_is_no_decision(action: str, sentence: str) -> None:
    """Three of six alarms on the afternoon of New Year's Day were false."""
    assert leave_to_player("A cart rolls by." + REST + " " + sentence, action).endswith(sentence)


@pytest.mark.parametrize(
    "action,sentence",
    [
        ("I look at the boats.", "You agree to pay him twenty gold for the boat."),
        ("Talk to Lira", "You nod, accepting the swatch and tucking it into your pack."),
        ("Speak with Roran", "You nod, your mind already turning over the clues."),
        ("Help Wat set up", "You decide to sell Wat your horse."),
        ("Talk to another guest", "You agree to spy on the guest for her."),
    ],
)
def test_and_anything_more_still_is(action: str, sentence: str) -> None:
    told = leave_to_player("A cart rolls by." + REST + " " + sentence, action)
    assert sentence not in told


def test_what_is_heard_on_the_way_stays() -> None:
    sentence = (
        "As you continue to walk along the bridge, the sounds of looms and laughter fill the air."
    )
    told = leave_to_player(
        "Lira smiles." + REST + " " + sentence, "I coil the yarn and give it back to her."
    )
    assert told.endswith("The sounds of looms and laughter fill the air.")


@pytest.mark.parametrize(
    ("action", "line"),
    [
        ("Offer the old woman help with her basket of eggs", 'You offer, "Old Berta, might I help you with those eggs?"'),
        ("Tell the ferryman that I need to get across tonight", 'You call out to Harrow, "I need to get across tonight."'),
        ("Warn the miller about the rats in his grain", '"There are rats in your grain, miller," you say.'),
        ("Offer the guard 5 gold to look away", 'You say, "Five gold if you look away, guard."'),
    ],
)  # fmt: skip
def test_what_the_player_chose_to_say_may_be_said(action, line) -> None:
    scene = f"The rain lashes against the pier. Berta is hunched over her basket of eggs. {line} A goat bleats."
    assert leave_to_player(scene, action) == scene
    assert sound_until(scene, action) == len(scene)


@pytest.mark.parametrize(
    ("action", "line"),
    [
        ("Offer the old woman help with her basket of eggs", 'You say, "I swear that I will carry eggs for you all my life."'),
        ("Ask the ferryman what the crossing costs", 'You say, "I will pay you 10 gold for the crossing, ferryman."'),
        ("Look for the silver ring under the bed", '"I have lost a silver ring," you say, smiling.'),
        ("Greet the miller", 'You say, "My brother was killed by goblins, and I seek revenge."'),
    ],
)  # fmt: skip
def test_and_what_they_didnt_say_still_goes(action, line) -> None:
    scene = f"The rain lashes against the pier. Berta is hunched over her basket of eggs. {line} A goat bleats."
    assert line not in leave_to_player(scene, action)

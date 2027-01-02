"""How hard is it, honestly? And nobody rolls for walking down a path."""

from __future__ import annotations

import pytest

from dndllm26.game.honest import hands_it_over, honest_dc, is_talk, just_goes
from dndllm26.rehearsal.player import _plain

ROOM = "The galley is tidy. Eight bowls stand on the table, and the soup is still warm."


@pytest.mark.parametrize(
    ("skill", "move", "scene", "dc"),
    [
        ("Investigation", "Examine the notes and diagrams", ROOM, 10),
        ("Investigation", "Examine Eli's fishing gear", ROOM, 10),
        ("Investigation", "Search the merchant's ledger", ROOM, 10),
        ("Perception", "I look around and listen.", ROOM, 10),
        ("Investigation", "Search the galley from end to end", ROOM, 15),
        ("Investigation", "Look for something you have missed.", ROOM, 15),
        ("Investigation", "Examine the door", "Somebody has hidden a trap in this door, you're sure of it.", 15),
        ("Investigation", "Search the logbook for clues", "The pages are burned and smudged.", 15),
        ("Investigation", "Search the wall", "The panel has been expertly fitted.", 20),
        ("Persuasion", "Ask about the notes", ROOM, 15),
    ],
)  # fmt: skip
def test_how_hard_it_is(skill, move, scene, dc) -> None:
    assert honest_dc(skill, move, scene, 15) == dc
    assert honest_dc(skill, move, scene, 20) == 20 and honest_dc(skill, move, scene, 10) == 10


@pytest.mark.parametrize(
    ("skill", "move", "scene", "free"),
    [
        ("Perception", "Press on down the path and see where it leads.", ROOM, True),
        ("Athletics", "Press on down the stairs and see where it leads.", ROOM, True),
        ("Athletics", "Press on down the stairs and see where it leads.", "The stairs are broken, and half of them hang over the water.", False),
        ("Perception", "I walk on, my eyes sharp for any signs of trouble.", ROOM, False),
        ("Survival", "I follow the tracks into the wood.", ROOM, False),
        ("Acrobatics", "I walk along the narrow ledge.", ROOM, False),
        ("Stealth", "I go inside.", ROOM, False),
    ],
)  # fmt: skip
def test_the_hero_can_walk(skill, move, scene, free) -> None:
    assert just_goes(skill, move, scene) == free


def test_a_letter_is_no_lie_and_an_explanation_no_sleight_of_hand() -> None:
    assert hands_it_over("Deception", "Deliver the letter to its intended recipient")
    assert not hands_it_over("Deception", "I hand her a false letter and pretend it's his.")
    assert is_talk("Sleight of Hand", "I carefully explain that I have information about the strongbox.")  # fmt: skip
    assert not is_talk("Sleight of Hand", "I tell him a story and slip the key out of his pocket.")
    assert not is_talk("Persuasion", "I explain it.")


@pytest.mark.parametrize(
    ("typed", "move"),
    [
        ("\"I nod, assessing the situation. 'Follow me. I'll get you to Greenwillow safely.'\"", 'I nod, assessing the situation. "Follow me. I\'ll get you to Greenwillow safely."'),
        ('"I nod to Agnes, pocketing the brass button, and follow her to the table."', "I nod to Agnes, pocketing the brass button, and follow her to the table."),
        ('"I accept your offer, Edmund. Twenty gold pieces it is."', '"I accept your offer, Edmund. Twenty gold pieces it is."'),
        ('"Where is the key?"', '"Where is the key?"'),
        ('I say "no".', 'I say "no".'),
    ],
)  # fmt: skip
def test_a_deed_isnt_spoken(typed, move) -> None:
    assert _plain(typed) == move

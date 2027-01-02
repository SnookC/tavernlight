"""The whole village needs a rope, and the hero has one in the pack. And a shield that isn't Shield."""

from __future__ import annotations

import pytest

from dndllm26.game.has_it_already import bring_it_out, called_for, has_it_line
from dndllm26.game.overdue import rises_line
from dndllm26.game.spellcasting import was_named

PACK = ["light crossbow", "dagger (2)", "backpack", "rope", "torch (10)", "flask of oil (2)", "rations (10)", "5 gp"]  # fmt: skip


@pytest.mark.parametrize(
    ("scene", "thing"),
    [
        ('"Brute force won’t suffice. We need a rope or a grappling hook," Eddin says.', "rope"),
        ("“If only somebody had a light!” a voice calls up the shaft.", "torch"),
        ("“Please, have you any food?” the boy asks.", "rations"),
        ("“Bring me a good strong rope,” she says.", "rope"),
        ("“The rope has snapped,” she says.", ""),
        ("A rope hangs from the beam. You need a moment to get used to the dark.", ""),
        ("“I need a grappling hook,” she says.", ""),
        ("“I have no quarrel with you,” he says.", ""),
    ],
)
def test_what_they_call_for_is_in_the_pack(scene, thing) -> None:
    assert called_for(scene, PACK) == thing
    assert bool(has_it_line(scene, PACK)) is bool(thing)


def test_a_beginner_gets_the_idea() -> None:
    assert bring_it_out("“We need a rope!” he shouts.", PACK) == ["Take the rope out of your pack."]
    assert bring_it_out("“We need a rope!” he shouts.", ["explorer's pack"]) == [
        "Take the rope out of your pack."
    ]
    assert bring_it_out("“We need a rope!” he shouts.", ["dagger"]) == []
    assert "The hero has a rope in the pack already" in has_it_line("“We need a rope!”", PACK)


@pytest.mark.parametrize(
    ("spell", "said", "told", "named"),
    [
        ("Shield", "I call upon the spirits of the earth to aid me.", "He watches closely.", False),
        ("Shield", "I free my hands to hold my staff and shield.", "", False),
        ("Shield", "I cast Shield.", "", True),
        ("Healing Word", "I press my fingers to the wound, muttering a healing incantation.", "", True),
        ("Healing Word", "I bandage the healing wound.", "", False),
        ("Magic Missile", "I let fly.", "Three darts of Magic Missile hiss past.", True),
        ("Detect Magic", "I close my eyes and try to detect hidden magic with a spell.", "", True),
        ("Detect Magic", "I cast a spell to open the door.", "", False),
    ],
)  # fmt: skip
def test_a_slot_is_spent_on_what_was_named(spell, said, told, named) -> None:
    assert was_named(spell.casefold(), said, told) is named


def test_a_storm_that_grows_and_grows_breaks() -> None:
    scenes = ["The storm outside grows more intense.", "The storm is intensifying around you.", "A storm is gathering."]  # fmt: skip
    assert "the storm is here" in rises_line(scenes)

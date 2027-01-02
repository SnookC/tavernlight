"""A nod, and the dice said that the librarian didn't like it."""

import pytest

from dndllm26.game.honest import just_goes, means_nothing_by_it, only_talks
from dndllm26.game.pronouns import foes_line


@pytest.mark.parametrize(
    "action",
    [
        "I nod to Doctor Cole, then glance back at the library door, wondering if I should check inside for any clues before waiting.",
        "I take a deep breath, straighten my shoulders, and step forward, my eyes locked on Lady Philippa’s, silently asking for strength.",
        "I nod to Tilly as she leaves, then turn to Lady Philippa with a serious expression.",
        "I bow my head slightly, tuck the map away, and exit the library without another word, planning my next move outside.",
        "Wait.",
    ],
)
def test_nobody_has_tried_anything(action: str) -> None:
    assert means_nothing_by_it("Perception", action) and means_nothing_by_it("Persuasion", action)


@pytest.mark.parametrize(
    "action",
    [
        "I nod, and say: “You can trust me.”",
        "I smile and tell him that I'm the new warder.",
        "I glance at the guard and slip the key into my sleeve.",
        "I wait behind the curtain, listening for steps.",
        "I lean back and study his face for a sign of fear.",
        "I raise my sword and step forward.",
        "I hold out my hand to calm the wolf.",
    ],
)
def test_these_have(action: str) -> None:
    assert not means_nothing_by_it("Persuasion", action)


def test_a_map_can_be_followed() -> None:
    assert just_goes("Perception", "Follow the map to the chapel.", "Rain falls on the cloister.")
    assert not just_goes("Perception", "I follow the map and look for traps.", "Rain falls.")


def test_the_librarian_stays_who_she_is() -> None:
    scenes = [
        "A stern librarian comes out, her eyes on the map in your hand.",
        "The librarian folds her arms. “Out,” she says.",
    ]
    assert foes_line(["The librarian"], scenes) == "The librarian is a woman."
    assert foes_line(["Wolf"], ["The wolf bares its teeth."]) == ""
    assert foes_line(["Guard"], ["The guard lifts his hand.", "The guard lifts her hand."]) == ""


@pytest.mark.parametrize(
    "action",
    ["Talk to Mrs. Amory", "Talk some more with Kit.", "Ask Sanchia more", "Speak to the old porter.", "I have a word with Basil."],
)  # fmt: skip
def test_a_conversation_has_only_begun(action: str) -> None:
    assert only_talks("Persuasion", action)


@pytest.mark.parametrize(
    "action",
    ["Talk the guard into opening the gate.", "Ask the smith for a discount.", "Talk to Basil to win him over.", "I speak to the crowd and convince them to go home.", "Ask Lady Crane to let you go."],
)  # fmt: skip
def test_but_this_one_wants_something(action: str) -> None:
    assert not only_talks("Persuasion", action)


def test_nobody_is_talked_into_what_they_asked_for() -> None:
    from dndllm26.game.honest import goes_along

    asked = "She nods. “You're looking for answers, aren't you?” she whispers. “I know something, but it's dangerous. We need to talk in private.”"
    lead = '"I nod reassuringly. "Lead the way, Merewen. There\'s a quiet tavern near here where we won\'t be overheard."'
    assert goes_along("Persuasion", lead, asked)
    assert goes_along(
        "Persuasion", "“Of course,” I say. “I'll come.”", "“Please help us,” he says."
    )
    assert not goes_along("Persuasion", lead, "“Leave me alone,” she says.")
    assert not goes_along("Persuasion", "“Of course, but give me ten gold first.”", asked)
    assert not goes_along("Stealth", "I follow her.", asked)

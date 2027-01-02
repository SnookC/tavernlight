"""She shakes her head. That her concern is evident, nobody has to be told."""

from __future__ import annotations

import pytest

from dndllm26.game.overdue import rises_line
from dndllm26.game.text import leave_to_player, once_is_enough, without_stock_endings

SHIP = "You lift the lid on one cask and find only dust, not oil, and a thin layer of green powder under the false bottom."


@pytest.mark.parametrize(
    ("told", "left"),
    [
        ("Elara sighs heavily and shakes her head, her concern evident.", "Elara sighs heavily and shakes her head."),
        ("The guests exchange glances, their discomfort clear. Hob coughs.", "The guests exchange glances. Hob coughs."),
        ("The guests exchange uneasy glances, the tension in the room palpable.", "The guests exchange uneasy glances."),
        ("He nods, his relief plain on his face.", "He nods."),
        ('"It was dark, the stars clear. We saw it," she says.', '"It was dark, the stars clear. We saw it," she says.'),
        ("Behind the mill the water is cold, and clear.", "Behind the mill the water is cold, and clear."),
    ],
)  # fmt: skip
def test_a_look_says_it_already(told, left) -> None:
    assert once_is_enough(told) == left


@pytest.mark.parametrize(
    "end",
    [
        "The ship's secrets remain hidden, and the green powder offers more questions than answers.",
        "The ship’s secrets remain hidden, and the green powder offers no further clues.",
        "The tension in the room remains palpable.",
        "The truth stays out of reach.",
        "The harbormaster's urgency still weighs on you, but for now, you have no more clues to follow.",
    ],
)
def test_a_scene_doesnt_end_on_what_wasnt_found(end) -> None:
    assert without_stock_endings(f"{SHIP} {end}") == SHIP


def test_what_matters_stays_at_the_end() -> None:
    for end in ("The air grows cold, and a lantern goes out.", "The letter is hidden under the third step.", "Somebody is breathing in the hold."):  # fmt: skip
        assert without_stock_endings(f"{SHIP} {end}").endswith(end)


WET = ["She glances at the rising tide.", "“The tide’s coming in fast,” she calls.", "The tide is rising fast.", "You climb aboard."]  # fmt: skip


def test_the_water_comes_in_at_last() -> None:
    assert "the tide is coming. In this scene the water is here" in rises_line(WET)
    assert "for 3 scenes" in rises_line(WET)
    assert rises_line(WET[1:]) == ""
    assert rises_line(WET[:2]) == ""
    assert "the fire is here" in rises_line(["Flames are spreading.", "The fire spreads to the roof.", "Smoke rises from the barn."])  # fmt: skip


def test_the_hero_doesnt_nod_and_go() -> None:
    said = "The harbormaster’s voice cuts through the silence from the shore. “Make sure you check the cargo hold, Odo. That’s where I think the mystery lies.”"
    move = "I climb the dock's rope ladder, key in hand, and swing aboard the Patient Margit."
    nods = "You nod, understanding the urgency in her tone, and you start towards the hold, the key clutched tightly in your hand."
    assert leave_to_player(f"{said} {nods}", move) == said


def test_a_question_between_two_answers_is_the_heros() -> None:
    before = (
        "You notice a figure huddled under a lantern, just outside the lamplighters’ quarters. Maris looks up, her eyes wide with worry. "
        "“Josune? She was here yesterday. I tried to find her, but no one knows where she is.”"
    )
    asked = "“Do you think the lamplighters might know more?”"
    after = "“Probably,” Maris says. “They’re meeting in the main hall.”"
    move = "I sneak off the deck, heading towards the lamplighters' district."
    assert leave_to_player(f"{before} {asked} {after}", move) == before


def test_a_line_and_whoever_says_it_are_one_sentence() -> None:
    from dndllm26.game.text import mend_quotes

    told = '"I saw you earlier." he warns. "Stay out of it." The watchman spits. “Go home.” the woman whispers.'
    assert (
        mend_quotes(told)
        == '"I saw you earlier," he warns. "Stay out of it." The watchman spits. “Go home,” the woman whispers.'
    )


def test_a_missing_mark_goes_where_the_speech_begins() -> None:
    from dndllm26.game.text import mend_quotes

    told = "Edric Voss’s eyes widen with relief. This means a great deal to me,” he says."
    assert (
        mend_quotes(told)
        == "Edric Voss’s eyes widen with relief. “This means a great deal to me,” he says."
    )

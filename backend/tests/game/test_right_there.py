"""“Look under the bed”, with somebody under it who's trying not to breathe: no dice, and there he is."""

import pytest

from dndllm26.game.honest import looks_right_there, right_there_line
from dndllm26.game.jobs import work_line


@pytest.mark.parametrize(
    "action",
    [
        "Look under the bed",
        "I look behind the curtain.",
        "Kneel down and peek under the old oak table.",
        "I check inside the broken crate",
        "Look at Tilly Marrow",
        "I glance at the guard.",
        "See what's in the top drawer",
    ],
)
def test_a_look_costs_nothing(action: str) -> None:
    assert looks_right_there("Investigation", action)
    assert looks_right_there("Persuasion", action)
    assert not looks_right_there("Stealth", action)


@pytest.mark.parametrize(
    "action",
    [
        "I search the room for clues",
        "Look around the room",
        "I look at Tilly for a sign of lying",
        "Look under the bed for hidden traps",
        "I study the baron's face while he talks",
        "I look for another passage",
        "Look at the ledger and find what was altered in it by Voss",
    ],
)
def test_finding_out_is_another_matter(action: str) -> None:
    assert not looks_right_there("Investigation", action)


def test_the_storyteller_is_told() -> None:
    assert "they see what's there" in right_there_line("Look under the bed")
    assert right_there_line("Look at Tilly Marrow") == ""
    assert right_there_line("I open the letter") == ""


def test_whoever_offers_work_is_met_where_they_are() -> None:
    offers = [("Lorcan Blythe", "The Ghost Wants a Part", "Lorcan Blythe, who manages a playhouse: …")]  # fmt: skip
    ask = "Go and see Lorcan Blythe about “The Ghost Wants a Part”."
    away = work_line(ask, offers, "The baron taps the table of his manor.")
    assert "isn't here" in away and "in a place of its own" in away
    here = work_line(ask, offers, "Lorcan Blythe leans on the stage door.")
    assert "is right here" in here and "isn't here" not in here

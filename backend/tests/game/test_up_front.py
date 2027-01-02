"""Nobody is paid before the work is done, and the story doesn't say so either."""

from __future__ import annotations

from dataclasses import replace

import pytest

from dndllm26.game.up_front import only_shown
from dndllm26.game.types import WorldSnapshot

WELL = WorldSnapshot("The north well", "", "Jorun Keel waits by the well.", ())
JOB = "Something in the Water: Jorun Keel, a physician, pays the hero 50 gp when the north well is clean. Where: the north well. Jorun Keel pays the hero exactly 50 gp."


@pytest.mark.parametrize(
    ("told", "then"),
    [
        ("Jorun Keel hands you 50 gp and a small vial.", "Jorun Keel shows you 50 gp and a small vial."),
        ("Jorun hands you a small pouch containing fifty gold pieces.", "Jorun shows you a small pouch containing fifty gold pieces."),
        ("Keel hands over a pouch of coins. “Hurry.”", "Keel shows you a pouch of coins. “Hurry.”"),
        ("Jorun Keel presses a purse of 50 gold into your hand.", "Jorun Keel shows you a purse of 50 gold."),
        ("Jorun Keel hands you a lantern.", "Jorun Keel hands you a lantern."),
        ("Jorun Keel hands you 7 gp for the rope.", "Jorun Keel hands you 7 gp for the rope."),
        ("A stranger hands you 50 gp.", "A stranger hands you 50 gp."),
    ],
)  # fmt: skip
def test_the_money_is_only_shown(told, then) -> None:
    assert only_shown(told, replace(WELL, jobs=(JOB,))) == then


def test_and_handed_over_once_the_hero_has_been_there() -> None:
    told = "Jorun Keel hands you 50 gp."
    done = replace(WELL, jobs=(JOB,), been_there=("Something in the Water",))
    assert only_shown(told, done) == told
    offer = ("Jorun Keel", "Something in the Water", "Jorun Keel, a physician, offers a job. Pays 50 gp when it's clean.")  # fmt: skip
    assert only_shown(told, replace(WELL, work_on_offer=(offer,))) == "Jorun Keel shows you 50 gp."  # fmt: skip

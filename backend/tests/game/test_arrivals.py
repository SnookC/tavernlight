"""Whoever goes to the undercroft is in the undercroft."""

from __future__ import annotations

import asyncio

import pytest

from dndllm26.game.arrivals import in_period, stayed_behind
from dndllm26.game.honest import asks_around
from dndllm26.game.narration import told_afresh

MARKET = (
    "Ezra Bellweather, his wide smile still in place, nods at you. “Got your ears tuned for the best deals, Corin? The undercroft can wait.” The scent of fresh bread "
    "wafts from a nearby vendor, and the market’s lively atmosphere demands your attention."
)
THERE = "The undercroft is darker than you remember, and something has moved the barrels since this morning. Two small eyes look at you from the far end, and then they're gone."
GO = "I go to the undercroft of the corn exchange."


def test_the_scene_has_to_come_along() -> None:
    assert stayed_behind(MARKET, GO) == "the undercroft of the corn exchange"
    assert not stayed_behind(THERE, GO)


@pytest.mark.parametrize(
    "move",
    ["I go to sleep.", "I go to the market and look for rope.", "I go to see Edric Voss.", "Talk to Ezra", "I go to the far end, sword in hand.", "I go to war."],
)  # fmt: skip
def test_only_a_move_that_just_goes(move) -> None:
    assert not stayed_behind(MARKET, move)


def test_it_is_told_again_once() -> None:
    class Teller:
        goes_on = False

        def __init__(self, draft: str) -> None:
            self.draft, self.prompts = draft, []

        async def stream_dm(self, _system, prompt, **_more):
            self.prompts.append(prompt)
            yield self.draft

    def tell(teller) -> str:
        return asyncio.run(told_afresh(teller, "s", "p", MARKET, [], narration_style="balanced", action=GO))  # fmt: skip

    teller = Teller(THERE)
    assert (
        tell(teller) == THERE
        and "is at the undercroft of the corn exchange now" in teller.prompts[0]
    )
    assert tell(Teller(MARKET)) == MARKET


def test_nobody_has_a_flashlight() -> None:
    assert in_period("He comes out with a flashlight in hand.") == "He comes out with a lantern in hand."  # fmt: skip
    assert in_period("Call the police!") == "Call the watch!"


def test_asking_around_is_free() -> None:
    assert asks_around("Persuasion", "Ask who can help with “The Goose War”.")
    assert asks_around("Persuasion", "Ask someone nearby what they know.")
    assert not asks_around("Persuasion", "Ask if he'd lend me his boat")
    assert not asks_around("Deception", "Ask who can help")

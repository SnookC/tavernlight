"""A storyteller that only copies the last scene is asked once more."""

from __future__ import annotations

import asyncio

from dndllm26.game.narration import told_afresh
from dndllm26.game.text import mostly_told_before, without_echoes

LAST = (
    "Sergeant Aldrin approaches your stall, accompanied by two guards. \"We've received a report of "
    'suspicious activity near the abandoned mill," he says, his tone serious. "We need you to '
    'investigate and ensure everything is secure."'
)
COPY = f"{LAST} The rain begins to fall more steadily."
NEW = (
    '"Lights," says Aldrin. "Blue ones, three nights running, and a cart with no horse." One of the '
    'guards spits over his shoulder. Aldrin counts fifty gold pieces back into his own purse. "When '
    'you come back," he says.'
)


class Teller:
    def __init__(self, *drafts: str) -> None:
        self.drafts, self.prompts = list(drafts), []

    async def stream_dm(self, _system, prompt, *, narration_style):
        self.prompts.append(prompt)
        yield self.drafts.pop(0)


def _tell(teller: Teller, draft: str) -> str:
    return asyncio.run(told_afresh(teller, "s", "p", draft, [LAST], narration_style="balanced"))  # type: ignore[arg-type]


def test_a_copied_scene_is_told_again() -> None:
    assert mostly_told_before(COPY, [LAST]) and not mostly_told_before(NEW, [LAST])
    teller = Teller(NEW)
    assert _tell(teller, COPY) == NEW
    assert "repeated the last scene" in teller.prompts[0]


def test_a_new_scene_costs_nothing_more() -> None:
    assert _tell(Teller(), NEW) == NEW


def test_a_scene_that_broke_off_is_told_in_full() -> None:
    teller = Teller(NEW)
    assert _tell(teller, "As the bargemen") == NEW and "in English only" in teller.prompts[0]
    assert _tell(Teller("Rain."), "As the bargemen") == "As the bargemen"


def test_a_second_copy_is_no_better_than_the_first() -> None:
    assert _tell(Teller(COPY), COPY) == COPY
    assert without_echoes(COPY, [LAST]) == COPY  # hardly anything else would be left

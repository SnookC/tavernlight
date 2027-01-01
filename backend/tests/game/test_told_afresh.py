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

    async def stream_dm(self, _system, prompt, *, narration_style, **_more):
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


ASKS = (
    "Ysolde Crane opens the door of The New Business, her expression cautious as she recognizes you. “Cora, what "
    "brings you here?” she asks, her voice tinged with suspicion.\n\n“I need to see the bill of sale for this "
    "place,” you reply, holding out your hand expectantly."
)
KNOCK = "I read the note, and then I knock and ask Ysolde Crane for the bill of sale."
ANSWERS = (
    "Ysolde pulls a drawer out onto the floor and digs. “It was here on Monday,” she says. The bill of sale is "
    "gone, and in its place lies a visiting card with a muddy thumbprint on it. She holds it up to the lamp."
)


def test_a_question_that_was_answered_before_is_no_scene() -> None:
    def tell(teller: Teller, draft: str, action: str) -> str:
        return asyncio.run(
            told_afresh(teller, "s", "p", draft, [LAST], narration_style="balanced", action=action)  # type: ignore[arg-type]
        )

    teller = Teller(ANSWERS)
    assert tell(teller, ASKS, KNOCK) == ANSWERS and "said and heard already" in teller.prompts[0]
    assert tell(Teller("Hm."), ASKS, KNOCK) == ASKS
    assert tell(Teller(), ANSWERS, KNOCK) == ANSWERS  # and nothing more is asked
    alone = ASKS.partition("\n")[0]
    assert tell(Teller(), alone, KNOCK) == alone  # nothing was cut: somebody asks, that's a scene


def test_a_question_thrown_back_is_no_answer() -> None:
    from dndllm26.game.narration import _asks_it_back

    move = 'I walk to the Mint. "Good evening, Orsolya. Have you thought about my 75,000?"'
    back = "“Ah, Cora. I've been expecting you. Have you thought about my 75,000 gold pieces?” she asks."
    assert _asks_it_back(back, move)
    assert not _asks_it_back(
        "“I have,” she says. “Have you thought about what I want for it?”", move
    )
    assert not _asks_it_back(
        "“What do you want?” she asks.", '"What do you want?"'
    )  # too short to tell

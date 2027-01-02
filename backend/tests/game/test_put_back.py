"""The ledger goes back into its hiding place, and the sword into its sheath."""

from __future__ import annotations

import pytest

from dndllm26.game.coins import gave_in_words

PACK = ["longsword", "unmarked ledger", "sealed letter", "old letter", "silver key", "torch (10)", "15 gp"]  # fmt: skip


@pytest.mark.parametrize(
    ("move", "gone"),
    [
        (
            "I carefully place the ledger back in its hiding spot, then turn to Calla.",
            ["unmarked ledger"],
        ),
        (
            '"I carefully place the ledger back in its hiding spot, then turn to Calla."',
            ["unmarked ledger"],
        ),
        ("I put the key back where I found it.", ["silver key"]),
        ("I give her the key.", ["silver key"]),
        ("I give her the letter.", []),  # which one?
        ("I hand him the sealed letter.", ["sealed letter"]),
        ("I put the longsword back in its sheath.", []),
        ("I slip the ledger back into my pack.", []),
        ("I look back at the key.", []),
    ],
)
def test_what_goes_back_is_gone(move, gone) -> None:
    assert gave_in_words(move, "She watches you.", PACK) == gone


@pytest.mark.parametrize(
    ("item", "told", "same"),
    [
        ("sealed letter", "You unfold the sealed letter and read it again.", True),
        ("sealed letter", "Another sealed letter lies under it.", False),
        ("torch", "You take the torch from the wall.", False),
        ("longsword", "He hands you his longsword.", False),
        ("silver ring", "A silver ring rolls out.", False),
        ("15 gp", "He counts fifteen gold into your hand.", False),
    ],
)
def test_one_letter_stays_one_letter(item, told, same) -> None:
    from dndllm26.game.play import _the_same_one

    assert _the_same_one(item, PACK, told) is same

"""Where did you get that?"""

from __future__ import annotations

import pytest

from dndllm26.game.empty_hands import empty_hands_line, not_in_the_pack

PACK = [
    "quarterstaff",
    "explorer's pack",
    "waterskin",
    "potion of healing (2)",
    "map of the region",
    "15 gp",
]
TOLD = [
    "Beneath the false bottom lies a fine green powder. Odile hands you a small lantern with a seal on it."
]


@pytest.mark.parametrize(
    ("move", "what"),
    [
        ("I hand Odile a tattered journal and a vial of strange, luminescent liquid, saying, 'They were taken by the curse.'", "a tattered journal"),
        ('I approach the centipedes with the vial of holy water. "Back off," I hiss.', "the vial of holy water"),
        ("I pull out an old amulet and hold it up.", "an old amulet"),
        ("I show the guard my royal warrant.", "the royal warrant"),
        ("I use the silver key on the door.", "the silver key"),
    ],
)  # fmt: skip
def test_it_was_never_there(move, what) -> None:
    assert not_in_the_pack(move, PACK, TOLD) == what
    assert f"doesn't have {what}" in empty_hands_line(move, PACK, TOLD)


@pytest.mark.parametrize(
    "move",
    [
        "I drink a potion.", "I unroll my map and point to the mine.", "I light the lantern.", "I give him my hand.", "I offer her some bread.",
        "I ask Odile for the ledger.", "I pull out my handkerchief.", "I look for the logbook.", "\"Show me the amulet,\" I say.",
        "I throw the goat a carrot.", "I want to buy the ring.", "I throw my rope over the beam.", "I give the bell a ring.", "I show her the evidence.",
    ],
)  # fmt: skip
def test_nobody_is_accused_for_nothing(move) -> None:
    assert empty_hands_line(move, PACK, TOLD) == ""

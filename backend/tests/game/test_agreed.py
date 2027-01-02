"""What's agreed is agreed."""

from __future__ import annotations

from dndllm26.game.agreed import agreed_line, agreements
from dndllm26.game.said_before import who_says_what

NAMES = ["Edmund Tallow", "Agnes Tallow", "Peg"]
ASKS = "“I’ll pay you twenty gold pieces,” Edmund Tallow says. “I need someone to keep an eye on the scarecrows.” Agnes sighs."
YES = '"I accept your offer, Edmund. I’ll keep the scarecrows at bay."'
THEN = "Edmund Tallow’s face softens into a smile. “Thank you, Odo. Here’s the key to the house.”"


def test_a_yes_is_remembered_with_what_it_was_for() -> None:
    known = agreements([("DM", ASKS), ("Player", YES), ("DM", THEN)], NAMES)
    assert [who for who, _what in known] == ["Edmund Tallow"]
    assert "keep an eye on the scarecrows" in known[0][1]
    line = agreed_line("Talk to Edmund Tallow", known, "The wind picks up.")
    assert "the hero has said yes already" in line and "scarecrows" in line
    assert agreed_line("Ask Peg what she knows", known, "Edmund watches from the window.")
    assert not agreed_line("Ask Peg what she knows", known, "Peg nods.")


def test_a_maybe_isnt_a_yes() -> None:
    for said in ("What's in it for me?", "I'll think about it.", "I'll help if you pay me first.", "No.", "I look at the scarecrows."):  # fmt: skip
        assert not agreements([("DM", ASKS), ("Player", said), ("DM", THEN)], NAMES), said


def test_nothing_was_asked() -> None:
    calm = "“Lovely evening,” Agnes Tallow says."
    assert not agreements([("DM", calm), ("Player", "Yes, it is.")], NAMES)


def test_a_surname_is_shared() -> None:
    told = "“Stay with us,” Agnes Tallow says. Edmund Tallow nods. “I’ll pay you well for it.”"
    assert who_says_what(told, NAMES) == [("Edmund Tallow", "I’ll pay you well for it.")]
    told = "“Stay with us tonight, please,” Agnes Tallow says. “Nobody else would.”"
    assert [who for who, _ in who_says_what(told, NAMES)] == ["Agnes Tallow"]
    assert who_says_what("Old Tallow coughs. “Who goes there at this hour?”", ["Edmund Tallow"])

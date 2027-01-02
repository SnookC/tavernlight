"""People remember what they've told the hero."""

from __future__ import annotations

from dndllm26.game.said_before import LONGEST, remembered, they_know_each_other, who_says_what

NAMES = ("Kellen", "Garret", "Mira", "Elara", "Harbormaster Odile Crake")
MORNING = (
    "A scruffy miner named Kellen leans against the window. He turns to you, his gaze firm. “Morning, Finch,” he grunts, his voice raspy. “I need "
    "your help. There’s a job at the old mine, but it’s risky. The townsfolk say it’s cursed, but I know better."
)


def test_whoever_speaks_is_known() -> None:
    assert who_says_what(MORNING, NAMES)[0][0] == "Kellen", (
        "and the last quotation mark was forgotten"
    )
    scene = (
        "Garret’s eyes narrow. “What are you planning here?” he growls. Mira, who had lingered, comes closer. “Are you trying to sneak in?” she asks. "
        "“You shouldn’t go in there,” she whispers, glancing at Garret. “Kellen might tell you something useful.”\n\n"
        "“I only wanted to look,” you say. The sign reads “Closed for a very good Reason.”"
    )  # fmt: skip
    assert who_says_what(scene, NAMES) == [
        ("Garret", "What are you planning here?"),
        ("Mira", "Are you trying to sneak in?"),
        ("Mira", "You shouldn’t go in there,"),
        ("Mira", "Kellen might tell you something useful."),
    ]


def test_somebody_else_at_the_same_table() -> None:
    scene = "“What do you want from me?” Kellen grumbles. A barmaid, Elara, stops by Kellen’s table. “Can I get you something, sir?” she asks."
    assert who_says_what(scene, NAMES)[1] == ("Elara", "Can I get you something, sir?")


def test_going_back_to_somebody() -> None:
    said = remembered(
        [MORNING, "Garret blocks the way. “You can’t go in there, not today,” he says."], NAMES
    )
    line = they_know_each_other(
        "I go back to Kellen's table", said, "“Nobody gets past me, stranger,” says Garret."
    )
    assert "Kellen has met the hero before" in line and "There’s a job at the old mine" in line
    assert "Garret" not in line
    assert they_know_each_other("I look at the gate", said, "") == ""
    assert they_know_each_other("I ask Mira about it", said, "") == "", "they've never spoken"


def test_nobody_tells_the_same_secret_five_times() -> None:
    said = remembered([MORNING], NAMES)
    line = they_know_each_other(
        "I ask Kellen what it pays", said, "“Ten gold pieces, and not one more,” Kellen says."
    )
    assert (
        line.startswith("Kellen has told the hero already: “I need your help.")
        and "“Ten gold pieces, and not one more,”" in line
    )
    assert "None of that is said again" in line and "has met the hero before" not in line


def test_long_speeches_are_kept_short() -> None:
    said = remembered(
        ["Kellen sits down. “" + "I have a great deal to say about that mine. " * 30 + "”"] * 9,
        NAMES,
    )
    ((_, words),) = said
    assert len(words) == 1 and len(words[0]) <= LONGEST and words[0].endswith(".")

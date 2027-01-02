"""Nobody rolls for opening their mouth."""

from __future__ import annotations

import pytest

from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.rules import _a_customer, _without_a_word, just_talks, means_well, what_was_tried
from dndllm26.game.text import in_paragraphs, leave_to_player, mend_quotes, trim_dm_text


@pytest.mark.parametrize("move", [
    "Talk to the harbormaster", "Talk to Mira.", "I go and speak with Captain Redbeard at the docks", "Approach the gaunt man.", "Greet the miller",
    "I introduce myself to the priest", "I knock on the door again and call out, 'Anyone home? I need to speak with Margit.'", "Visit the temple",
    "Talk some more with Gil.", "Talk again to Kellen",
    "Go and see Wat Pickering about “The Highest Kite”.", "Ask Greta Moss about “Wanted: The Widow Skane”.", "Talk to Gorm about the dangers inside", "Talk to Pip further", "I speak with Hobb about what he saw",
])  # fmt: skip
def test_a_word_is_free(move) -> None:
    assert just_talks(move)


@pytest.mark.parametrize("move", [
    "Talk to Garret about letting me in", "Talk to Jorun about a better price", "Speak to her about the reward", "Talk my way past the guard", "Talk to the guard to get in for free", "Approach the camp quietly",
    "I knock on the door and pretend to be the postman", "Persuade the harbormaster", "Ask the guard to let me pass", "See if the door is locked", "Ask again.", "Talk the price down", "I talk to her and steal the key",
    "Speak with the baron so that he frees them",
])  # fmt: skip
def test_what_has_to_be_won_isnt(move) -> None:
    assert not just_talks(move)


def test_a_wall_of_words_gets_doors() -> None:
    first = "The ferry is late, and the rope creaks in the wet wind from the sea. " * 4
    wall = (
        first
        + "“Two coppers,” says Harrow. “And you hold the goat.” "
        + "The goat looks at you for a long time, and then it leans. " * 4
    )
    parts = in_paragraphs(wall).split("\n\n")
    assert len(parts) >= 2 and " ".join(parts).split() == wall.split(), "not a word is lost"
    assert all(one.count("“") == one.count("”") for one in parts), "nobody is cut off"
    assert in_paragraphs("Short.\n\nAnd sweet.") == "Short.\n\nAnd sweet."


def test_nobody_is_cut_off_in_a_long_speech() -> None:
    speech = "“" + "I have a great deal to say about that mine, and none of it is good. " * 9 + "”"
    assert in_paragraphs(f"Kellen sits down. {speech}") == f"Kellen sits down. {speech}"


def test_lines_between_scenes_go() -> None:
    assert (
        trim_dm_text("Mira points at the inn.\n\n---\n\nThen she goes.")
        == "Mira points at the inn.\n\nThen she goes."
    )
    assert trim_dm_text("One.\n* * *\nTwo.") == "One.\n\nTwo."


def test_a_forgotten_mark_at_the_end() -> None:
    told = "“Morning,” he grunts. “I need your help. They say it’s cursed, but I know better."
    assert mend_quotes(told) == told + "”"


@pytest.mark.parametrize(("move", "skill"), [
    ("\"Sergeant, I’ll talk to the crowd and make sure everyone gets to safety.\"", "Persuasion"),
    ("I pretend to be the sergeant: \"I'll take it from here.\"", ""),
    ("\"I'm the king's own inspector, and I'm expected.\"", ""),
])  # fmt: skip
def test_a_promise_is_no_lie(move, skill) -> None:
    decision = RollDecisionOutput(
        requires_roll=True, ability="Charisma", skill="Deception", dc=15, reason="x"
    )
    assert what_was_tried(decision, move).get("skill", "") == skill


def test_the_hero_speaks_in_more_ways_than_one() -> None:
    scene = (
        "The snake slithers closer, and its scales catch the faint light. You extend a hand cautiously, speaking in a soothing tone, “I mean you no "
        "harm, friend. I just need to get that kite.” The snake hisses, but doesn’t strike. Somebody laughs behind the wall, and a boot scrapes."
    )
    told = leave_to_player(scene, "Talk to the snake")
    assert (
        "no harm" not in told
        and told.startswith("The snake slithers closer")
        and told.endswith("a boot scrapes.")
    )


def test_whoever_means_well_has_nobody_to_win_over() -> None:
    assert means_well(
        "I approach the woman in the dark cloak, introducing myself and asking if she needs help or company."
    )
    assert means_well("I offer him a sip of water.")
    assert means_well("I place a reassuring hand on Mrs. Yarrow's shoulder.")
    assert means_well(
        "I slip closer to Tobiah, my hand reaching out to rest on his shoulder in a silent offer of support."
    )
    assert not means_well("I offer her food in exchange for what she knows.")
    assert not means_well("I offer my help if they pay me 10 gold.")
    assert not means_well("I introduce myself as the king's inspector, which is a lie.")


def test_peering_into_the_shadows_is_no_sneaking() -> None:
    decision = RollDecisionOutput(
        requires_roll=True, ability="Dexterity", skill="Stealth", dc=15, reason="x"
    )
    tried = what_was_tried(
        decision,
        "I grip my spear tightly and take a step forward, peering into the shadows where the rustling came from.",
    )
    assert tried["skill"] == "Perception"
    assert what_was_tried(decision, "I keep to the shadows and go on.") == {}


def test_asking_the_price_is_free() -> None:
    decision = RollDecisionOutput(
        requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="x"
    )
    for move in (
        'I eye the amulet. "Tell me more about this amulet and its price."',
        '"What are your prices?"',
    ):
        assert _a_customer(decision, move), move
    assert not _a_customer(decision, '"Tell me about this amulet, and give me a better price."')


@pytest.mark.parametrize(
    ("move", "wordless"),
    [
        ('"I trace the faint footprints with my finger, then turn to Odile Crake with a determined look."', True),
        ("I climb onto the table and look around.", True),
        ('"I carefully place the ledger back in its hiding spot, then turn to Calla with a respectful nod."', True),
        ("I turn to Odile and ask for more time.", False),
        ('I lean on the bar. "Let us through," I say.', False),
        ("Persuade the harbormaster", False),
        ('"Let us through, or nobody gets out of here."', False),
        ("I drop a coin on the bar and offer her my arm.", False),
    ],
)  # fmt: skip
def test_nobody_is_won_over_without_a_word(move, wordless) -> None:
    assert _without_a_word(move) is wordless

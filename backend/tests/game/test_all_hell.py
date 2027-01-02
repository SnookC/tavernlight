"""The dead climb out of the ground, and the game suggests asking what wool costs."""

from __future__ import annotations

from dataclasses import replace

import pytest

from dndllm26.game.rules import _only_asks
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.text import leave_to_player, trim_dm_text
from dndllm26.game.types import WorldSnapshot
from dndllm26.game.world import _errands


def test_nobody_asks_for_prices_in_the_middle_of_it() -> None:
    calm = WorldSnapshot(
        "Market Square", "", "Traders call their prices.", (), trade_talk="Trade goods here: wool"
    )
    price = "Ask what is cheap and what is dear today."
    assert price in _errands(calm)
    assert price not in _errands(replace(calm, scene_summary="The market is in chaos, and the dead claw at the stones."))  # fmt: skip


def test_the_buttons_arent_read_out() -> None:
    story = "Throg turns to you. “Stranger, I’ve got a task for you. You in?”"
    told = (
        f"{story}\n\nYou can:\n- Accept Throg’s offer and enter the mine.\n- Decline Throg’s offer and ask around town.\n"
        "- Investigate the mine further on your own."
    )
    assert trim_dm_text(told) == story
    assert trim_dm_text(f"{story}\nYou can now do the following:\n1. Go in.\n2. Go home.") == story
    assert (
        trim_dm_text(
            f"{story}\n\nYou have a few options for how to proceed:\n- Talk to Elenor.\n- Pass by."
        )
        == story
    )
    board = "The board reads:\n- Rat catcher wanted.\n- Lost: one goat."
    assert trim_dm_text(board) == board


def test_a_shake_of_the_head_is_the_players() -> None:
    move = "Look for something you have missed."
    told = (
        "Throg’s eyes narrow as you bend down to peer into the crevice. “What are you looking for now?” he asks. "
        "You shake your head, trying to appear nonchalant, but Throg doesn’t seem convinced. “Let’s focus on finding the part,” he says."
    )
    left = leave_to_player(told, move)
    assert "You shake" not in left
    assert "Throg doesn’t seem convinced." in left


@pytest.mark.parametrize(
    ("move", "free"),
    [
        ("\"I pocket the note and nod to Sergeant Pell, then turn to Pip. 'We have to try, but it won't be easy. This curse is ancient and powerful.'\"", True),
        ('I turn to Pip. "You\'re right. It was a long night."', True),
        ("\"I nod at Eliza, eyes narrowing. 'His satchel was a bit too secure for a regular patron.' \"", True),
        ('"We need to get through," I tell the guard.', False),
        ('I look at him. "We have to see the king."', False),
        ('"It is a fine day to lower that bridge, don\'t you think?"', False),
        ("I ask the guard to step aside.", False),
    ],
)  # fmt: skip
def test_a_remark_needs_no_dice(move, free) -> None:
    asks = RollDecisionOutput(action_summary="", requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="", lore_query="")  # fmt: skip
    assert _only_asks(asks, move) is free


def test_somebody_elses_chest_isnt_a_find() -> None:
    from dndllm26.game.coins import count_coins

    parlor = (
        "“What do you want with Hobb and our family’s business?” Eliza Yarrow asks. A small chest sits nearby, its lid slightly ajar, "
        "revealing a collection of old coins and a garrison badge."
    )
    assert count_coins(["old coins"], parlor, 1, said="Talk to Eliza Yarrow") == ([], "")
    assert count_coins(["old coins"], parlor, 1, said="I take what's in the chest.")[1]
    found = "You find a small chest under the stair, and a heap of old coins in it."
    assert count_coins(["old coins"], found, 1, said="I go down the stair.")[1]
    assert count_coins(
        ["coins"], "Eliza presses a few coins into your hand.", 1, said="Talk to Eliza"
    )[1]


def test_what_will_you_do_goes() -> None:
    from dndllm26.game.text import without_stock_endings

    told = "Sergeant Pell looks over the crowd, and her voice is firm. “Clear the area! We need to secure this spot.” She glances at you, as if sizing up who might help."
    asks = "What will you do? Will you fight the undead, assist Sergeant Dunya in clearing the crowd, or try to hold the crack with a cart?"
    assert without_stock_endings(f"{told}\n\n{asks}").strip() == told
    spoken = f"{told} “Will you help?”"
    assert without_stock_endings(spoken) == spoken


def test_only_the_game_speaks_for_the_game() -> None:
    told = (
        "The dead soldiers pause, their movements slowing.\n\nSystem: you gain Inspiration: Successfully stabilized the earth momentarily.\n\n"
        "Pip whispers, “There’s a strange man who comes around here.”"
    )
    assert trim_dm_text(told) == (
        "The dead soldiers pause, their movements slowing.\n\nPip whispers, “There’s a strange man who comes around here.”"
    )
    assert (
        trim_dm_text("The cart holds. System: You gain 10 gp. Pell nods.")
        == "The cart holds. Pell nods."
    )
    note = "The note: “Beneath the bilge, something waits.”"
    assert trim_dm_text(f"You unfold it. {note}") == f"You unfold it. {note}"


@pytest.mark.parametrize(
    "end",
    [
        "You have to decide what to do next, whether to assist Sergeant Dunya Pell in evacuating the area or search for another way.",
        "However, for now, you must consider other avenues to investigate.",
        "The path you take will determine whether you find safety or face new perils.",
        "The mill's secrets remain locked away, and the weight of your search grows heavier with each fruitless glance around the darkened space.",
        "The old mill’s secrets still linger, but Linus’s words and the coin you gave him might just pave the way for further revelations.",
    ],
)
def test_nor_what_the_choices_are(end) -> None:
    from dndllm26.game.text import without_stock_endings

    told = "The dead soldiers claw at the stones, and one of them has lost its helmet. Pell shouts for a cart, and two boys run off to fetch one."
    assert without_stock_endings(f"{told} {end}") == told


@pytest.mark.parametrize(
    ("move", "free"),
    [
        ("Help Elara.", True),
        ('I lower my bow and nod to Elara, then say, "Five gold pieces seems fair for safe passage."', True),
        ('"Five seems fair, but I only have three," I say.', False),
        ("Help me get past the guard", False),
    ],
)  # fmt: skip
def test_help_and_a_fair_price_are_free(move, free) -> None:
    asks = RollDecisionOutput(action_summary="", requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="", lore_query="")  # fmt: skip
    assert _only_asks(asks, move) is free


def test_the_dead_arrive_even_when_a_scene_looks_elsewhere() -> None:
    from dndllm26.game.overdue import overdue_line

    claws, other = (
        "Dead soldiers continue to claw their way out of the ground.",
        "Hobb groans under his stall.",
    )
    assert "skeleton" in overdue_line("I look at the crack", [claws, other, claws, other, claws])
    assert overdue_line("I look at the crack", [claws, other, claws]) == ""
    assert overdue_line("I look at the crack", [other, claws, claws, claws]) == ""


def test_you_and_goran_ponder_nothing() -> None:
    from dndllm26.game.text import without_stock_endings

    told = "“Thank you,” he whispers. He looks over his shoulder twice before he opens the door. With that, he hurries away, leaving you and Goran to ponder the next steps."
    assert without_stock_endings(told).endswith("With that, he hurries away.")


@pytest.mark.parametrize(
    ("move", "rolls"),
    [
        ("I follow Linus’s lead, but before leaving, I slip a small coin into his hand, a silent promise of gratitude and protection.", False),
        ("I give her some bread.", False),
        ("I slip him a few coins so that he looks away.", True),
    ],
)  # fmt: skip
def test_a_present_is_a_present(move, rolls) -> None:
    from dndllm26.game.rules import what_was_tried

    asks = RollDecisionOutput(action_summary="", requires_roll=True, ability="Charisma", skill="Deception", dc=15, reason="", lore_query="")  # fmt: skip
    assert what_was_tried(asks, move).get("requires_roll", True) is rolls

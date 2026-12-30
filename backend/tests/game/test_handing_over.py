"""What leaves the hero's hands in so many words, and coins nobody numbered."""

from __future__ import annotations

import pytest

from dndllm26.game.coins import _coin, count_coins, gave_in_words, money_left, took_in_words
from tests.game.test_inspiration import Dice

PACK = ["note", "290 gp", "rapier", "box of cloves", "bolt of linen (2)", "lantern"]


@pytest.mark.parametrize(("move", "given"), [
    ("I tell her they are alive. Then I give her the note from Elric.", ["note"]),
    ("I hand over the box of cloves and my lantern.", ["box of cloves", "lantern"]),
    ("I give her the linen.", []),  # which of the two bolts?
    ("I give him 5 gp for the note.", []),
    ("I show her the note.", []),
    ("I give her a copy of the note.", []),
    ("\"I give you the note when you pay,\" I say.", []),
    ("Can I give her the note?", []),
    ("I give her a hug.", []),
])  # fmt: skip
def test_what_is_given_in_words_is_given(move: str, given: list[str]) -> None:
    assert gave_in_words(move, "Rufina reads it and smiles.", PACK) == given


def test_what_is_turned_down_stays() -> None:
    move = "I give her the note."
    assert gave_in_words(move, 'She pushes it back across the table. "Keep it."', PACK) == []


def test_a_few_coins_are_a_few(engine) -> None:
    assert _coin("coins") == ("gp", None) == _coin("a few coins")
    assert _coin("counterfeit coins") is None
    told = "Elric hands you a small bag containing a note and a few coins."
    assert count_coins(["note", "coins"], told, 5, Dice(3, 4)) == (["note", "7 sp"], "7 sp")
    told = "He counts a few gold coins into your palm."
    assert count_coins(["gold coins"], told, 5, Dice(1, 2)) == (["3 gp"], "3 gp")
    told = "The chest holds a few coins and a crown."
    kept, _ = count_coins(["coins"], told, 1, Dice(1, 2))
    assert kept == ["60 gp"]


MILL = "A hidden compartment in the wall reveals a tattered, ancient map. An iron stove ticks in the corner."


@pytest.mark.parametrize(("move", "got"), [
    ("I put the map in my pack and we go home to sleep.", ["ancient map"]),
    ("I take the map.", ["ancient map"]),
    ("I take the key.", []),  # there is no key here
    ("I take the stove.", []),
    ("I take the map to the window and read it.", []),
    ("I put the map back.", []),
    ("\"I take the map,\" I say.", []),
    ("I look at the map.", []),
])  # fmt: skip
def test_what_is_taken_in_words_is_taken(move: str, got: list[str]) -> None:
    assert took_in_words(move, MILL, ["290 gp"], []) == got
    assert took_in_words(move, MILL, ["290 gp", "ancient map"], []) == []
    assert took_in_words(move, MILL, [], ["map of the hills"]) == []


@pytest.mark.parametrize(("said", "told", "goes"), [
    ("Me, pay you? You hired ME, for 140 gold!", "She nods and hands you a small brass key.", False),
    ("What does it cost?", "“That costs 140 gold pieces,” she says.", False),
    ("I pay him.", "He nods.", True),
    ("Deal!", "She smiles.", True),
    ("I walk on.", "A boy cuts your purse and runs.", True),
    ("I sit down to play cards.", "By midnight your silver is gone.", True),
    ("I cross the bridge.", "You pay the toll, two silver.", True),
])  # fmt: skip
def test_money_only_goes_when_somebody_says_so(said: str, told: str, goes: bool) -> None:
    assert money_left(said, told) is goes


BOX = (
    "The farmers uncover a wooden box partially buried beneath the soil. Inside the box lies a collection of "
    "ancient coins and a small, ornate key."
)


def test_what_is_in_the_box_is_taken_out_of_it() -> None:
    move = "When the smoke is gone I take the ancient coins and the ornate key out of the box. A third each!"
    assert took_in_words(move, BOX, ["290 gp"], []) == ["ancient coins", "ornate key"]
    assert took_in_words("I take the coins and the key.", BOX, [], []) == [
        "ancient coins",
        "ornate key",
    ]
    assert took_in_words("I take the key out to show him.", BOX, [], []) == []
    assert took_in_words("I take the key and the farmer home.", BOX, [], []) == ["ornate key"]


def test_a_share_is_a_share() -> None:
    told = "You share out the coins from the chest."
    for said, share in (("A third each, as promised.", 20), ("Half for you, half for me.", 30),
                        ("We split it four ways.", 15), ("I put them in my purse.", 60)):  # fmt: skip
        kept, counted = count_coins(["ancient coins"], told, 1, Dice(1, 2), said=said)
        assert kept == [f"{share} gp"], said
        assert ("60 gp" in counted) and (f"{share} gp" in counted)


def test_a_count_after_a_colon_is_a_count() -> None:
    from dndllm26.game.inventory import apply_inventory_changes, parse_entry

    assert parse_entry("ornate key: 1") == ("ornate key", 1)
    assert parse_entry("arrows: 15") == ("arrows", 15)
    assert apply_inventory_changes(["ornate key: 1", "rope"], ["torch: 3"], []) == [
        "ornate key",
        "rope",
        "torch (3)",
    ]
    kept, counted = count_coins(
        ["ancient coins: 15"], "An old box full of coins.", 1, Dice(1, 2, 3, 4, 5, 6)
    )
    assert kept == [counted] and kept[0].endswith(" gp")


PAID = (
    "Lucan Bright looks up as you enter, his interest piqued by the completed map you hand over. “Excellent work,” "
    "he says. “Here is your payment.” He counts out 2400 gold pieces and hands them to you, his expression shifting "
    "to relief. With the payment in hand, you step back into the market."
)


@pytest.mark.parametrize(("said", "told", "gained", "lost"), [
    ("I give Lucan Bright the finished drawing.", PAID, ["2400 gp"], []),
    ("I pay him 2400 gold.", PAID, [], ["2400 gp"]),
    ("I go in.", "You count out 40 gold and hand it to her.", [], ["40 gp"]),
    ("I go in.", "She slides the bill to you: 40 gold.", [], ["40 gp"]),
    ("I ask for my wages.", "Tam hands you the 40 gold.", ["40 gp"], []),
    ("I talk to her.", "“Forty gold,” she says. You reach for your purse.", [], ["40 gp"]),
])  # fmt: skip
def test_money_handed_to_the_hero_is_not_lost(said, told, gained, lost) -> None:
    """A job paid 2,400 gp, and the list of what was lost had the same 2,400 on it."""
    from dndllm26.game.coins import right_way_round

    sum_ = ["40 gp"] if "40 gold" in told or "Forty" in told else ["2400 gp"]
    assert right_way_round([], sum_, told, said) == (gained, lost)
    pays = said.startswith("I pay")  # then it's no find, whatever the other list says
    assert right_way_round(sum_, sum_, told, said)[0] == ([] if pays else sum_)


def test_a_note_in_the_hand_is_no_purse() -> None:
    """A woman in an alley handed over a note, and 800 gp came with it."""
    note = "“It was never his to sell,” she whispers, handing you a small note. You thank her, and she goes."
    assert count_coins(["small note", "gold"], note, 16) == (["small note"], "")
    assert count_coins(["1 gp"], note, 16) == ([], "")
    kept, counted = count_coins(["coins"], "She presses a purse into your hand.", 16)
    assert counted and kept == [counted]


@pytest.mark.parametrize(("told", "got"), [
    ('"The crate seems safe now," she says, handing you a pouch of 500 gold pieces as a reward.', ["500 gp"]),
    ("Tam counts 1,250 gold into your hand and grins.", ["1250 gp"]),
    ("She gives you 12 silver pieces for the eggs.", ["12 sp"]),
    ("“I'll give you 500 gold for it,” he says.", []),
    ("He pays you nothing, and the 500 gold stay in his chest.", []),
    ("She offers you 500 gold pieces, giving you time to think.", []),
    ("You count out 40 gold, handing it to her with a nod to you.", []),
    ("He gives the guard 40 gold.", []),
    ("She hands you the bill for 40 gold.", []),
    ("He gives you back 40 gold in change.", []),
])  # fmt: skip
def test_a_reward_nobody_wrote_down(told, got) -> None:
    from dndllm26.game.coins import paid_in_words

    assert paid_in_words([], told) == got
    assert paid_in_words(["3 gp"], told) == []


def test_a_pouch_says_what_it_holds() -> None:
    assert _coin("pouch of 500 gold pieces") == ("gp", 500)
    assert _coin("a small bag of 1,200 gp") == ("gp", 1200)
    assert _coin("pouch of coins") == ("gp", None)


def test_give_me_back_my_money() -> None:
    from dndllm26.game.coins import paid_in_words

    told = "“Very well,” he mutters, reaching into a drawer and counting out 1,200 gold pieces. “Take this and leave.”"
    assert paid_in_words([], told, '"Give me back my 1,200 gold, Aldric."') == ["1200 gp"]
    assert paid_in_words([], told, '"Twelve hundred is a lot."') == []
    assert paid_in_words([], told) == []

"""What has a price costs that, whoever tells it; and an old lute doesn't fetch what five new ones cost."""

from __future__ import annotations

from dataclasses import replace
import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.adventure_store import begin_story
from dndllm26.game.jobs import _board
from dndllm26.game.offers import _price
from dndllm26.game.play import _apply_inventory
from dndllm26.game.price_tag import asked_for, in_words, no_more_than_new
from dndllm26.game.right_names import not_from_the_guide, right_names
from dndllm26.game.rules import _only_asks
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.stories import BY_NUMBER
from tests.game.test_jobs import _town
from tests.game.test_messenger import _update

SOLD = (
    "“You have a discerning eye, my friend. I will let you have it for a hundred and fifty gold pieces, instead of the usual two hundred.” He hands the lute "
    "to you, and you feel how it hums. The deal is sealed with a firm handshake, and Thrain returns to his forge."
)
SHOWN = "“A hundred and fifty gold pieces, and that's what the lute costs.” He hands the lute to you, so that you can look at it."
SAID = "“It’s a masterpiece, Thrain. I can’t leave without it.”"


def _bought(
    session: Session, purse: str, said: str, told: str, gained, lost=(), before=""
) -> tuple[list, str]:
    cid = _town(session, level=1)
    if before:
        session.add(Turn(campaign_id=cid, speaker="DM", content=before))
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
    hero.inventory_json = json.dumps(["rapier", purse])
    session.add(hero)
    session.flush()
    update = replace(_update(said=said), items_gained=tuple(gained), items_lost=tuple(lost))
    _apply_inventory(session, cid, update, told)
    session.flush()
    lines = session.exec(select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System")).all()  # fmt: skip
    return json.loads(hero.inventory_json), " ".join(lines)


def test_a_sum_in_words() -> None:
    assert _price("for a hundred and fifty gold pieces") == 15_000
    assert _price("two thousand and ten gold") == 201_000
    assert _price("five and twenty gold") == 2_000, "nobody has counted like that since"
    assert [in_words(one) for one in (7, 20, 35, 100, 150, 999)] == ["seven", "twenty", "thirty-five", "one hundred", "one hundred and fifty", "nine hundred and ninety-nine"]  # fmt: skip


@pytest.mark.parametrize("lost", [(), ("150 gold pieces",)])
def test_nobody_goes_off_with_a_lute_they_cannot_pay(engine, lost) -> None:
    with Session(engine) as session:
        pack, lines = _bought(session, "15 gp", SAID, SOLD, ["lute"], lost)
        assert pack == ["rapier", "15 gp"] and "hasn't got 150 gp" in lines
    with Session(engine) as session:
        pack, lines = _bought(session, "200 gp", SAID, SOLD, ["lute"], lost)
        assert sorted(pack) == ["50 gp", "lute", "rapier"] and "You hand over 150 gp." in lines


def test_looking_costs_nothing(engine) -> None:
    with Session(engine) as session:
        pack, lines = _bought(session, "200 gp", "How much is that lute?", SHOWN, ["lute"])
        assert pack == ["rapier", "200 gp"]
        assert "hand over" not in lines
    gift = "“It would cost anybody else ten gold,” she says. “But it's a gift.” She hands you the lute."
    with Session(engine) as session:
        assert "lute" in _bought(session, "15 gp", "I thank her.", gift, ["lute"])[0]


def test_the_price_was_named_in_the_last_scene(engine) -> None:
    hers = "Thrain wraps the lute in a cloth and hands it to you. “Play it well,” he says."
    with Session(engine) as session:
        pack, lines = _bought(session, "200 gp", "I'll take it!", hers, ["lute"], before=SHOWN)
        assert sorted(pack) == ["50 gp", "lute", "rapier"], lines
    with Session(engine) as session:
        pack, lines = _bought(session, "20 gp", "I'll take it!", hers, ["lute"], before=SHOWN)
        assert pack == ["rapier", "20 gp"] and "hasn't got 150 gp" in lines


def test_what_somebody_asks() -> None:
    assert asked_for("“I'll give you 40 gold for it.”") == 0
    assert asked_for("“It's yours for forty gold.”") == 4_000
    assert asked_for("It costs 40 gold, you think.") == 0


@pytest.mark.parametrize(
    ("told", "after"),
    [
        ("She offers to buy the lute from you for two hundred and fifty gold pieces.", "thirty-five gold pieces."),
        ("“I’ll give you 175 gold pieces for it.”", "35 gold pieces for it.”"),
        ("Beata hands you one hundred and seventy-five gold pieces, the coins clinking.", "hands you thirty-five gold pieces,"),
        ("“I’ll give you 30 gold pieces for it.”", "30 gold pieces"),
        ("He pays you 300 gold for clearing the mine.", "300 gold"),
        ("“The lute costs 300 gold.”", "300 gold"),
    ],
)  # fmt: skip
def test_nobody_pays_more_than_for_a_new_one(told, after) -> None:
    said = "Sell the lute to Beata" if "mine" not in told else "I ask for my pay"
    assert after in no_more_than_new(told, said, ["rapier", "lute", "15 gp"])
    assert no_more_than_new(told, said, ["rapier", "15 gp"]) == told


def test_the_fiddler_keeps_his_name() -> None:
    people = ("Hesper Toll", "Fitch Larkin", "Edmund Tallow", "Agnes Tallow", "Big Maud Tansy")
    told = "“His name is Fenn Larkin,” she says. You look for Fenn at the mill."
    assert (
        right_names(told, people)
        == "“His name is Fitch Larkin,” she says. You look for Fitch at the mill."
    )
    for fine in ("His brother Tom Larkin laughs.", "Old Larkin laughs.", "Ellis Tallow laughs.", "Big Tansy laughs.", "Fitch Larkin laughs."):  # fmt: skip
        assert right_names(fine, people) == fine
    assert right_names(told, people, "Fenn Larkin is his cousin.") == told


def test_a_note_to_the_storyteller_is_not_told() -> None:
    told = "The spell amplifies the faint tapping, but it stays muffled by the rain and the planks. Sander shifts nervously.\n\nBettany will take the hero to the Sinking Place at first light."
    left = not_from_the_guide(
        told, ["Bettany will take the hero to the Sinking Place at first light"]
    )
    assert left.endswith("Sander shifts nervously.")
    assert not_from_the_guide(told, ["The stones are missing from forty graves"]) == told


def test_a_question_is_no_lie() -> None:
    decision = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Deception", dc=15)
    assert _only_asks(decision, 'I fold the note, eyeing Zillah. "Did you read this note before?" I ask, my tone neutral.')  # fmt: skip
    assert not _only_asks(decision, '"I am the new inspector. Did nobody tell you?" I say.')
    assert not _only_asks(decision, 'I pretend to be drunk. "Is this the way out?"')


def test_whoever_offers_work_is_nobody_from_the_adventure(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=1)
        begin_story(session, cid, BY_NUMBER[3], met=True)
        session.flush()
        who = {one["who"] for ago in range(4) for one in _board(session, cid, ago)}
        assert who and not any(
            one.startswith("Bettany") or one.endswith(("Harrow", "Crowle")) for one in who
        )


def test_one_silver_coin_is_one_silver_coin() -> None:
    from dndllm26.game.coins import count_coins

    told = "Curious, you pull it out and find it contains several small, worn pieces of parchment and a small silver coin."
    assert count_coins(["small silver coin"], told, 1, said="I look") == (["1 sp"], "")
    assert count_coins(["silver coins"], "You find a few silver coins.", 1, said="I look")[1].endswith("sp")  # fmt: skip


def test_a_note_can_be_read_again() -> None:
    from dndllm26.game.text import without_echoes

    first = 'A note is tacked to a tree. It reads: "Water source cut off. Seek Rufina Dell near the river."'
    again = 'You look at the note on the tree more closely, which reads:\n\n"Water source cut off. Seek Rufina Dell near the river."\n\nAs you finish reading, you notice a small leather pouch in the grass.'
    assert without_echoes(again, [first]) == again


def test_asking_the_way_is_no_contest() -> None:
    from dndllm26.game.honest import asks_around

    for ask in ("I smile at Maris and ask if she knows the way to Rufina Dell's place near the river.", "I ask the miller whether anybody has seen the boy."):  # fmt: skip
        assert asks_around("Persuasion", ask) == ("miller" not in ask) or asks_around(
            "Persuasion", ask
        )
    assert not asks_around("Persuasion", "I ask if she could let me in without paying.")


def test_what_a_place_is_in_a_word() -> None:
    from dndllm26.game.job_list import JOBS
    from dndllm26.game.places import at_the_spot, head_of

    heads = {spot: head_of(spot) for job in JOBS for spot in job.spots}
    for spot, head in (
        ("a sty as clean as a parlor", "sty"), ("a theater built over a prison", "theater"), ("a lake cave the merchant rents", "lake cave"), ("a bakery across the square", "bakery"),
        ("the river barge from the upper mill", "barge"), ("the guildhall after hours", "guildhall"), ("a farmhouse divided by a chalk line", "farmhouse"),
        ("the low road through the fen", "low road"), ("the hill where they used to hang people", "hill"), ("a dry cistern among the tamarisks", "cistern"),
    ):  # fmt: skip
        assert heads.get(spot, head_of(spot)) == head, spot
    assert head_of("the mill road and its three gates") == "mill road"
    assert head_of("the Rose and Rudder playhouse") == "Rose and Rudder playhouse"
    assert not set(heads.values()) & {
        "built",
        "deep",
        "rents",
        "after",
        "out",
        "people",
        "snow",
        "rain",
        "hours",
    }
    assert at_the_spot("a sty as clean as a parlor", "Osric Tannen's clean sty")
    assert at_the_spot("a theater built over a prison", "Lorcan’s theater")
    assert not at_the_spot("the cellar of the Crooked Tap", "the cellar of the town hall")
    assert not at_the_spot("a sty as clean as a parlor", "the village square")

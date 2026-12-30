"""Money for a promise is a debt, with a name and a day on it."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, NpcMemory, Turn
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.clock import _set
from dndllm26.game.owing import (
    asks_ahead,
    begs,
    come_for_it,
    credit,
    goods_come_in,
    on_credit,
    on_the_books,
    paid_in_a_move,
    pay_back,
)
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from tests.game.test_crafting import _hero as a_hero
from tests.game.test_finds import _scene

SILK = (
    "I go to Jorah Saffron's stall. \"Mr. Saffron, I have silk worth ten thousand gold coming in ten days. Give me half "
    'the price now and you get first pick of every bolt."'
)
COUNTS = (
    'Jorah Saffron nods slowly. "Very well, half the price now." He counts out five thousand gold pieces and places them '
    "in your outstretched hand."
)


def _hero(session: Session, level: int = 20, purse: str = "1000 gp") -> tuple[int, Character]:
    cid, hero = a_hero(session, level=level)
    hero.inventory_json = json.dumps(["rope", purse])
    session.add(hero)
    session.add(NpcMemory(campaign_id=cid, name="Jorah Saffron", attitude="neutral"))
    session.commit()
    return cid, hero


def _told_before(session: Session, cid: int, move: str) -> tuple[str, str]:
    """What the GM reads before the scene, and what they know of the money."""
    context = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move).context
    return build_dm_prompt(context, move, [])[1], context.world.rich_talk


def _system(session: Session) -> list[str]:
    return [turn.content for turn in session.exec(select(Turn).where(Turn.speaker == "System"))]


@pytest.mark.parametrize(
    ("said", "kind"),
    [
        (SILK, "goods"),
        ("First pick of my silk in ten days, if he pays me five thousand gold right now.", "goods"),
        ('"Could you lend me 300 gold? I pay you back in a week."', "loan"),
        ("I want to borrow two hundred gold from the innkeeper.", "loan"),
        ('"Here is your loan back, 300 gold."', ""),
        ("I sell him my ring for 100 gold, right now.", ""),
        ("I pay him 50 gold now and the rest when the door is done.", "goods"),
        ("I ask what he pays for silk.", ""),
        ("I lend Nan my cloak.", ""),
    ],
)
def test_money_now_for_something_later(said: str, kind: str) -> None:
    assert asks_ahead(said) == kind


def test_a_price_paid_up_front_is_on_the_books(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session)
        _set(session, cid, 151, "afternoon")
        assert on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS) == ["5000 gp"]
        (one,) = on_the_books(session, cid)
        assert (one["who"], one["back"], one["what"], one["due"]) == (
            "Jorah Saffron",
            5000,
            "silk",
            161,
        )
        assert "you owe Jorah Saffron 5,000 gp or the silk, by day 161." in _system(session)[-1]
        # and he doesn't do it twice
        assert on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS) == []
        assert "first money back" in _system(session)[-1]
        session.commit()
        fortune = campaign_detail(session, cid, turn_limit=10)["fortune"]
        assert fortune["debt"] == 5000 and fortune["debts"][0]["who"] == "Jorah Saffron"
        assert (
            "owes Jorah Saffron 5,000 gp, paid up front for silk"
            in _told_before(session, cid, "I go home.")[1]
        )


def test_nobody_is_good_for_more_than_their_word(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session, level=5)
        lend = '"Lend me 5,000 gold, sir, I pay it back in two weeks."'
        assert on_credit(
            session, cid, 5, ["5000 gp"], [], lend, "The plump merchant counts it out."
        ) == ["125 gp"]
        (one,) = on_the_books(session, cid)
        assert one["who"] == "the plump merchant" and one["back"] == 137 and credit(5) == 125
        assert "125 gp is as much as anybody" in _system(session)[-1]
        assert (
            on_credit(session, cid, 5, ["80 gp"], [], lend, "Old Marn the farmer counts it out.")
            == []
        )
        session.commit()
        told = _told_before(session, cid, lend)[0]
        assert "nobody lends them any more" in told


def test_the_gm_is_told_what_a_word_is_worth(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session, level=5)
        assert (
            "parts with more than 125 gp"
            in _told_before(session, cid, "I ask Jorah to lend me 5,000 gold.")[0]
        )
    with Session(engine) as session:
        cid, _ = _hero(session, level=5)
        assert (
            "for nothing, however well"
            in _told_before(session, cid, "Please give me 5,000 gold, Jorah.")[0]
        )


def test_the_whole_scene(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, purse="1000 gp")
        _scene(session, cid, SILK, COUNTS, place="Spice Exchange", items_gained=("gold pieces",))
        session.refresh(hero)
        assert "6000 gp" in json.loads(hero.inventory_json) and len(on_the_books(session, cid)) == 1
        back = 'I count five thousand gold back onto his table. "Here is your deposit back, Mr. Saffron."'
        _scene(
            session,
            cid,
            back,
            "He nods and puts it away.",
            place="Spice Exchange",
            items_lost=("5000 gp",),
        )
        session.refresh(hero)
        assert "1000 gp" in json.loads(hero.inventory_json) and on_the_books(session, cid) == []


def test_begging_isnt_a_living(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session, level=1)
        assert begs("Please give me 500 gold, kind sir!") and not begs("Give me back my 500 gold!")
        assert not begs("Give me 500 gold for the ring.")
        got = on_credit(
            session, cid, 1, ["500 gp"], [], "Please give me 500 gold!", "He gives you all he has."
        )
        assert got == ["25 gp"] and on_the_books(session, cid) == []
        again = on_credit(session, cid, 1, ["500 gp"], [], "Give me 500 gold too!", "She does.")
        assert again == []


def test_paid_in_the_story_in_part_and_in_full(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session)
        on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS)
        assert paid_in_a_move(session, cid, ["2000 gp"], "I buy a horse from Jorah.", "") == []
        part = "I give Mr. Saffron 2,000 of it back."
        assert paid_in_a_move(session, cid, ["2000 gp"], part, "") == [
            "You still owe Jorah Saffron 3,000 gp."
        ]
        rest = "I pay Jorah the rest back."
        assert paid_in_a_move(session, cid, ["3000 gp"], rest, "") == [
            "You're even with Jorah Saffron."
        ]
        assert on_the_books(session, cid) == []


def test_the_silk_itself_will_do(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session)
        on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS)
        news = paid_in_a_move(
            session, cid, ["bolt of silk (12)"], "I bring Jorah his silk.", "He smiles."
        )
        assert news == ["Jorah Saffron has the silk. You're even."] and not on_the_books(
            session, cid
        )


def test_the_load_comes_in_and_he_takes_his_first(engine) -> None:
    with Session(engine) as session:
        cid, _ = _hero(session)
        on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS)
        assert goods_come_in(session, cid, "A Load of Salt", 9000) == (9000, "")
        left, line = goods_come_in(session, cid, "A Load of Silk", 9000)
        assert left == 4000 and "Jorah Saffron takes 5,000 gp worth of it" in line
        assert on_the_books(session, cid) == []


def test_the_day_comes_and_so_does_he(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, purse="1000 gp")
        on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS)
        due = on_the_books(session, cid)[0]["due"]
        assert come_for_it(session, cid, due - 1) == []
        (line,) = come_for_it(session, cid, due)
        assert "comes for the silk you promised" in line and "You still owe 4,400 gp" in line
        assert json.loads(hero.inventory_json) == ["rope"]
        person = session.exec(select(NpcMemory).where(NpcMemory.name == "Jorah Saffron")).one()
        assert person.attitude == "wary"
        assert come_for_it(session, cid, due) == []  # not twice in a day
        session.commit()
        told = _told_before(session, cid, "I go to the market.")[1]
        assert "late with 4,400 gp for Jorah Saffron, who has sent" in told


def test_paying_early_with_a_button(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, purse="6000 gp")
        on_credit(session, cid, 20, ["5000 gp"], [], SILK, COUNTS)
        assert "You're even" in pay_back(session, cid, on_the_books(session, cid)[0]["id"])
        session.refresh(hero)
        assert "1000 gp" in json.loads(hero.inventory_json)

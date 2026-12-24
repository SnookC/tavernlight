"""Offers on the table: a price named in the story is kept, taken exactly, and argued over once."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, Turn
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.offers import accept, ask_for_more, find_offers, offers_view
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.types import WorldUpdate
from tests.game.test_first_evening import OFFER
from tests.game.test_gm_quests import _ready
from tests.game.test_inspiration import Dice

PACK = ["rare wolfsbane and mistletoe", "vial of antitoxin", "arrows (20)", "5 gp"]


def _scene(session: Session, cid: int, key: str, action: str, told: str, **changes):
    move = prepare_action(session, campaign_id=cid, idempotency_key=f"offer-{key}", action=action,
                          prompt_history_limit=10, stale_seconds=900)  # fmt: skip
    update = WorldUpdate(
        location=changes.pop("location", "Elara's Apothecary"), objective="", summary="",
        choices=("Go on.",), npcs=("Elara, an apothecary",), said=action, **changes,
    )  # fmt: skip
    persist_narrative(session, request_id=move.request_id, dm_text=told, world_update=update)
    session.commit()
    return move


def _at_elaras(session: Session) -> tuple[int, Character]:
    cid = _ready(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps(PACK)
    session.add(hero)
    session.commit()
    _scene(session, cid, "first", "I want to sell my herbs and the antitoxin.", OFFER)
    session.refresh(hero)
    return cid, hero


def test_prices_are_tied_to_the_goods_they_are_for() -> None:
    found = find_offers(OFFER, "I show my wolfsbane. I also have antitoxin.", PACK, 1)
    assert [(one["item"], one["price"]) for one in found] == [
        ("rare wolfsbane and mistletoe", 1500),
        ("vial of antitoxin", 4000),
    ]
    lot = '"I’ll give you thirty gold for the lot," he says.'
    one = find_offers(lot, "I want to sell the wolfsbane and the antitoxin", PACK, 1)
    assert one[0]["price"] == 3000 and len(one[0]["goods"]) == 2
    each = '"I can pay 2 copper for the arrows, each."'
    assert find_offers(each, "", PACK, 1)[0]["price"] == 40


@pytest.mark.parametrize(
    "told",
    [
        '"I’ll pay you 5 gold pieces for a day’s watch," he says.',  # wages
        '"The sword costs 15 gold," she says.',
        '"I’ll give you 5000 gold for the vial of antitoxin!"',  # no such buyer at level 1
        "Elara looks at the vial of antitoxin and shrugs.",
    ],
)
def test_wages_prices_and_fortunes_are_no_offers(told) -> None:
    assert find_offers(told, "What do you pay me?", PACK, 1) == []


def test_an_offer_waits_and_the_button_takes_it_exactly(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        shown = campaign_detail(session, cid, turn_limit=10)["offers"]
        assert [(one["who"], one["price"]) for one in shown] == [
            ("Elara", "15 gp"),
            ("Elara", "40 gp"),
        ]
        line = accept(session, cid, "vial of antitoxin")
        assert "sells vial of antitoxin to Elara for 40 gp" in line
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == [
            "rare wolfsbane and mistletoe", "arrows (20)", "45 gp"]  # fmt: skip
        with pytest.raises(NotFoundError):
            accept(session, cid, "vial of antitoxin")
        # The next scene tells of the forty gold again, and it isn't paid twice.
        _scene(session, cid, "next", "I thank her.", "She counts 40 gold into your palm.",
               items_gained=("40 gp",), items_lost=("vial of antitoxin",))  # fmt: skip
        session.refresh(hero)
        assert "45 gp" in json.loads(hero.inventory_json)


def test_saying_deal_takes_what_is_on_the_table(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        deal = "Deal! I give Elara the herbs and the vial and she gives me the gold."
        move = _scene(session, cid, "deal", deal, "Elara nods and counts out the coins.",
                      items_gained=("gold coins",))  # fmt: skip
        assert len(move.context.world.just_sold) == 2
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["arrows (20)", "60 gp"]
        assert offers_view(session, cid) == []
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert not any("You count the coins" in note for note in notes)


@pytest.mark.parametrize(
    "words", ["No deal, I want more.", "Would you take it for 60?", "I don't sell it for that."]
)
def test_other_words_leave_the_offer_standing(engine, words) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        _scene(session, cid, "talk", words, "Elara shrugs.")
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == PACK
        assert len(offers_view(session, cid)) == 2


def test_asking_for_more_is_one_check(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        assert "goes up to 48 gp" in ask_for_more(session, cid, "vial of antitoxin", Dice(20))
        assert "won't go over 15 gp" in ask_for_more(
            session, cid, "rare wolfsbane and mistletoe", Dice(1))  # fmt: skip
        with pytest.raises(ConflictError):
            ask_for_more(session, cid, "vial of antitoxin", Dice(20))
        assert offers_view(session, cid)[1]["price"] == "48 gp"


def test_offers_stay_behind_when_the_hero_goes(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        _scene(session, cid, "away", "I walk to the harbor.", "Gulls cry.", location="Harbor")
        assert offers_view(session, cid) == []
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        for number in range(4):
            _scene(session, cid, f"wait{number}", "I look at the shelves.", "Jars and bottles.")
        assert offers_view(session, cid) == []


def test_the_routes_take_and_argue() -> None:
    from dndllm26.api.routes.campaigns import router

    paths = {route.path for route in router.routes}
    assert any(path.endswith("/offers/accept") for path in paths)
    assert any(path.endswith("/offers/haggle") for path in paths)

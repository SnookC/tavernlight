"""A temple casts for coin, at the 2024 prices."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, WorldState
from dndllm26.game.hired_spells import HIRED, hire, hire_in_words, hired_named
from dndllm26.game.market import buy, market_view, purse_copper
from tests.game.test_fortunes import _rich
from tests.game.test_inspiration import Dice


def _hurt(
    session: Session, purse: str = "30000 gp", place: str = "Grand Market"
) -> tuple[int, Character]:
    cid, hero = _rich(session, purse, level=9)
    hero.max_hp, hero.current_hp = 60, 20
    hero.conditions_json = json.dumps(["poisoned"])
    world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    world.current_location = place
    session.add_all([hero, world])
    session.commit()
    return cid, hero


def test_the_price_list_is_the_book_s() -> None:
    from dndllm26.game.story_spells import EVERY_SPELL

    by_level = {1: 50, 2: 200, 3: 300, 4: 2000, 5: 2000, 6: 20000}
    extra = {"greater_restoration": 100, "heroes_feast": 1000}
    for one in HIRED:
        spell = EVERY_SPELL[one.key]
        assert (one.name, one.price) == (spell.name, by_level[spell.level] + extra.get(one.key, 0))


def test_a_priest_ends_the_poison_and_closes_the_wound(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hurt(session)
        line = hire(session, cid, hero.id, hired_named("Lesser Restoration"))
        assert "pays 200 gp" in line and "no longer poisoned" in line
        assert json.loads(hero.conditions_json) == [] and purse_copper(hero) == 29_800_00
        assert "gets back 13 HP" in hire(
            session, cid, hero.id, hired_named("cure wounds"), dice=Dice(4, 5)
        )
        assert hero.current_hp == 33
        with pytest.raises(ConflictError, match="nothing Lesser Restoration would end"):
            hire(session, cid, hero.id, hired_named("Lesser Restoration"))
        assert purse_copper(hero) == 29_750_00  # and nothing is paid for that
        hire(session, cid, hero.id, hired_named("Aid"))
        with pytest.raises(ConflictError, match="already"):
            hire(session, cid, hero.id, hired_named("Heroes' Feast"))
        assert hero.max_hp == 65


def test_the_market_has_a_shelf_for_it(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hurt(session)
        view = market_view(session, cid)
        shelf = [one for one in view["stock"] if one["shelf"] == "Spells cast for you"]
        assert [one["item"] for one in shelf] == [one.name for one in HIRED]
        assert "blindness" in view["notes"]["Lesser Restoration"]
        assert "no longer poisoned" in buy(session, cid, hero.id, "Lesser Restoration")
        with pytest.raises(ConflictError, match="can't afford"):
            hero.inventory_json = json.dumps(["10 gp"])
            session.add(hero)
            session.commit()
            buy(session, cid, hero.id, "Cure Wounds")


@pytest.mark.parametrize(("move", "place", "paid"), [
    ("I pay the priest to cure the poison.", "Grand Market", 200),
    ("I go to the temple and buy a Greater Restoration for 2,100 gold.", "Grand Market", 0),  # nothing it would end
    ("I give the healer 200 gold and she casts Lesser Restoration on me.", "Grand Market", 200),
    ("I give the priest 5 gold for the poor and ask for a blessing.", "Grand Market", 0),
    ("I offer the priest 20 gold to cure me.", "Grand Market", 0),
    ("What does the priest want for curing poison?", "Grand Market", 0),
    ("I cast Cure Wounds, and pay the priest later.", "Grand Market", 0),
    ("I pay the priest to cure the poison.", "The Black Forest", 0),
])  # fmt: skip
def test_in_words(engine, move: str, place: str, paid: int) -> None:
    with Session(engine) as session:
        cid, hero = _hurt(session, place=place)
        told = hire_in_words(session, cid, move)
        assert purse_copper(hero) == (30_000 - paid) * 100, told
        assert bool(told) is bool(paid)

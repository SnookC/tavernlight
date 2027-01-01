"""Holding a land: the chair, the weeks, whoever's in the hall, what's built, and what it makes of its holder."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Encounter, Turn
from dndllm26.game import combat, fortunes
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set
from dndllm26.game.journeys.travel import _purse
from dndllm26.game.realm import rule
from dndllm26.game.realm.lands import LAND, LANDS, RANKS, WORK, WORKS
from dndllm26.game.realm.petitions import PETITION, PETITIONS
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.stories.shape import LADDERS
from tests.game.party import protagonist
from tests.game.test_journeys import out as on_the_road


class Dice:
    def __init__(self, twenty: int = 20) -> None:
        self.twenty = twenty

    def randint(self, low: int, high: int) -> int:
        return self.twenty if high == 20 else (low + high) // 2


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])


def chair(session: Session, key: str = "nettlemarch", *, card: str = "", **changes) -> int:
    cid = on_the_road(session, "", level=6)
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(["longsword", "100000 gp"])
    session.add(hero)
    session.commit()
    rule.take(session, cid, key)
    if card or changes:
        state = rule.read(session, cid) | changes
        if card:
            state["card"] = {"key": card, "came": 1}
        rule._put(session, cid, state)
        session.commit()
    return cid


def test_everything_written_is_whole() -> None:
    assert len(PETITION) == len(PETITIONS) == 45 and len(WORK) == len(WORKS) == 15
    for one in PETITIONS:
        assert len(one.ways) == 3, one.key
        assert one.season in {"", *rule.SEASONS} and one.low in {"", *rule.METERS}, one.key
        assert not one.work or one.work in WORK, one.key
        for way in one.ways:
            assert way.good.said and bool(way.skill) == bool(way.bad), (one.key, way.label)
            assert not way.skill or way.skill in SKILL_ABILITIES, way.skill
            for so in filter(None, (way.good, way.bad)):
                assert not so.fight or so.fight in LADDERS, one.key
                assert not so.then or PETITION[so.then].only_then, one.key
                numbers = (so.love, so.order, so.grain, so.gold, so.folk)
                assert any(numbers) or so.gift or so.fight, (one.key, way.label)
    for land in LANDS:
        assert all(0 < one.x < 100 and 0 < one.y < 64 for one in land.villages)
    assert [one.folk for one in RANKS] == sorted(one.folk for one in RANKS)


def test_the_chair_is_given_or_bought(session) -> None:
    cid = on_the_road(session, "", level=4)
    assert rule.view(session, cid) is None
    with pytest.raises(ConflictError, match="level 5"):
        rule.take(session, cid, "nettlemarch")
    hero = protagonist(session, cid)
    hero.level = 5
    session.add(hero)
    session.commit()
    offers = rule.view(session, cid)["offers"]
    assert [one["price"] for one in offers] == [0, 6000, 60000]
    with pytest.raises(ConflictError, match="hasn't got it"):
        rule.take(session, cid, "harrow")
    before = _purse(hero)
    said = rule.take(session, cid, "nettlemarch", "she")
    assert "three villages" in said and "Reeve" in said and _purse(hero) == before
    card = rule.view(session, cid)["land"]
    assert card["card"]["ways"] and card["season"] == "spring"
    with pytest.raises(ConflictError, match="One land at a time"):
        rule.take(session, cid, "harrow")


def test_whoever_owns_the_valley_has_the_vale_already(session, monkeypatch) -> None:
    cid = on_the_road(session, "", level=6)
    monkeypatch.setattr(rule, "_has_the_valley", lambda *_: True)
    assert (
        next(one for one in rule.view(session, cid)["offers"] if one["key"] == "roe")["price"] == 0
    )


def test_a_week_is_a_week(session) -> None:
    cid = chair(session, love=6.0, grain=6.0, order=5.0, tax="heavy", card="")
    state = rule.read(session, cid)
    state["card"] = None
    rule._put(session, cid, state)
    news = rule.weeks_pass(session, cid, 1, 8)
    after = rule.read(session, cid)
    assert after["gold"] == 63, "42 gp a week in fair taxes, and half as much again"
    assert after["grain"] == 5.85 and after["love"] == 5.65 and after["order"] == 4.88
    assert after["folk"] == 426
    assert after["card"] and news and "for a word with you" in news[0]
    assert rule.weeks_pass(session, cid, 8, 9) == []


def test_weeks_go_by_with_the_clock(session) -> None:
    cid = chair(session)
    _set(session, cid, 30, "morning")
    after = rule.read(session, cid)
    assert after["gold"] > 0
    told = [one.content for one in session.exec(select(Turn).where(Turn.campaign_id == cid)).all()]
    assert any("has gone home, and talks about it" in one for one in told)


def test_harvest_and_granary(session) -> None:
    for works, grain in (([], 5.9), (["mill", "orchard"], 6.6)):
        cid = chair(session, grain=5.0, works=works, card="pig")
        state = rule.read(session, cid)
        rule._a_week_goes_by(session, cid, state, 7 * 27, [])
        assert rule.season_of(7 * 27) == "autumn"
        assert state["grain"] == pytest.approx(grain)


def test_an_answer_and_what_comes_of_it(session) -> None:
    cid = chair(session, card="pig", love=4.0)
    said = rule.answer(session, cid, 0, Dice(20))
    assert "Animal Handling" in said and "Wat" in said and "love +1" in said
    state = rule.read(session, cid)
    assert state["love"] == 5 and state["card"] is None and state["heard"] == 1
    with pytest.raises(ConflictError, match="Nobody's waiting"):
        rule.answer(session, cid, 0)


def test_a_bad_roll_is_told_otherwise(session) -> None:
    cid = chair(session, card="heir", order=6.0)
    assert "there's talk" in rule.answer(session, cid, 0, Dice(1))
    state = rule.read(session, cid)
    assert state["later"][0][0] == "heir_again"
    state["later"][0][1] = 7
    state["card"] = None
    rule._put(session, cid, state)
    rule.weeks_pass(session, cid, 1, 7)
    assert rule.read(session, cid)["card"]["key"] == "heir_again"


def test_what_costs_money_needs_it(session) -> None:
    cid = chair(session, card="wedding", gold=10)
    assert rule.view(session, cid)["land"]["card"]["ways"][0]["can"] is False
    with pytest.raises(ConflictError, match="coffers"):
        rule.answer(session, cid, 0, Dice())
    rule.move_gold(session, cid, -1000)
    assert rule.read(session, cid)["gold"] == 1010
    rule.answer(session, cid, 0, Dice())
    rule.move_gold(session, cid, 900)
    assert rule.read(session, cid)["gold"] == 1010 - 42 - 900


def test_it_comes_to_blows(session) -> None:
    cid = chair(session, card="ford", order=3.0, love=3.0)
    rule.answer(session, cid, 0)
    state = rule.latest(session, cid, rule.STATE)
    fight = session.get(Encounter, state["fight"]["id"])
    assert fight is not None and fight.status == "active"
    assert rule.view(session, cid)["land"]["fight"]
    for status, order, love in (("fled", 1, 2), ("victory", 6, 4)):
        fight.status = status
        session.add(fight)
        session.commit()
        now = rule.read(session, cid)
        assert (now["order"], now["love"], now["card"]) == (order, love, None)


def test_a_crisis_comes_first(session) -> None:
    cid = chair(session, card="pig", love=0.5)
    news = rule.weeks_pass(session, cid, 1, 7)
    assert rule.read(session, cid)["card"]["key"] == "pitchforks" and "Pitchforks" in news[-1]
    rule.weeks_pass(session, cid, 7, 70)
    assert rule.read(session, cid)["card"]["key"] == "pitchforks", "they don't go home"


def test_building(session) -> None:
    cid = chair(session, gold=5000, card="pig")
    said = rule.build(session, cid, "watchtower")
    assert "250 gp" in said and "two weeks" in said
    with pytest.raises(ConflictError, match="one ladder"):
        rule.build(session, cid, "mill")
    news = rule.weeks_pass(session, cid, 1, 14)
    assert any("a watchtower stands" in one for one in news)
    state = rule.read(session, cid)
    assert state["works"] == ["watchtower"] and state["building"] is None
    with pytest.raises(ConflictError, match="There is one"):
        rule.build(session, cid, "watchtower")
    with pytest.raises(ValidationError):
        rule.build(session, cid, "pyramid")


def test_a_baroness(session) -> None:
    cid = chair(session, folk=900, works=["mill", "well", "road"], style="she", card="pig")
    news = rule.weeks_pass(session, cid, 1, 7)
    assert any("is Baroness from today" in one for one in news)
    assert "Baroness" in rule.line_for(session, cid)
    assert rule.ruled(session, cid)["rank"] == 1


def test_names_and_taxes(session) -> None:
    cid = chair(session)
    assert (
        rule.go(session, cid, "name", what="  Cora's   Folly ")["note"]
        == "Reeve of Cora's Folly, then."
    )
    rule.go(session, cid, "style", what="she")
    assert rule.read(session, cid)["name"] == "Cora's Folly"
    rule.go(session, cid, "tax", what="light")
    assert rule.view(session, cid)["land"]["tax"] == "light"
    assert "Cora's Folly" in build_campaign_context(session, cid, turn_limit=4).world.realm


def test_it_counts_among_the_riches_and_can_be_given_back(session) -> None:
    cid = chair(session, "harrow", gold=500)
    with_it = fortunes.fortune(session, cid)
    assert rule.worth(session, cid) == LAND["harrow"].price + 500
    assert "on the pile" in rule.give_back(session, cid)
    assert fortunes.fortune(session, cid) == with_it - 6500
    assert rule.view(session, cid)["offers"]

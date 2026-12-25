"""Downtime: days spent in a safe place working, brewing, carousing, researching or recovering."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.clock import current_time
from dndllm26.game.downtime import long_move, spend_downtime
from tests.game.test_gm_quests import _ready


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


def _in(session: Session, cid: int, place: str = "The Stonehill Inn") -> Character:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.inventory_json = json.dumps(["100 gp"])
    session.add(hero)
    session.commit()
    return hero


def _purse(session: Session, hero: Character) -> list[str]:
    session.refresh(hero)
    return json.loads(hero.inventory_json)


def test_working_a_trade_earns_coin_and_passes_the_days(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        day, _ = current_time(session, cid)
        result = spend_downtime(session, cid, "work", 3, dice=Die(12))
        assert result["days"] == 3
        assert _purse(session, hero) == ["106 gp"]  # a solid result: 2 gp a day
        assert current_time(session, cid) == (day + 3, "morning")
        notes = session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all()
    assert any("3 days" in note and "6 gp" in note for note in notes)


def test_a_poor_showing_still_pays_a_little(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "work", 2, dice=Die(1))
        assert _purse(session, hero) == ["100 gp", "2 sp"]


def test_brewing_turns_coin_into_healing_potions(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "brew", 2, dice=Die(15))
        assert sorted(_purse(session, hero)) == ["50 gp", "healing potion (2)"]


def test_a_botched_brew_wastes_half_the_herbs(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "brew", 2, dice=Die(1))
        assert sorted(_purse(session, hero)) == ["50 gp", "healing potion"]


def test_you_cannot_brew_what_you_cannot_pay_for(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        hero.inventory_json = json.dumps(["30 gp"])
        session.add(hero)
        session.commit()
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "brew", 2, dice=Die(15))


def test_a_good_night_out_brings_inspiration(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "carouse", 1, dice=Die(18))
        session.refresh(hero)
        assert json.loads(hero.resources_json).get("inspiration") is True
        assert _purse(session, hero) == ["95 gp"]


def test_research_leaves_the_gm_a_lead_to_share(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid)
        result = spend_downtime(
            session, cid, "research", 2, topic="the Shattered Gate", dice=Die(16)
        )
        notes = session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all()
    assert result["success"] is True
    assert any("the Shattered Gate" in note and "GM" in note for note in notes)


def test_research_needs_a_topic(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid)
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "research", 2, topic="  ", dice=Die(16))


def test_the_days_off_leave_the_party_rested_and_free_of_troubles(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        hero.conditions_json = json.dumps(["poisoned", "exhausted"])
        hero.current_hp = 1
        session.add(hero)
        session.commit()
        spend_downtime(session, cid, "work", 2, dice=Die(10))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == []
        assert hero.current_hp == hero.max_hp


def test_downtime_needs_a_safe_place_and_a_sensible_length(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid, "A dark forest road")
        with pytest.raises(ConflictError):
            spend_downtime(session, cid, "work", 2, dice=Die(10))
        _in(session, cid)
        for days in (0, 29):
            with pytest.raises(ValidationError):
                spend_downtime(session, cid, "work", days, dice=Die(10))
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "juggle", 2, dice=Die(10))


@pytest.mark.parametrize(("move", "what"), [
    ("I agree, and I work at the stall for a week and learn everything about spices.", ("work", 7)),
    ("I wait three days for the ship.", ("wait", 3)),
    ("I spend two weeks resting at the inn.", ("wait", 14)),
    ("I stay at the inn for a few days.", ("wait", 3)),
    ("I study the old maps for 5 days.", ("research", 5)),
    ("We celebrate for a month!", ("carouse", 7)),
    ("I spend the next week training with the guard.", ("wait", 7)),
    ("I pay the innkeeper for a week.", ("", 0)),
    ("Can I stay for a week?", ("", 0)),
    ("I ask if I can work here for a week.", ("", 0)),
    ("I walk for two days.", ("", 0)),
    ("I buy food for three days.", ("", 0)),
    ('"I\'ll work here for a week," I lie.', ("", 0)),
    ("I work on the lock.", ("", 0)),
    ("I follow the trail from three days ago.", ("", 0)),
    ("I spend four weeks minding my businesses: a day at each, in turn.", ("work", 28)),
    ("I spend two weeks at home. Each day I feed the cat.", ("wait", 14)),
    ("I pay him 5 gold each week for four weeks.", ("", 0)),
])  # fmt: skip
def test_a_move_can_take_days(move: str, what: tuple[str, int]) -> None:
    assert long_move(move) == what


def test_a_week_in_words_is_a_week_on_the_clock(engine) -> None:
    from dndllm26.game.play import persist_narrative, prepare_action
    from dndllm26.game.prompts import build_dm_prompt
    from dndllm26.game.types import WorldUpdate

    move = "I agree, and I work at the stall for a week."
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid, "Market square")
        hero.current_hp = 1
        session.add(hero)
        session.commit()
        day, _ = current_time(session, cid)
        ready = prepare_action(session, campaign_id=cid, idempotency_key="week", action=move)
        assert current_time(session, cid) == (day + 7, "morning")
        told = build_dm_prompt(ready.context, move, [])[1]
        assert (
            "7 days of downtime (working)" in told and "The move is those days themselves" in told
        )
        session.refresh(hero)
        assert hero.current_hp == hero.max_hp and _purse(session, hero) != ["100 gp"]
        said = session.exec(select(Turn.speaker).where(Turn.campaign_id == cid)).all()
        assert said.index("Player") < len(said) - 1 - said[::-1].index("System")
        update = WorldUpdate(location="Market square", objective="", summary="", choices=("Go.",))
        persist_narrative(
            session, request_id=ready.request_id, dm_text="A week goes by.", world_update=update
        )
        session.commit()
        assert current_time(session, cid)[0] == day + 7


def test_in_the_wild_a_week_is_only_words(engine) -> None:
    from dndllm26.game.play import prepare_action

    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid, "A dark forest")
        day, _ = current_time(session, cid)
        prepare_action(session, campaign_id=cid, idempotency_key="w", action="I wait for a week.")
        assert current_time(session, cid)[0] == day


def test_a_month_can_go_by(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid)
        day, _ = current_time(session, cid)
        assert "lets 28 days go by" in str(spend_downtime(session, cid, "wait", 28)["note"])
        assert current_time(session, cid)[0] == day + 28
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "carouse", 14)

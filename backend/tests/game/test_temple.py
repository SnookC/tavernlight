"""A temple raises the dead for the price in the 2024 rules, and somebody has to pay it."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, FallenHero, Quest, Turn, WorldState
from dndllm26.game.campaigns import add_event, campaign_detail
from dndllm26.game.clock import _set, current_time
from dndllm26.game.exhaustion import exhaustion_penalty
from dndllm26.game.history import needs_successor, record_fallen
from dndllm26.game.holdings import owned, take_over
from dndllm26.game.progression import rest_party
from dndllm26.game.prompts import how_it_ended
from dndllm26.game.temple import raise_the_dead, temple_options
from tests.game.test_exhaustion import Calm
from tests.game.party import make_party, protagonist

CAPTIVE = "Died of wounds as a captive of the gladiators."


def _owner(session: Session, *keys: str, companions: int = 0, place: str = "Grand Bazaar") -> int:
    cid = make_party(session, companions=companions)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    state = state or WorldState(campaign_id=cid)
    state.current_location = place
    session.add(state)
    add_event(session, cid, "choices_updated", {"location": "Grand Bazaar"})
    add_event(session, cid, "choices_updated", {"location": place})
    for key in keys:
        take_over(session, cid, key)
    session.commit()
    return cid


def _dies(session: Session, cid: int, cause: str = CAPTIVE) -> None:
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(["rapier", "198 gp"])
    session.add(hero)
    session.commit()
    record_fallen(session, hero, cause)
    session.commit()


def test_the_fallen_hero_s_people_sell_what_it_takes(engine) -> None:
    with Session(engine) as session:
        cid = _owner(session, "inn", "brewery", "baths", "bees", place="Charcoal Burners' Camp")
        day = current_time(session, cid)[0]
        _dies(session, cid)
        (offer,) = temple_options(session, cid)
        # Raise Dead: 2,000 gp for the casting and a diamond worth 500. The brewery fetches 1,620
        # and the inn 900: nothing smaller will do.
        assert offer["spell"] == "Raise Dead" and offer["cost"] == "2,500 gp" and offer["can"]
        assert (
            "The Black Swan Brewery (1,620 gp)" in offer["note"] and "Inn (900 gp)" in offer["note"]
        )
        told = raise_the_dead(session, cid, offer["fallen_id"])
        hero = protagonist(session, cid)
        assert hero.current_hp == 1 and not needs_successor(session, cid)
        # Her captors kept what they took; the change from the sale is hers.
        assert json.loads(hero.inventory_json) == ["20 gp"]
        assert {one.key for one, _bad in owned(session, cid)} == {"baths", "bees"}
        detail = campaign_detail(session, cid, turn_limit=10)
        assert detail["world_state"].current_location == "The temple near Grand Bazaar"
        assert detail["safe_place"] and current_time(session, cid)[0] == day + 2
        assert "Raise Dead" in told and temple_options(session, cid) == []


def test_death_lets_go_one_rest_at_a_time(engine) -> None:
    with Session(engine) as session:
        cid = _owner(session, "inn", "brewery")
        _dies(session, cid)
        raise_the_dead(session, cid, temple_options(session, cid)[0]["fallen_id"])
        left = []
        for _night in range(5):
            hero = protagonist(session, cid)
            left.append(exhaustion_penalty(hero))
            assert ("raised" in json.loads(hero.conditions_json)) is (left[-1] > 0)
            rest_party(session, cid, "long", 0, dice=Calm(), downtime=True)
            session.expire_all()
        assert left == [4, 3, 2, 1, 0]


def test_a_week_off_is_a_night_s_sleep_each_night(engine) -> None:
    from dndllm26.game.exhaustion import add_exhaustion, exhaustion_level

    with Session(engine) as session:
        cid = _owner(session, "inn", "brewery")
        _dies(session, cid)
        raise_the_dead(session, cid, temple_options(session, cid)[0]["fallen_id"])
        hero = protagonist(session, cid)
        add_exhaustion(session, hero, 3)
        session.commit()
        rest_party(session, cid, "long", 0, dice=Calm(), downtime=True, nights=2)
        session.expire_all()
        hero = protagonist(session, cid)
        assert exhaustion_level(hero) == 1 and exhaustion_penalty(hero) == 2 + 2
        rest_party(session, cid, "long", 0, dice=Calm(), downtime=True, nights=5)
        session.expire_all()
        assert exhaustion_penalty(protagonist(session, cid)) == 0


def test_the_first_words_are_about_what_happened(engine) -> None:
    from dndllm26.game.temple import first_waking

    with Session(engine) as session:
        cid = _owner(session, "inn", "brewery")
        assert first_waking(session, cid) == ""
        _dies(session, cid)
        raise_the_dead(session, cid, temple_options(session, cid)[0]["fallen_id"])
        told = first_waking(session, cid)
        assert "was dead" in told and "The Black Swan Brewery" in told and "Raise Dead" in told
        session.add(Turn(campaign_id=cid, speaker="DM", content="You wake."))
        session.commit()
        assert first_waking(session, cid) == ""


def test_somebody_with_nothing_hears_the_price(engine) -> None:
    with Session(engine) as session:
        cid = _owner(session, "bees")
        _dies(session, cid)
        (offer,) = temple_options(session, cid)
        assert not offer["can"] and "2,500 gp" in offer["note"]
        with pytest.raises(ConflictError):
            raise_the_dead(session, cid, offer["fallen_id"])
        assert needs_successor(session, cid) and len(owned(session, cid)) == 1


def test_a_beast_leaves_the_pack_and_time_runs_out(engine) -> None:
    with Session(engine) as session:
        cid = _owner(session, "barges")
        _dies(session, cid, "Killed by a troll.")
        fallen = temple_options(session, cid)[0]["fallen_id"]
        raise_the_dead(session, cid, fallen)
        assert json.loads(protagonist(session, cid).inventory_json) == ["rapier", "578 gp"]


def test_a_friend_is_raised_in_town_from_the_purse(engine) -> None:
    with Session(engine) as session:
        cid = _owner(session, companions=1, place="Neverwinter Wood")
        friend = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
        ).one()
        name = friend.name
        hero = protagonist(session, cid)
        hero.inventory_json = json.dumps(["2600 gp"])
        session.add(hero)
        record_fallen(session, friend, "Killed by a troll.")
        session.commit()
        assert temple_options(session, cid) == []  # no temple in the wood
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Market Square"
        session.add(state)
        session.commit()
        (offer,) = temple_options(session, cid)
        assert offer["name"] == name and offer["cost"] == "2,500 gp"
        _set(session, cid, current_time(session, cid)[0] + 12, "morning")
        session.commit()
        assert temple_options(session, cid) == []  # now it would take Resurrection: 21,000 gp
        hero = protagonist(session, cid)
        hero.inventory_json = json.dumps(["21,500 gp".replace(",", "")])
        session.add(hero)
        session.commit()
        (offer,) = temple_options(session, cid)
        assert offer["spell"] == "Resurrection"
        raise_the_dead(session, cid, offer["fallen_id"])
        assert json.loads(protagonist(session, cid).inventory_json) == ["500 gp"]
        back = session.exec(select(Character).where(Character.name == name)).one()
        assert back.role == "companion" and back.current_hp == 1
        assert not session.exec(select(FallenHero)).all()


def test_nobody_finishes_a_job_by_dying(engine) -> None:
    from dndllm26.game.play import _track_quests
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        cid = _owner(session)
        session.add(Quest(campaign_id=cid, title="Handle Red Annis", objective="See to her."))
        session.commit()
        _dies(session, cid)
        update = WorldUpdate(location="", objective="", summary="", choices=(), npcs=(),
                             quest_completed="Handle Red Annis")  # fmt: skip
        _track_quests(session, cid, update, "The gladiator drags Red Annis away. " * 4)
        quest = session.exec(select(Quest).where(Quest.title == "Handle Red Annis")).one()
        assert quest.status == "active"


def test_a_death_is_told_as_one() -> None:
    lost = {"status": "defeat", "protagonist_combatant_id": None, "combatants": []}
    assert how_it_ended(lost, ["The gladiator drags the fallen away.", "Cora dies."]) == "died"
    held = {**lost, "protagonist_combatant_id": 4}
    assert how_it_ended(held, ["Cora survives, wounded and stripped of their gear."]) == "defeat"

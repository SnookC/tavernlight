"""The fighting pit: bouts to the knock-out, for a purse and a bet, up a board of twenty names."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter, FallenHero, Turn, WorldState
from dndllm26.game import combat, style
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import advance_clock, current_time
from dndllm26.game.combat import ENEMIES, encounter_detail
from dndllm26.game.evening import pit
from dndllm26.game.market import purse_copper
from tests.game.party import make_party, protagonist
from tests.game.test_bones import gold, in_town, tomorrow


def foes(session: Session, encounter: Encounter) -> list[Combatant]:
    return [
        one for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all() if one.side == "enemy"
    ]  # fmt: skip


def hero_in(session: Session, encounter: Encounter) -> Combatant:
    return next(
        one for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all() if one.character_id and one.side == "party"
    )  # fmt: skip


@pytest.fixture
def calm(monkeypatch):
    """Nobody swings before the hero does."""
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])


@pytest.fixture
def for_real():
    before = style._current
    style._current = "true"
    yield
    style._current = before


def step_in(session: Session, campaign_id: int, bet: int = 0) -> Encounter:
    pit.begin(session, campaign_id, bet)
    encounter = combat.active_encounter(session, campaign_id)
    assert encounter is not None
    return encounter


def knock_down(session: Session, encounter: Encounter) -> list[str]:
    for one in foes(session, encounter):
        one.current_hp, one.defeated = 0, True
        session.add(one)
    session.flush()
    events: list[str] = []
    combat._settle_if_decided(session, encounter, events)
    session.commit()
    return events


def go_down(session: Session, encounter: Encounter) -> list[str]:
    hero = hero_in(session, encounter)
    hero.current_hp = 0
    session.add(hero)
    session.flush()
    events: list[str] = []
    combat._settle_if_decided(session, encounter, events)
    session.commit()
    return events


def test_every_name_on_the_board_is_a_foe_the_game_knows() -> None:
    assert len(pit.BOARD) == 20
    assert all(one.kind in ENEMIES for one in (*pit.BOARD, *pit.CHALLENGERS))
    costs = [combat.ENEMY_COSTS.get(one.kind, 1) for one in pit.BOARD]
    assert costs == sorted(costs)
    purses = [one.purse for one in pit.BOARD]
    assert purses == sorted(purses)
    names = [one.name for one in (*pit.BOARD, *pit.CHALLENGERS)]
    assert len(set(names)) == len(names)


def test_the_pit_opens_in_the_evening_in_town(engine):
    with Session(engine) as session:
        campaign_id = in_town(session, time="morning")
        assert not pit.view(session, campaign_id)["open"]
        advance_clock(session, campaign_id, "evening")
        seen = pit.view(session, campaign_id)
        assert seen["open"] and seen["next"]["name"] == pit.BOARD[0].name
        assert seen["bets"] == [5]
        state = session.exec(select(WorldState)).one()
        state.current_location = "Deep in the Thornwood"
        session.add(state)
        session.commit()
        assert not pit.view(session, campaign_id)["open"]
        with pytest.raises(ConflictError):
            pit.begin(session, campaign_id, 0)


def test_a_seasoned_hero_starts_further_up(engine):
    with Session(engine) as session:
        campaign_id = in_town(session, level=9)
        first = pit.view(session, campaign_id)["next"]
        assert first["rung"] > 8
        assert first["danger"] in {"Fair", "Hard"}


def test_a_bout_won_pays_the_purse_and_the_bet(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session)
        odds = pit.view(session, campaign_id)["next"]["pays"]
        encounter = step_in(session, campaign_id, 5)
        assert gold(session, campaign_id) == 15
        assert encounter.name.startswith("The pit: ")
        assert encounter_detail(session, campaign_id)["bout"]["bet"] == 5
        events = knock_down(session, encounter)
        assert encounter.status == "victory"
        first = pit.BOARD[0]
        assert gold(session, campaign_id) == 20 + first.purse + odds * 5 // 100
        assert not any("search the fallen" in one for one in events)
        assert all(
            json.loads(one.resources_json).get("knocked_out") for one in foes(session, encounter)
        )
        assert pit.view(session, campaign_id)["beaten"] == 1
        assert current_time(session, campaign_id)[1] == "night"


def test_one_bout_an_evening(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session)
        knock_down(session, step_in(session, campaign_id))
        seen = pit.view(session, campaign_id)
        assert not seen["open"] and "tomorrow" in seen["why"]
        tomorrow(session, campaign_id)
        assert pit.view(session, campaign_id)["next"]["rung"] == 2


def test_a_bout_lost_costs_the_bet_and_nothing_else(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session)
        encounter = step_in(session, campaign_id, 5)
        go_down(session, encounter)
        assert encounter.status == "defeat"
        hero = protagonist(session, campaign_id)
        assert hero.current_hp == 1
        assert "longsword" in json.loads(hero.inventory_json)
        assert gold(session, campaign_id) == 15
        assert session.exec(select(FallenHero)).first() is None
        state = session.exec(select(WorldState)).one()
        assert "Captive" not in state.current_location
        tomorrow(session, campaign_id)
        assert pit.view(session, campaign_id)["next"]["rung"] == 1  # another try


def test_nobody_dies_in_the_pit(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session)
        encounter = step_in(session, campaign_id)
        hero = hero_in(session, encounter)
        combat._killed_outright(session, encounter, hero, "Somebody", [])
        assert not hero.defeated and hero.current_hp == 0
        combat._kill(session, encounter, hero, [])
        assert not hero.defeated
        go_down(session, encounter)
        assert protagonist(session, campaign_id).current_hp == 1


def test_the_bout_is_over_when_the_hero_is_down_whoever_else_stands(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first() or WorldState(campaign_id=campaign_id)
        state.current_location = "The Gilded Otter, a tavern"
        session.add(state)
        session.commit()
        advance_clock(session, campaign_id, "evening")
        encounter = step_in(session, campaign_id)
        assert len(foes(session, encounter)) == 2  # one second for each friend
        mine = next(
            one for one in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all() if one.name == "Ash"
        )  # fmt: skip
        mine.current_hp = 0
        session.add(mine)
        session.flush()
        assert combat._settle_if_decided(session, encounter, [])
        assert encounter.status == "defeat"
        assert all(one.current_hp > 0 for one in session.exec(select(Character)).all())


def test_a_bet_is_kept_within_the_house_limit_and_the_purse(engine):
    with Session(engine) as session:
        campaign_id = in_town(session, gold=3)
        assert pit.view(session, campaign_id)["bets"] == []
        with pytest.raises(ValidationError):
            pit.begin(session, campaign_id, 5)
        with pytest.raises(ValidationError):
            pit.begin(session, campaign_id, -5)
        assert purse_copper(protagonist(session, campaign_id)) == 300


def test_giving_up_is_a_tap_on_the_sand(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session)
        encounter = step_in(session, campaign_id, 5)
        events: list[str] = []
        combat._yield(session, encounter, hero_in(session, encounter), events)
        session.commit()
        assert encounter.status == "defeat" and "taps" in " ".join(events)
        state = session.exec(select(WorldState)).one()
        assert "captive" not in state.current_location.casefold()
        assert gold(session, campaign_id) == 15


def test_whoever_beats_the_last_name_is_the_champion_and_defends_it(engine, calm, for_real):
    with Session(engine) as session:
        campaign_id = in_town(session, level=20, gold=500)
        for _bout in range(12):
            if pit.view(session, campaign_id)["champion"]:
                break
            knock_down(session, step_in(session, campaign_id))
            tomorrow(session, campaign_id)
        seen = pit.view(session, campaign_id)
        assert seen["champion"]
        assert any("champion" in one.content for one in session.exec(select(Turn)).all())
        assert "champion" in build_campaign_context(session, campaign_id, turn_limit=6).world.pit
        assert not seen["open"] and "challenger" in seen["why"]
        for _day in range(7):
            tomorrow(session, campaign_id)
        seen = pit.view(session, campaign_id)
        assert seen["open"] and seen["next"]["name"] in {one.name for one in pit.CHALLENGERS}
        go_down(session, step_in(session, campaign_id))
        assert not pit.view(session, campaign_id)["champion"]  # the title goes with the bout
        tomorrow(session, campaign_id)
        assert pit.view(session, campaign_id)["next"]["rung"] == 20


def test_the_storyteller_knows_that_it_is_a_bout(engine, calm, for_real):
    from dndllm26.game.prompts import how_it_ended

    with Session(engine) as session:
        campaign_id = in_town(session)
        encounter = step_in(session, campaign_id)
        assert "pit" in build_campaign_context(session, campaign_id, turn_limit=6).world.pit
        events = knock_down(session, encounter)
        assert how_it_ended(encounter_detail(session, campaign_id), events) == "bout_won"
        tomorrow(session, campaign_id)
        encounter = step_in(session, campaign_id)
        events = go_down(session, encounter)
        assert how_it_ended(encounter_detail(session, campaign_id), events) == "bout_lost"

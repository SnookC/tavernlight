"""Yielding: against people (not beasts or monsters), a losing hero can throw down their weapons."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Encounter, WorldState
from dndllm26.game.combat import encounter_detail
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_yield_to_bandits_and_be_taken_captive(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue", level=1)
        legal = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "surrender" in legal
        hp_before = session.get(Character, me.id).current_hp
        events = _act(session, encounter, "surrender", "yield-1")
        session.refresh(encounter)
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == encounter.campaign_id)
        ).one()
        hero = session.get(Character, me.id)
    assert encounter.status == "defeat"
    assert any("surrender" in e.casefold() for e in events)
    assert (
        "captive" in state.active_objective.casefold()
        or "captive" in state.current_location.casefold()
    )
    assert any("surrendered" in fact for fact in json.loads(state.facts_json))
    assert "wounded" not in json.loads(hero.conditions_json)
    assert hero.current_hp == hp_before


def test_no_yielding_to_wolves(engine) -> None:
    from dndllm26.game import combat
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        encounter = combat.start_encounter(session, cid, ["wolf"])
        if session.get(Encounter, encounter.id).status != "active":
            return
        legal = {a["id"] for a in encounter_detail(session, cid)["legal_actions"]}
    assert "surrender" not in legal

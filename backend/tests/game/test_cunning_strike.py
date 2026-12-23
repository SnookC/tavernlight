"""Cunning Strike (2024 rogue, level 5): give up 1d6 of Sneak Attack to trip the foe or to slip
back out of reach afterwards."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS
from dndllm26.game.combat import attack_damage_formula, encounter_detail
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_cunning_strikes_are_rogue_moves_from_level_five() -> None:
    for key in ("cunning_trip", "cunning_withdraw"):
        assert key in CLASSES["Rogue"]["actions"]
        assert COMBAT_ACTIONS[key]["min_level"] == 5
    assert attack_damage_formula("sneak_attack", "1d8", 5) == "1d8+3d6"
    assert attack_damage_formula("cunning_trip", "1d8", 5) == "1d8+2d6"
    assert attack_damage_formula("cunning_withdraw", "1d8", 9) == "1d8+4d6"


def _rogue_with_an_opening(session: Session, level: int):
    encounter, me = _fight(session, "Rogue", level=level)
    fighters = session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    hero = next(c for c in fighters if c.side == "party")
    foe = next(c for c in fighters if c.side == "enemy")
    hero.conditions_json = json.dumps(
        ["hidden"]
    )  # striking from hiding: advantage, so Sneak Attack
    hero.lane, foe.lane = "front", "front"
    foe.max_hp = foe.current_hp = 80
    session.add_all([hero, foe])
    session.commit()
    return encounter, hero, foe


def test_they_are_offered_when_sneak_attack_is(engine) -> None:
    with Session(engine) as session:
        encounter, _hero, _foe = _rogue_with_an_opening(session, 5)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert {"sneak_attack", "cunning_trip", "cunning_withdraw"} <= ids
    with Session(engine) as session:
        encounter, _hero, _foe = _rogue_with_an_opening(session, 4)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "cunning_trip" not in ids


def test_withdraw_slips_back_out_of_reach_after_the_hit(engine) -> None:
    with Session(engine) as session:
        encounter, hero, foe = _rogue_with_an_opening(session, 5)
        events = _act(
            session, encounter, "cunning_withdraw", "withdraw-1", target_id=foe.id, total=30
        )
        session.refresh(hero)
        session.refresh(foe)
        assert foe.current_hp < 80
        assert hero.lane == "back"
        assert any("slips back" in e for e in events), events
        assert not any("parting swing" in e for e in events)


@pytest.mark.parametrize("fails", [True, False])
def test_trip_knocks_the_foe_prone_unless_it_saves(engine, monkeypatch, fails) -> None:
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "_cunning_save", lambda *a, **k: not fails)
    with Session(engine) as session:
        encounter, _hero, foe = _rogue_with_an_opening(session, 5)
        events = _act(session, encounter, "cunning_trip", "trip-1", target_id=foe.id, total=30)
        # (It may get back up on its own turn, as a shoved foe does.)
        assert any("falls prone" in e for e in events) is fails, events
        assert any("keeps its feet" in e for e in events) is not fails


def test_help_explains_the_trade() -> None:
    from dndllm26.game.action_help import describe_action as action_help

    assert "1d6" in action_help("cunning_trip") and "prone" in action_help("cunning_trip")
    assert "back lane" in action_help("cunning_withdraw")


def _give_kit(session: Session, hero: Combatant) -> None:
    from dndllm26.db.models import Character

    character = session.get(Character, hero.character_id)
    character.inventory_json = json.dumps([*json.loads(character.inventory_json), "poisoner's kit"])
    session.add(character)
    session.commit()


def test_poison_needs_a_poisoners_kit(engine) -> None:
    assert COMBAT_ACTIONS["cunning_poison"]["min_level"] == 5
    with Session(engine) as session:
        encounter, _hero, _foe = _rogue_with_an_opening(session, 5)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "cunning_poison" not in ids
    with Session(engine) as session:
        encounter, hero, _foe = _rogue_with_an_opening(session, 5)
        _give_kit(session, hero)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "cunning_poison" in ids


@pytest.mark.parametrize("fails", [True, False])
def test_poison_leaves_the_foe_poisoned_unless_it_saves(engine, monkeypatch, fails) -> None:
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "_cunning_save", lambda *a, **k: not fails)
    with Session(engine) as session:
        encounter, hero, foe = _rogue_with_an_opening(session, 5)
        _give_kit(session, hero)
        events = _act(session, encounter, "cunning_poison", "poison-1", target_id=foe.id, total=30)
        session.refresh(foe)
        assert ("poisoned" in json.loads(foe.conditions_json)) is fails, events


def test_the_market_sells_a_poisoners_kit() -> None:
    from dndllm26.game.market import STOCK

    assert any(row[0] == "poisoner's kit" for row in STOCK)

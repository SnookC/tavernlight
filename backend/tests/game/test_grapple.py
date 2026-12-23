"""Grapple: an Athletics check to seize a foe so it can't run, and has to deal with you first."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.combat import (
    apply_combat_roll,
    check_morale,
    encounter_detail,
    grapple_turn,
    prepare_combat_action,
)
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_morale import Die, _down
from tests.game.test_morale import _fight as _brawl


def _person(name: str, side: str, **resources) -> Combatant:
    return Combatant(encounter_id=1, name=name, side=side, initiative=1, max_hp=10, current_hp=10,
                     armor_class=12, resources_json=json.dumps(resources))  # fmt: skip


def _grip(foe: Combatant, by: str, dc: int) -> None:
    resources = json.loads(foe.resources_json)
    resources.update(grappled_by=by, grapple_dc=dc)
    foe.resources_json = json.dumps(resources)
    foe.conditions_json = json.dumps(["grappled"])


def test_a_fighter_seizes_a_bandit(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    # Its pull against the grip on its own turn is tested on its own below.
    monkeypatch.setattr(combat, "grapple_turn", lambda *_args, **_kw: None)
    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=1)
        detail = encounter_detail(session, encounter.campaign_id)
        grab = next(a for a in detail["legal_actions"] if a["id"] == "grapple")
        assert grab["requires_target"] is True
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="grab-that-one",
            action_id="grapple",
            target_id=foe["id"],
            destination_lane=None,
        )
        assert pending.dc == 11 and pending.formula.startswith("1d20")
        roll = DiceRoll(
            campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
            rolls_json="[15]", total=18, dc=pending.dc, outcome="success", reason=pending.reason,
        )  # fmt: skip
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        held = session.get(Combatant, foe["id"])
        resources = json.loads(held.resources_json)
        conditions = json.loads(held.conditions_json)
        strength = me.strength
    assert any("grabs hold of" in e for e in events)
    assert "grappled" in conditions
    assert resources["grappled_by"] == me.name
    assert resources["grapple_dc"] == 8 + 2 + (strength - 10) // 2


def test_a_held_foe_must_fight_whoever_holds_it() -> None:
    hero = _person("Mira", "party")
    hero.lane = "front"
    foe = _person("Bandit", "enemy")
    _grip(foe, "Mira", 30)
    events: list[str] = []
    assert grapple_turn(foe, [hero], events) is hero
    assert "grappled" in json.loads(foe.conditions_json)
    assert any("struggles" in e for e in events)


def test_a_strong_pull_breaks_the_grip() -> None:
    hero = _person("Mira", "party")
    hero.lane = "front"
    foe = _person("Bandit", "enemy")
    _grip(foe, "Mira", 2)
    events: list[str] = []
    assert grapple_turn(foe, [hero], events) is None
    assert "grappled" not in json.loads(foe.conditions_json)
    assert any("breaks free" in e for e in events)


def test_the_grip_goes_when_the_holder_falls_or_steps_back() -> None:
    hero = _person("Mira", "party")
    hero.current_hp = 0
    foe = _person("Bandit", "enemy")
    _grip(foe, "Mira", 30)
    assert grapple_turn(foe, [hero], []) is None
    assert "grappled" not in json.loads(foe.conditions_json)
    hero.current_hp, hero.lane = 10, "back"
    _grip(foe, "Mira", 30)
    assert grapple_turn(foe, [hero], []) is None
    assert grapple_turn(_person("Wolf", "enemy"), [hero], []) is None  # nobody holds it


def test_a_held_foe_cannot_run_and_is_taken_captive(engine) -> None:
    with Session(engine) as session:
        encounter, foes = _brawl(session, ["bandit", "bandit"])
        _down(session, foes[0])
        _grip(foes[1], "Borin", 13)
        session.add(foes[1])
        session.flush()
        events: list[str] = []
        assert check_morale(session, encounter, events, dice=Die(4)) is True
        session.refresh(foes[1])
        resources = json.loads(foes[1].resources_json)
    assert resources.get("surrendered") is True and not resources.get("fled")
    assert any("pinned" in e and "captive" in e for e in events)


def test_shoving_and_grabbing_need_you_in_the_front_line(engine) -> None:
    import pytest
    from sqlmodel import select

    from dndllm26.core.errors import ConflictError, ValidationError

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.lane = "back"
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        ids = {a["id"] for a in detail["legal_actions"]}
        assert not {"shove", "grapple"} & ids
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        with pytest.raises((ConflictError, ValidationError)):
            prepare_combat_action(
                session,
                campaign_id=encounter.campaign_id,
                encounter_id=encounter.id,
                idempotency_key="reach-from-back",
                action_id="grapple",
                target_id=foe["id"],
                destination_lane=None,
            )

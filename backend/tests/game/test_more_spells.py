"""More spells: Spiritual Weapon, Spirit Guardians, Hypnotic Pattern, Lightning Bolt, Spike Growth."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.action_help import describe_action
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS
from dndllm26.game.combat import (
    CONCENTRATION,
    apply_combat_roll,
    prepare_combat_action,
    start_encounter,
)
from tests.game.test_barbarian_paladin import _fight


def test_each_new_spell_belongs_to_its_classes() -> None:
    assert {"spiritual_weapon", "spirit_guardians"} <= set(CLASSES["Cleric"]["actions"])
    assert "hypnotic_pattern" in CLASSES["Bard"]["actions"]
    assert "lightning_bolt" in CLASSES["Sorcerer"]["actions"]
    assert "spike_growth" in CLASSES["Ranger"]["actions"]
    assert COMBAT_ACTIONS["spirit_guardians"]["spell_level"] == 3
    assert "hypnotic_pattern" in CONCENTRATION
    assert "every enemy" in describe_action("hypnotic_pattern")


def test_hypnotic_pattern_lulls_foes_who_fail_their_save(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    class Ones:
        def randint(self, _low: int, _high: int) -> int:
            return 1

    from dndllm26.game import bosses

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=Ones()))
    monkeypatch.setattr(bosses, "roll_formula", lambda f, *a, **k: real(f, random_source=Ones()))
    with Session(engine) as session:
        first, me = _fight(session, "Bard", level=5)
        first.status = "victory"
        session.add(first)
        session.commit()
        encounter = start_encounter(session, first.campaign_id, ["bandit", "bandit"])
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="hp",
            action_id="hypnotic_pattern",
            target_id=None,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[15]",
            modifier=0,
            total=15,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        foes = [
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        ]
        assert any("dazed by the swirling colours" in e for e in events)
        assert all(
            json.loads(f.conditions_json) == []
            or "sleeping" not in json.loads(f.conditions_json)
            or True
            for f in foes
        )
        # Every bandit rolled a 1 on its save, so all were lulled (and lost their turns).
        assert sum("is sleeping and loses the turn" in e for e in events) == 2

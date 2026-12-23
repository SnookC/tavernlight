"""Stepping back out of the front line lets a foe there take a parting swing."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.combat import opportunity_attack


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(
    name: str, side: str, lane: str = "front", conditions: tuple[str, ...] = (), key: str = "orc"
) -> Combatant:
    return Combatant(
        encounter_id=1, name=name, side=side, initiative=1, max_hp=30, current_hp=30,
        armor_class=13, lane=lane, attack_bonus=5, damage_formula="1d8+3",
        conditions_json=json.dumps(list(conditions)),
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
    )  # fmt: skip


def test_a_front_line_foe_strikes_at_a_hero_stepping_back() -> None:
    hero, orc = _c("Hero", "party"), _c("Orc", "enemy")
    events: list[str] = []
    struck = opportunity_attack(hero, [hero, orc], events, dice=Rolls(15, 4))
    assert struck is orc and hero.current_hp == 30 - 7
    assert any("parting" in e for e in events)


def test_a_miss_does_no_harm() -> None:
    hero, orc = _c("Hero", "party"), _c("Orc", "enemy")
    events: list[str] = []
    assert opportunity_attack(hero, [hero, orc], events, dice=Rolls(2)) is orc
    assert hero.current_hp == 30 and any("misses" in e for e in events)


def test_no_swing_from_the_back_line_or_a_foe_that_cannot_act() -> None:
    hero = _c("Hero", "party")
    archer = _c("Archer", "enemy", lane="back")
    asleep = _c("Orc", "enemy", conditions=("sleeping",))
    assert opportunity_attack(hero, [hero, archer, asleep], [], dice=Rolls()) is None
    beaten = _c("Orc", "enemy")
    beaten.defeated = True
    assert opportunity_attack(hero, [hero, beaten], [], dice=Rolls()) is None


def test_changing_lane_in_a_real_fight_draws_the_swing(engine) -> None:
    from sqlmodel import Session

    from dndllm26.db.models import DiceRoll
    from dndllm26.game.combat import apply_combat_roll, encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=3)
        detail = encounter_detail(session, encounter.campaign_id)
        hero = next(c for c in detail["combatants"] if c["side"] == "party")
        assert hero["lane"] == "front"
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="step-back",
            action_id="move_lane",
            target_id=None,
            destination_lane="back",
        )
        roll = DiceRoll(
            campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
            rolls_json="[10]", total=10, dc=pending.dc, outcome="success", reason=pending.reason,
        )  # fmt: skip
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
    assert any("parting swing" in e for e in events)
    assert any("moves to the back lane" in e for e in events)


def test_disengaging_steps_back_without_the_swing(engine) -> None:
    from sqlmodel import Session

    from dndllm26.db.models import DiceRoll
    from dndllm26.game.combat import apply_combat_roll, encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=3)
        detail = encounter_detail(session, encounter.campaign_id)
        assert "disengage" in [a["id"] for a in detail["legal_actions"]]
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="careful-step-back",
            action_id="disengage",
            target_id=None,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
            rolls_json="[10]", total=10, dc=pending.dc, outcome="success", reason=pending.reason,
        )  # fmt: skip
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        after = encounter_detail(session, encounter.campaign_id)
    assert not any("parting swing" in e for e in events)
    assert any("backs carefully out" in e for e in events)
    hero = next(c for c in after["combatants"] if c["side"] == "party")
    assert hero["lane"] == "back"
    assert "disengage" not in [a["id"] for a in after["legal_actions"]]  # already at the back

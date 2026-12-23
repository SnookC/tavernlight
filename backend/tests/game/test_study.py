"""Study (an action, 2024 rules): recall what you know of a foe with the right knowledge skill."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.bestiary import foes_faced
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    study_dc,
    study_skill,
)
from tests.game.test_barbarian_paladin import _fight


def _foe(key: str) -> Combatant:
    return Combatant(encounter_id=1, name=key, side="enemy", initiative=1, max_hp=10, current_hp=10,
                     armor_class=12, resources_json=json.dumps({"enemy_key": key}))  # fmt: skip


def test_the_right_lore_for_each_kind_of_foe() -> None:
    assert study_skill(_foe("zombie")) == "Religion"
    assert study_skill(_foe("bandit")) == "History"
    assert study_skill(_foe("wolf")) == "Nature"
    assert study_skill(_foe("gargoyle")) == "Arcana"
    assert study_dc(_foe("bandit")) == 12
    assert study_dc(_foe("troll")) == 15


def _study(session, encounter, foe_id: int, outcome: str, key: str):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id="study",
        target_id=foe_id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
        rolls_json="[15]", total=18 if outcome == "success" else 2, dc=pending.dc,
        outcome=outcome, reason=pending.reason,
    )  # fmt: skip
    session.add(roll)
    session.flush()
    return pending, apply_combat_roll(session, pending.id, roll)


def test_studying_a_bandit_reveals_its_measure_and_fills_the_bestiary(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Wizard", level=1)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        foe.current_hp = foe.max_hp = 300
        session.add(foe)
        session.commit()
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert legal["study"]["requires_target"] is True
        pending, events = _study(session, encounter, foe.id, "success", "study-1")
        assert "History" in pending.formula or pending.dc == 12
        assert any("AC" in e and "HP" in e for e in events)
        bandit = next(
            row for row in foes_faced(session, encounter.campaign_id) if row["name"] == "Bandit"
        )
        assert "AC" in str(bandit["known"])
        legal = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
    assert "study" not in legal  # nothing left to learn about these foes


def test_a_failed_study_teaches_nothing(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Wizard", level=1)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        foe.current_hp = foe.max_hp = 300
        session.add(foe)
        session.commit()
        _pending, events = _study(session, encounter, foe.id, "failure", "study-2")
        bandit = next(
            row for row in foes_faced(session, encounter.campaign_id) if row["name"] == "Bandit"
        )
    assert any("can't place" in e for e in events)
    assert "AC" not in str(bandit["known"])


def test_everyday_actions_say_what_they_do(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Wizard", level=1)
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
    assert legal["study"]["description"].startswith("Knowledge check")
    assert legal["dodge"]["description"].startswith("Harder to hit")
    assert legal["flee"]["description"].startswith("A check to get away")

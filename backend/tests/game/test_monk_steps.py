"""Monks from level 2: Patient Defense (Dodge) and Step of the Wind (change lane, no parting
swing), both as bonus actions."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.combat import encounter_detail
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_a_monk_steps_back_on_the_wind_and_keeps_the_action(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Monk", level=2)
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert legal["step_of_the_wind"].get("bonus") is True
        assert legal["patient_defense"].get("bonus") is True
        events = _act(session, encounter, "step_of_the_wind", "wind-1", lane="back")
        detail = encounter_detail(session, encounter.campaign_id)
    assert not any("parting swing" in e for e in events)
    assert any("still has an action" in e for e in events)
    me = next(c for c in detail["combatants"] if c["side"] == "party")
    assert me["lane"] == "back"


def test_patient_defense_dodges_as_a_bonus_action(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Monk", level=2)
        events = _act(session, encounter, "patient_defense", "patient-1")
        detail = encounter_detail(session, encounter.campaign_id)
    me = next(c for c in detail["combatants"] if c["side"] == "party")
    assert "dodging" in me["conditions"]
    assert any("still has an action" in e for e in events)


def test_a_level_one_monk_has_neither(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Monk", level=1)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
    assert not {"step_of_the_wind", "patient_defense"} & ids

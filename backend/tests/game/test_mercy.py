"""Knocking out instead of killing, and a scene after the fight that remembers who was in it."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Encounter
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    start_encounter,
)
from dndllm26.game.foes_at_large import fallen_foes
from dndllm26.game.gm_memory import ruled_since_last_scene
from dndllm26.game.mercy import alive_wanted, choose
from dndllm26.game.prompts import became_of
from dndllm26.main import create_app
from tests.game.party import make_party
from tests.game.test_demand_surrender import _foes, _seasoned


def _fight(session: Session, *foes: str, names=(), weapon: str = "longsword") -> Encounter:
    cid = _seasoned(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps([weapon, "arrows (20)"])
    session.add(hero)
    start_encounter(session, cid, list(foes or ("bandit",)), names)
    encounter = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    everyone = session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    for one in everyone:
        one.max_hp = one.current_hp = 200 if one.side == "party" else 1
        sheet = json.loads(one.resources_json or "{}")
        sheet["morale_checked"] = True
        one.resources_json = json.dumps(sheet)
        session.add(one)
    session.commit()
    detail = encounter_detail(session, cid)
    encounter.turn_index = [one["id"] for one in detail["combatants"]].index(
        detail["protagonist_combatant_id"]
    )
    session.add(encounter)
    session.commit()
    return encounter


def _strike(session: Session, encounter: Encounter) -> list[str]:
    pending, _ = prepare_combat_action(
        session, campaign_id=encounter.campaign_id, encounter_id=encounter.id, idempotency_key="s",
        action_id="weapon_attack", target_id=_foes(session, encounter)[0].id, destination_lane=None,
    )  # fmt: skip
    roll = DiceRoll(
        campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
        rolls_json="[15]", modifier=5, total=25, dc=pending.dc, outcome="success",
        reason=pending.reason,
    )  # fmt: skip
    pending.status = "resolved"
    session.add_all([roll, pending])
    session.flush()
    return apply_combat_roll(session, pending.id, roll)


def test_a_melee_blow_can_leave_them_alive(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, names=("Rusk",))
        cid = encounter.campaign_id
        assert not alive_wanted(session, cid)
        assert choose(session, cid, True) and alive_wanted(session, cid)
        assert encounter_detail(session, cid)["take_alive"] is True
        told = " ".join(_strike(session, encounter))
        assert "Rusk is knocked out, alive." in told
        session.refresh(encounter)
        assert encounter.status == "victory"
        assert fallen_foes(session, cid) == ["Rusk (captured)"]
        assert any(
            "Rusk" in one and "knocked out" in one for one in ruled_since_last_scene(session, cid)
        )
        ended = encounter_detail(session, cid)
        rusk = next(one for one in ended["combatants"] if one["name"] == "Rusk")
        assert rusk["fate"] == "knocked out"
        assert "Rusk" in became_of(ended) and "out cold" in became_of(ended)


def test_without_the_word_they_die(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, names=("Rusk",))
        assert "knocked out" not in " ".join(_strike(session, encounter))
        assert fallen_foes(session, encounter.campaign_id) == ["Rusk (slain)"]
        ended = encounter_detail(session, encounter.campaign_id)
        assert "Rusk" in became_of(ended) and "dead" in became_of(ended)


def test_an_arrow_kills_whatever_you_wish(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, names=("Rusk",), weapon="longbow")
        choose(session, encounter.campaign_id, True)
        assert "knocked out" not in " ".join(_strike(session, encounter))
        assert fallen_foes(session, encounter.campaign_id) == ["Rusk (slain)"]


def _foe(name: str, **more) -> dict:
    return {"side": "enemy", "name": name, "defeated": True, "kind": "bandit", "fate": "", **more}


@pytest.mark.parametrize(
    ("foes", "says"),
    [
        ([_foe("Bandit 1"), _foe("Bandit 2")], ["Bandit 1", "Bandit 2", "dead"]),
        ([_foe("Rusk", fate="fled"), _foe("Bandit")], ["Rusk", "got away", "Bandit", "dead"]),
        ([_foe("Rusk", fate="surrendered")], ["Rusk", "given up"]),
        ([_foe("Skeleton", kind="skeleton")], ["Skeleton", "destroyed"]),
    ],
)
def test_the_gm_hears_what_became_of_each(foes, says) -> None:
    told = became_of({"combatants": [{"side": "party", "name": "Cora"}, *foes]})
    assert all(one in told for one in says) and "Cora" not in told


def test_no_foes_no_words() -> None:
    assert became_of(None) == "" and became_of({"combatants": []}) == ""


def test_the_switch_answers(settings) -> None:
    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid = make_party(session, companions=0)
            session.commit()
        said = client.patch(f"/api/campaigns/{cid}/take-alive", json={"on": True})
        assert said.status_code == 200 and said.json() == {"take_alive": True}
        assert client.patch("/api/campaigns/99999/take-alive", json={"on": True}).status_code == 404

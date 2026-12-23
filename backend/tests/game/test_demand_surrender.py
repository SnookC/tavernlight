"""Demand Surrender: once the fight has turned, a hero can try to cow people into giving up."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll, Encounter
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    surrender_dc,
)


def _foes(session: Session, encounter: Encounter) -> list[Combatant]:
    return list(
        session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).all()
    )


def _actions(session: Session, encounter: Encounter) -> set[str]:
    return {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}


def _demand(session: Session, encounter: Encounter, outcome: str) -> list[str]:
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=f"demand-{outcome}",
        action_id="demand_surrender",
        target_id=None,
        destination_lane=None,
    )
    assert pending.dc == surrender_dc(standing=1, total=2)
    roll = DiceRoll(
        campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
        rolls_json="[12]", modifier=0, total=20 if outcome == "success" else 3, dc=pending.dc,
        outcome=outcome, reason=pending.reason,
    )  # fmt: skip
    session.add(roll)
    session.flush()
    return apply_combat_roll(session, pending.id, roll)


def _seasoned(session: Session) -> int:
    """Level 5, so a solo hero faces the whole group rather than a single foe."""
    from dndllm26.db.models import Character
    from tests.game.party import make_party

    cid = make_party(session, companions=0)
    for hero in session.exec(select(Character).where(Character.campaign_id == cid)).all():
        hero.level = 5
        session.add(hero)
    session.flush()
    return cid


def _one_down(session: Session, encounter: Encounter) -> None:
    """One bandit falls; the other won't run on its own and the hero can't fall this round."""
    first, second = _foes(session, encounter)
    first.defeated, first.current_hp = True, 0
    second.resources_json = json.dumps({"morale_checked": True})
    hero = session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).one()
    hero.max_hp = hero.current_hp = 200
    session.add_all([first, second, hero])
    session.commit()


def test_the_dc_follows_how_the_fight_has_gone() -> None:
    assert surrender_dc(standing=1, total=2) == 12  # half of them down
    assert surrender_dc(standing=2, total=3) == 17  # one down, two still standing
    assert surrender_dc(standing=3, total=4) == 19


def test_offered_once_people_have_fallen_and_success_ends_the_fight(engine) -> None:
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        cid = _seasoned(session)
        encounter = start_encounter(session, cid, ["bandit", "bandit"])
        assert "demand_surrender" not in _actions(session, encounter)
        _one_down(session, encounter)
        assert "demand_surrender" in _actions(session, encounter)
        events = _demand(session, encounter, "success")
        session.refresh(encounter)
        survivor = _foes(session, encounter)[1]
    assert encounter.status == "victory"
    assert json.loads(survivor.resources_json).get("surrendered") is True
    assert any("surrender" in event for event in events)


def test_a_failed_demand_is_laughed_off_and_cannot_be_repeated(engine) -> None:
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        cid = _seasoned(session)
        encounter = start_encounter(session, cid, ["bandit", "bandit"])
        first, second = _foes(session, encounter)
        first.defeated, first.current_hp = True, 0
        second.resources_json = json.dumps({"morale_checked": True})  # no running off by itself
        session.add_all([first, second])
        hero = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        hero.max_hp = hero.current_hp = 200  # and the hero can't fall this round
        session.add(hero)
        session.commit()
        events = _demand(session, encounter, "failure")
        session.refresh(encounter)
        assert encounter.status == "active"
        assert any("refuse" in event or "laugh" in event for event in events)
        assert "demand_surrender" not in _actions(session, encounter)


def test_beasts_cannot_be_talked_down(engine) -> None:
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        cid = _seasoned(session)
        encounter = start_encounter(session, cid, ["wolf", "wolf"])
        first = _foes(session, encounter)[0]
        first.defeated, first.current_hp = True, 0
        session.add(first)
        session.commit()
        assert "demand_surrender" not in _actions(session, encounter)


def test_captives_are_a_fact_the_gm_keeps(engine) -> None:
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.gm_memory import ruled_since_last_scene

    with Session(engine) as session:
        cid = _seasoned(session)
        encounter = start_encounter(session, cid, ["bandit", "bandit"])
        _one_down(session, encounter)
        _demand(session, encounter, "success")
        ruled = ruled_since_last_scene(session, cid)
    assert any("surrendered to the party" in fact and "captive" in fact for fact in ruled)

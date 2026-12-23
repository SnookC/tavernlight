"""Foes still at large sometimes come back when time passes."""

from __future__ import annotations

from dndllm26.game.foes_at_large import foe_returns


def test_some_days_a_foe_comes_back_and_its_the_same_answer_all_day() -> None:
    foes = ("Captain Rusk (fled: Conflict with Captain Rusk)", "Wolf 1 and Wolf 2 (you fled)")
    results = {day: foe_returns(7, day, 1, foes) for day in range(1, 61)}
    back = [day for day, who in results.items() if who]
    assert 3 <= len(back) <= 25  # about one day in six
    assert all(results[day] == "Captain Rusk" for day in back)  # the newest grudge first
    assert foe_returns(7, back[0], 1, foes) == results[back[0]]


def test_longer_downtime_makes_a_return_likelier_and_no_foes_means_no_return() -> None:
    foes = ("Captain Rusk (fled: Conflict with Captain Rusk)",)
    one = sum(bool(foe_returns(3, day, 1, foes)) for day in range(1, 121))
    week = sum(bool(foe_returns(3, day, 7, foes)) for day in range(1, 121))
    assert week > one
    assert foe_returns(3, 5, 7, ()) == ""


def test_the_gm_is_told_when_a_foe_comes_back(engine) -> None:
    import json

    from sqlmodel import Session

    from dndllm26.db.models import Combatant, Encounter
    from dndllm26.game.campaigns import add_event, build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt
    from tests.game.test_gm_quests import _ready

    with Session(engine) as session:
        cid = _ready(session)
        encounter = Encounter(campaign_id=cid, name="Conflict with Captain Rusk", status="victory")
        session.add(encounter)
        session.flush()
        session.add(Combatant(encounter_id=encounter.id, name="Captain Rusk", side="enemy",
                              initiative=1, max_hp=10, current_hp=10, armor_class=12, defeated=True,
                              resources_json=json.dumps({"enemy_key": "bandit", "fled": True})))  # fmt: skip
        day = next(d for d in range(2, 200) if foe_returns(cid, d, 7, ("Captain Rusk (x)",)))
        add_event(session, cid, "clock", {"day": day - 7, "time": "morning"})
        add_event(
            session, cid, "downtime", {"activity": "work", "days": 7, "topic": "", "success": True}
        )
        add_event(session, cid, "clock", {"day": day, "time": "morning"})
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=10)
        _, story = build_dm_prompt(context, "I head out.", [])
    assert context.world.foe_returns == "Captain Rusk"
    assert "Captain Rusk comes looking for the party" in story

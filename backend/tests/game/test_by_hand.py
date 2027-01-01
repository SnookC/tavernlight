"""The whole party by hand: the player takes the companions' turns in a fight too."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    Campaign,
    Character,
    Combatant,
    DiceRoll,
    Encounter,
    PendingRoll,
)
from dndllm26.game import by_hand, one_life
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    run_opening_turns,
    start_encounter,
)
from dndllm26.game.dice import roll_formula


@pytest.fixture
def fight(engine):
    with Session(engine) as session:
        campaign = Campaign(title="Rain", setting="A town.", tone="quiet")
        session.add(campaign)
        session.commit()
        cid = campaign.id or 0
        for name, role, klass in (("Mira", "protagonist", "Rogue"), ("Odo", "companion", "Cleric"), ("Sable", "companion", "Wizard")):  # fmt: skip
            session.add(Character(campaign_id=cid, name=name, role=role, ancestry="Human", character_class=klass, level=3, max_hp=300, current_hp=300))  # fmt: skip
        session.commit()
        by_hand.choose(session, cid, True)
        yield session, cid


def begin(session: Session, cid: int, order: list[str], foe_hp: int = 900) -> Encounter:
    """A fight in just this order."""
    with patch(
        "dndllm26.game.combat.run_opening_turns", return_value=[]
    ):  # not before they stand in order
        start_encounter(session, cid, ("goblin",), ("Snag",), [])
    encounter = session.exec(select(Encounter).where(Encounter.status == "active")).one()
    for one in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all():
        one.initiative = 20 - order.index(one.name)
        if one.side == "enemy":
            one.max_hp = one.current_hp = foe_hp
        session.add(one)
    session.commit()
    run_opening_turns(session, encounter)
    session.commit()
    return encounter


def rolled(session: Session, pending: PendingRoll) -> list[str]:
    result = roll_formula(pending.formula)
    roll = DiceRoll(
        campaign_id=pending.campaign_id, pending_roll_id=pending.id, formula=pending.formula, rolls_json=json.dumps(list(result.rolls)),
        modifier=0, total=result.total, dc=pending.dc, reason=pending.reason,
        outcome="success" if result.total >= (pending.dc or 0) else "failure",
    )  # fmt: skip
    pending.status = "resolved"
    session.add_all([roll, pending])
    session.flush()
    return apply_combat_roll(session, pending.id or 0, roll)


def turn(session: Session, cid: int) -> str:
    detail = encounter_detail(session, cid) or {}
    return next(
        (
            one["name"]
            for one in detail["combatants"]
            if one["id"] == detail["current_combatant_id"]
        ),
        "",
    )


def act(session: Session, cid: int, action: str, key: str, target: str = "") -> list[str]:
    detail = encounter_detail(session, cid) or {}
    target_id = next((one["id"] for one in detail["combatants"] if one["name"] == target), None)
    pending, _again = prepare_combat_action(
        session, campaign_id=cid, encounter_id=detail["id"], action_id=action, target_id=target_id,
        idempotency_key=key, destination_lane=None,
    )  # fmt: skip
    return rolled(session, pending)


def roles(session: Session) -> dict[str, str]:
    return {one.name: one.role for one in session.exec(select(Character)).all()}


def test_every_one_of_them_gets_a_turn_by_hand(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Mira", "Odo", "Snag", "Sable"])
    seen, rounds = [], []
    for number in range(7):
        seen.append(turn(session, cid))
        rounds.append((encounter_detail(session, cid) or {})["round_number"])
        act(session, cid, "dodge", f"k{number}")
    assert seen == ["Mira", "Odo", "Sable", "Mira", "Odo", "Sable", "Mira"]
    assert rounds == [1, 1, 1, 2, 2, 2, 3]


def test_whoever_was_quicker_than_the_hero_goes_first(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Sable", "Snag", "Mira", "Odo"])
    seen = []
    for number in range(4):
        seen.append((turn(session, cid), (encounter_detail(session, cid) or {})["round_number"]))
        act(session, cid, "dodge", f"k{number}")
    assert seen == [("Sable", 1), ("Mira", 1), ("Odo", 1), ("Sable", 1)]
    assert (turn(session, cid), (encounter_detail(session, cid) or {})["round_number"]) == (
        "Mira",
        2,
    )


def test_their_own_spells_are_at_hand(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Sable", "Mira", "Odo", "Snag"])
    ids = {str(one["id"]) for one in (encounter_detail(session, cid) or {})["legal_actions"]}
    assert "fire_bolt" in ids or "ray_of_frost" in ids
    act(session, cid, "dodge", "a")
    assert "cunning_hide" in {str(one["id"]) for one in (encounter_detail(session, cid) or {})["legal_actions"]}  # fmt: skip


def test_the_hero_is_the_hero_again_when_its_over(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Odo", "Mira", "Sable", "Snag"], foe_hp=1)
    assert roles(session) == {"Mira": "companion", "Odo": "protagonist", "Sable": "companion"}
    number = 0
    while (encounter_detail(session, cid) or {}).get("status") == "active" and number < 60:
        act(session, cid, "weapon_attack", f"k{number}", "Snag")
        number += 1
    assert roles(session) == {"Mira": "protagonist", "Odo": "companion", "Sable": "companion"}


def test_running_away_brings_the_hero_back_too(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Odo", "Mira", "Sable", "Snag"])
    for number in range(80):
        if (encounter_detail(session, cid) or {}).get("status") != "active":
            break
        act(session, cid, "flee", f"k{number}")
    assert roles(session)["Mira"] == "protagonist"


def test_the_others_fight_on_when_the_hero_is_down(fight) -> None:
    session, cid = fight
    encounter = begin(session, cid, ["Mira", "Odo", "Snag", "Sable"])
    mira = session.exec(select(Combatant).where(Combatant.name == "Mira")).one()
    act(session, cid, "dodge", "a")
    mira.current_hp, mira.death_successes = 0, 3  # stable, and out cold
    session.add(mira)
    session.commit()
    act(session, cid, "dodge", "b")
    assert turn(session, cid) == "Sable"
    act(session, cid, "dodge", "c")
    session.refresh(encounter)
    assert (turn(session, cid), encounter.status, encounter.round_number) == ("Odo", "active", 2)


def test_who_is_dying_rolls_for_their_life(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Mira", "Odo", "Sable", "Snag"])
    act(session, cid, "dodge", "a")
    mira = session.exec(select(Combatant).where(Combatant.name == "Mira")).one()
    mira.current_hp = 0
    session.add(mira)
    session.commit()
    act(session, cid, "dodge", "b")
    act(session, cid, "dodge", "c")
    detail = encounter_detail(session, cid) or {}
    assert turn(session, cid) == "Mira"
    assert [one["id"] for one in detail["legal_actions"]] == ["death_save"]


def test_nobody_gets_a_turn_while_they_sleep(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Mira", "Odo", "Sable", "Snag"])
    odo = session.exec(select(Combatant).where(Combatant.name == "Odo")).one()
    odo.conditions_json = json.dumps(["sleeping"])
    session.add(odo)
    session.commit()
    events = act(session, cid, "dodge", "a")
    assert turn(session, cid) == "Sable"
    assert any("Odo sleeps on" in line for line in events)


def test_a_bonus_action_is_ready_again_in_their_next_turn_only(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Mira", "Odo", "Sable", "Snag"])
    act(session, cid, "cunning_hide", "a")
    assert turn(session, cid) == "Mira"  # it was only a bonus action
    act(session, cid, "dodge", "b")
    assert turn(session, cid) == "Odo"
    mira = session.exec(select(Combatant).where(Combatant.name == "Mira")).one()
    assert "dodging" in json.loads(mira.conditions_json)
    act(session, cid, "dodge", "c")
    act(session, cid, "dodge", "d")
    session.refresh(mira)
    assert turn(session, cid) == "Mira"
    assert "dodging" not in json.loads(mira.conditions_json)
    assert "bonus_used" not in json.loads(mira.resources_json)


def test_by_themselves_again_from_the_next_turn(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Mira", "Odo", "Sable", "Snag"])
    act(session, cid, "dodge", "a")
    assert turn(session, cid) == "Odo"
    by_hand.choose(session, cid, False)
    act(session, cid, "dodge", "b")
    assert turn(session, cid) == "Mira"
    act(session, cid, "dodge", "c")
    assert turn(session, cid) == "Mira"


def test_the_fight_says_whose_turn_it_is(fight) -> None:
    session, cid = fight
    begin(session, cid, ["Odo", "Mira", "Sable", "Snag"])
    detail = encounter_detail(session, cid) or {}
    assert detail["by_hand"] == {"on": True, "can": True, "hero": "Mira", "playing": "Odo"}


def test_someone_alone_has_nobody_to_play(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Rain", setting="A town.", tone="quiet")
        session.add(campaign)
        session.commit()
        cid = campaign.id or 0
        session.add(Character(campaign_id=cid, name="Mira", role="protagonist", ancestry="Human", character_class="Rogue", level=3, max_hp=20, current_hp=20))  # fmt: skip
        session.commit()
        begin(session, cid, ["Mira", "Snag"])
        assert (encounter_detail(session, cid) or {})["by_hand"]["can"] is False


def test_nobody_becomes_the_hero_for_good_in_a_fight(fight) -> None:
    from dndllm26.game.lead import take_over

    session, cid = fight
    begin(session, cid, ["Odo", "Mira", "Sable", "Snag"])
    with pytest.raises(ConflictError, match="fight"):
        take_over(session, cid, session.exec(select(Character).where(Character.name == "Mira")).one().id or 0)  # fmt: skip
    assert one_life.vowed(session, cid) is False

"""After a fight: rounds, who did how much damage, critical hits and what was found."""

from __future__ import annotations

from dndllm26.game.combat import summarise_fight


def test_the_summary_counts_party_damage_crits_and_loot() -> None:
    events = [
        "Kael hits Orc 1 for 13 damage.",
        "Critical hit!",
        "Kael hits Orc 1 for 20 damage.",
        "Orc 2 hits Kael for 9 damage.",
        "Wren hits Orc 2 with Sacred Flame for 7 damage.",
        "Wren uses Fire Bolt for 5 damage.",
        "Kael hits Gargoyle for 10 damage; the wolf form takes 4 and 6 gets through.",
        "You search the fallen and find 12 sp, healing potion.",
    ]
    summary = summarise_fight(events, party=["Kael", "Wren"], rounds=3)
    assert summary == {
        "rounds": 3,
        "damage": [{"name": "Kael", "dealt": 43}, {"name": "Wren", "dealt": 12}],
        "crits": 1,
        "found": ["12 sp", "healing potion"],
    }


def test_an_empty_fight_has_an_empty_summary() -> None:
    assert summarise_fight([], party=["Kael"], rounds=1) == {
        "rounds": 1,
        "damage": [],
        "crits": 0,
        "found": [],
    }


def test_a_finished_fight_carries_its_summary(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.db.models import Combatant, DiceRoll
    from dndllm26.game.combat import apply_combat_roll, encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        assert encounter_detail(session, encounter.campaign_id).get("summary") is None
        foe = next(
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        )
        foe.current_hp = 1
        session.add(foe)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="fin",
            action_id="weapon_attack",
            target_id=foe.id,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json=json.dumps([15]),
            modifier=0,
            total=25,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        apply_combat_roll(session, pending.id, roll)
        detail = encounter_detail(session, encounter.campaign_id)
        assert detail["status"] == "victory"
        summary = detail["summary"]
        assert summary["damage"][0]["name"] == "Hero" and summary["damage"][0]["dealt"] >= 1
        assert summary["rounds"] >= 1


def test_the_whole_fight_log_is_available(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import _record_combat_events, encounter_detail, start_encounter
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        encounter = start_encounter(session, campaign_id, ["bandit"])
        for round_number in range(1, 6):
            _record_combat_events(
                session,
                campaign_id,
                encounter.id,
                [f"Round {round_number}: Ash swings.", "Bandit ducks."],
            )
        session.commit()
        detail = encounter_detail(session, campaign_id)
        # Foes who win initiative may already have acted when the fight began.
        assert detail["log"][-10] == "Round 1: Ash swings."
        assert detail["log"][-1] == "Bandit ducks."
        assert len(detail["log"]) >= 10
        assert len(detail["recent_events"]) <= 6


def test_spells_cast_for_damage_count_toward_what_a_hero_dealt() -> None:
    from dndllm26.game.combat import summarise_fight

    summary = summarise_fight(
        ["Brin casts Scorching Ray at Ogre for 14 damage.", "Brin casts Fireball for 20 damage.",
         "Brin casts Bless over the party."],
        party=["Brin"], rounds=2,
    )  # fmt: skip
    assert summary["damage"] == [{"name": "Brin", "dealt": 34}]

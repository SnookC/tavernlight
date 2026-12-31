"""Enemies are people too: when half their side falls, the rest may break and run."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Hero
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.catalog import ABILITIES, build_hero_sheet
from dndllm26.game.combat import check_morale, start_encounter


@pytest.fixture(autouse=True)
def nobody_strikes_at_their_backs(monkeypatch):
    """A parting blow kills a runner now and then: test_feat_acts.py is about that."""
    monkeypatch.setattr("dndllm26.game.combat.parting_shots", lambda *_: [])


class Die:
    def __init__(self, value: int) -> None:
        self.value = value
        self.rolled = 0

    def randint(self, _low: int, _high: int) -> int:
        self.rolled += 1
        return self.value


def _fight(session: Session, enemies: list[str]):
    sheet = build_hero_sheet("Human", "Fighter")
    hero = Hero(
        name="Borin",
        ancestry="Human",
        character_class="Fighter",
        backstory="A guard.",
        **{a: sheet[a] for a in ABILITIES},
        max_hp=60,
        armor_class=18,
        speed=30,
    )
    session.add(hero)
    session.flush()
    campaign = create_campaign(
        session,
        title="Morale",
        setting="A road",
        tone="grim",
        protagonist_id=hero.id,
        companion_ids=[],
        lore_document_ids=[],
    )
    hero_sheet = session.exec(select(Character).where(Character.campaign_id == campaign.id)).one()
    hero_sheet.level = 3  # room in the threat budget for two foes
    session.add(hero_sheet)
    session.flush()
    encounter = start_encounter(session, campaign.id, enemies)
    foes = list(
        session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).all()
    )
    return encounter, foes


def _down(session: Session, *foes: Combatant) -> None:
    for foe in foes:
        foe.defeated, foe.current_hp = True, 0
        session.add(foe)
    session.flush()


def test_when_half_the_bandits_fall_a_failed_nerve_sends_the_rest_running(engine) -> None:
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        assert len(foes) == 2
        _down(session, foes[0])
        events: list[str] = []
        assert check_morale(session, encounter, events, dice=Die(4)) is True
        assert encounter.status == "victory"
        assert any("breaks and flees" in event for event in events)  # one bandit left
        session.refresh(foes[1])
        assert foes[1].defeated and json.loads(foes[1].resources_json)["fled"] is True


def test_steady_nerves_hold_and_morale_is_only_tested_once(engine) -> None:
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        assert len(foes) == 2
        _down(session, foes[0])
        die = Die(15)
        assert check_morale(session, encounter, [], dice=die) is False
        assert encounter.status == "active"
        assert check_morale(session, encounter, [], dice=Die(1)) is False
        assert die.rolled == 1


def test_no_test_before_half_have_fallen_and_never_for_the_mindless_dead(engine) -> None:
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        die = Die(1)
        assert check_morale(session, encounter, [], dice=die) is False
        assert die.rolled == 0
    with Session(engine) as session:
        encounter, foes = _fight(session, ["skeleton", "skeleton"])
        assert len(foes) == 2
        _down(session, foes[0])
        die = Die(1)
        assert check_morale(session, encounter, [], dice=die) is False
        assert die.rolled == 0 and encounter.status == "active"


def test_a_lone_enemy_fights_on(engine) -> None:
    with Session(engine) as session:
        encounter, foes = _fight(session, ["ogre"])
        die = Die(1)
        assert check_morale(session, encounter, [], dice=die) is False
        assert die.rolled == 0


def test_dropping_half_of_them_in_a_real_turn_can_end_the_fight(engine, monkeypatch) -> None:
    import dndllm26.game.combat as combat_module
    from dndllm26.db.models import DiceRoll
    from dndllm26.game.combat import apply_combat_roll, prepare_combat_action

    monkeypatch.setattr(combat_module, "MORALE_DC", 21)  # their nerve always fails
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        assert len(foes) == 2
        foes[0].current_hp = 1
        session.add(foes[0])
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="k1",
            action_id="weapon_attack",
            target_id=foes[0].id,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[20]",
            modifier=5,
            total=25,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        session.refresh(encounter)
        assert encounter.status == "victory"
        assert any("flee" in event or "surrender" in event for event in events)


def test_beaten_people_sometimes_surrender_instead_of_running(engine) -> None:
    class Rolls:
        def __init__(self, *values: int) -> None:
            self.values = list(values)

        def randint(self, _low: int, _high: int) -> int:
            return self.values.pop(0)

    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        _down(session, foes[0])
        events: list[str] = []
        assert check_morale(session, encounter, events, dice=Rolls(4, 2)) is True  # nerve 4, d6 2
        assert any("surrender" in event for event in events)
        session.refresh(foes[1])
        resources = json.loads(foes[1].resources_json)
        assert resources.get("surrendered") is True and not resources.get("fled")


def test_beasts_never_surrender(engine) -> None:
    class Rolls:
        def __init__(self, *values: int) -> None:
            self.values = list(values)

        def randint(self, _low: int, _high: int) -> int:
            return self.values.pop(0)

    with Session(engine) as session:
        encounter, foes = _fight(session, ["wolf", "wolf"])
        assert len(foes) == 2
        _down(session, foes[0])
        events: list[str] = []
        assert check_morale(session, encounter, events, dice=Rolls(4, 1)) is True
        assert any("breaks and flees" in event for event in events)  # one wolf left


def test_a_lone_survivor_surrenders_in_the_singular() -> None:
    from dndllm26.game.combat import morale_line

    assert morale_line(["Priest"], surrender=True).endswith(
        "Priest throws down its weapon and surrenders."
    )
    assert morale_line(["Bandit 1", "Bandit 2"], surrender=True).endswith(
        "Bandit 1 and Bandit 2 throw down their weapons and surrender."
    )
    assert morale_line(["Wolf"], surrender=False).endswith("Wolf breaks and flees.")
    assert morale_line(["Orc 1", "Orc 2", "Orc 3"], surrender=False).endswith(
        "Orc 1, Orc 2 and Orc 3 break and flee."
    )

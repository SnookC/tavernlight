"""Sneaking up on foes catches them off guard (2024: they roll initiative low and you start\nunseen); casters of level 5 can counter a mage's fireball."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll, PendingRoll
from dndllm26.game.catalog import normalise_resources
from dndllm26.game.combat import counterspell, start_encounter
from tests.game.party import make_party, protagonist


def _roll(session, campaign_id: int, skill: str, outcome: str) -> None:
    pending = PendingRoll(
        campaign_id=campaign_id,
        action_text="I sneak up on them.",
        formula="1d20+5",
        ability="Dexterity",
        skill=skill,
        dc=12,
        reason=f"{skill} check",
        status="resolved",
    )
    session.add(pending)
    session.flush()
    session.add(
        DiceRoll(
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            formula="1d20+5",
            rolls_json="[15]",
            modifier=5,
            total=20,
            dc=12,
            outcome=outcome,
            reason=f"{skill} check",
        )
    )
    session.commit()


def _foes(session, encounter):
    return [
        c
        for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        if c.side == "enemy"
    ]


def test_a_successful_sneak_catches_foes_off_guard(engine, monkeypatch) -> None:
    from dndllm26.game import combat
    from tests.game.test_ambush import Rolls

    monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(20, 1, 1))  # the hero acts first
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        _roll(session, campaign_id, "Stealth", "success")
        encounter = start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert all("surprised" in json.loads(f.conditions_json) for f in _foes(session, encounter))


def test_a_failed_or_old_sneak_does_not(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        _roll(session, campaign_id, "Stealth", "failure")
        encounter = start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert not any(
            "surprised" in json.loads(f.conditions_json) for f in _foes(session, encounter)
        )
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        _roll(session, campaign_id, "Stealth", "success")
        _roll(session, campaign_id, "Persuasion", "success")  # something else happened since
        encounter = start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert not any(
            "surprised" in json.loads(f.conditions_json) for f in _foes(session, encounter)
        )


def test_surprised_foes_still_act_but_the_sneaks_start_hidden(engine) -> None:
    """2024 rules: surprise means a low initiative, not a lost turn; whoever sneaked up starts
    the fight unseen (advantage on the first attack)."""
    from dndllm26.game.combat import _run_automatic_turns

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        _roll(session, campaign_id, "Stealth", "success")
        encounter = start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        heroes = [
            c
            for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id))
            if c.side == "party"
        ]
        assert all("hidden" in json.loads(h.conditions_json) for h in heroes)
        events: list[str] = []
        _run_automatic_turns(session, encounter, events)
        assert not any("caught off guard and loses" in e for e in events)
        assert not any(
            "surprised" in json.loads(f.conditions_json) for f in _foes(session, encounter)
        )


def test_surprise_is_disadvantage_on_initiative() -> None:
    from dndllm26.game.combat import foe_initiative

    class Rolls:
        def __init__(self, *values: int) -> None:
            self.values = list(values)

        def randint(self, _low: int, _high: int) -> int:
            return self.values.pop(0)

    assert foe_initiative(Rolls(15, 4), surprised=True) == 6  # lower of 15 and 4, +2
    assert foe_initiative(Rolls(15, 4), surprised=False) == 17


def test_a_level_five_wizard_counters_the_fireball_with_a_third_level_slot(
    engine, monkeypatch
) -> None:
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "foe_save_bonus", lambda *_a: -30)  # the mage fails its save
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Wizard", 5
        session.add(hero)
        session.commit()
        wizard = Combatant(
            encounter_id=1,
            character_id=hero.id,
            name=hero.name,
            side="party",
            initiative=1,
            max_hp=30,
            current_hp=30,
            armor_class=12,
            resources_json=json.dumps(normalise_resources("Wizard", 5, {})),
        )
        events: list[str] = []
        mage = Combatant(encounter_id=1, name="Mage", side="enemy", max_hp=40, current_hp=40,
                         armor_class=15, resources_json='{"enemy_key": "mage"}')  # fmt: skip
        assert counterspell(session, [wizard], events, mage, set()) is True
        assert json.loads(wizard.resources_json)["spell_slots"]["3"] == 1
        assert any("Counterspell" in e for e in events)
        spent = json.loads(wizard.resources_json)
        spent["spell_slots"]["3"] = 0
        wizard.resources_json = json.dumps(spent)
        assert counterspell(session, [wizard], [], mage, set()) is False
        hero.level = 4
        session.add(hero)
        session.commit()
        fresh = Combatant(
            encounter_id=1,
            character_id=hero.id,
            name=hero.name,
            side="party",
            initiative=1,
            max_hp=30,
            current_hp=30,
            armor_class=12,
            resources_json=json.dumps(normalise_resources("Wizard", 5, {})),
        )
        assert counterspell(session, [fresh], [], mage, set()) is False  # level 4 is too soon


def test_a_sneak_long_ago_does_not_surprise_anyone(engine) -> None:
    from dndllm26.db.models import Turn

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        _roll(session, campaign_id, "Stealth", "success")
        for text in ("I walk to the market.", "I buy bread."):
            session.add(Turn(campaign_id=campaign_id, speaker="Player", content=text))
        session.commit()
        encounter = start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert not any(
            "surprised" in json.loads(f.conditions_json) for f in _foes(session, encounter)
        )

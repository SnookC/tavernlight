"""Companions fight like their class: barbarians rage, fighters catch their breath, clerics bless,
paladins smite big foes, and casters open on a crowd with their biggest area spell."""

from __future__ import annotations

import pytest

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.catalog import normalise_resources
from dndllm26.game.combat import companion_tactics, paladin_smite, start_encounter
from tests.game.party import make_party


@pytest.fixture(autouse=True)
def _hero_goes_first(monkeypatch) -> None:
    """These look at a companion's first turn, so nobody acts before the hero."""
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "hero_initiative", lambda *a, **k: 99)


class Fours:
    def randint(self, _low: int, high: int) -> int:
        return min(4, high)


def _party_with(session, klass: str, level: int, foes=("bandit",)):
    campaign_id = make_party(session, companions=1)
    ally = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role != "protagonist"
        )
    ).one()
    ally.character_class, ally.level = klass, level
    ally.max_hp = ally.current_hp = 40
    ally.resources_json = json.dumps(normalise_resources(klass, level, {}))
    for member in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all():
        member.level = level
        session.add(member)
    session.add(ally)
    session.commit()
    encounter = start_encounter(session, campaign_id, list(foes))
    session.commit()
    fighters = session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    me = next(c for c in fighters if c.character_id == ally.id)
    return encounter, me, fighters


def test_a_barbarian_companion_rages_and_still_attacks(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Barbarian", 3)
        events: list[str] = []
        used_turn = companion_tactics(session, encounter, me, fighters, events)
        assert used_turn is False  # raging is a bonus action: the attack still comes
        assert "raging" in json.loads(me.conditions_json)
        assert json.loads(me.resources_json)["class_uses"]["rage"] == 2  # 3 rages at level 3
        assert any("rage" in e.casefold() for e in events)


def test_a_hurt_fighter_companion_catches_a_second_wind(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Fighter", 3)
        me.current_hp = 10
        events: list[str] = []
        assert companion_tactics(session, encounter, me, fighters, events) is False
        assert me.current_hp > 10
        assert any("Second Wind" in e for e in events)


def test_a_cleric_companion_blesses_the_party_in_round_one(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Cleric", 3)
        events: list[str] = []
        assert companion_tactics(session, encounter, me, fighters, events) is True
        party = [c for c in fighters if c.side == "party"]
        assert all("blessed" in json.loads(c.conditions_json) for c in party)
        assert json.loads(me.resources_json)["concentrating"]["label"] == "Bless"
        # Not again while it holds: a cantrip instead.
        slots = json.loads(me.resources_json)["spell_slots"]
        companion_tactics(session, encounter, me, fighters, [])
        assert json.loads(me.resources_json)["spell_slots"] == slots


def test_a_wizard_companion_opens_on_a_crowd_with_fireball(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(
            session, "Wizard", 5, foes=("goblin", "goblin", "goblin")
        )
        events: list[str] = []
        assert companion_tactics(session, encounter, me, fighters, events) is True
        assert any("Fireball" in e for e in events)
        assert json.loads(me.resources_json)["spell_slots"]["3"] == 1
        # Once a fight is enough: cantrips from here on.
        companion_tactics(session, encounter, me, fighters, [])
        assert json.loads(me.resources_json)["spell_slots"]["3"] == 1


def test_paladins_smite_only_big_foes() -> None:
    paladin = Combatant(
        encounter_id=1,
        name="Sir Bram",
        side="party",
        initiative=1,
        max_hp=40,
        current_hp=40,
        armor_class=18,
        resources_json=json.dumps({"spell_slots": {"1": 2}}),
    )
    ogre = Combatant(
        encounter_id=1,
        name="Ogre",
        side="enemy",
        initiative=1,
        max_hp=59,
        current_hp=59,
        armor_class=11,
    )
    rat = Combatant(
        encounter_id=1,
        name="Rat",
        side="enemy",
        initiative=1,
        max_hp=7,
        current_hp=7,
        armor_class=12,
    )
    events: list[str] = []
    assert paladin_smite("Paladin", paladin, ogre, events, dice=Fours()) == 8  # 2d8 at all 4s
    assert json.loads(paladin.resources_json)["spell_slots"]["1"] == 1
    assert paladin_smite("Paladin", paladin, rat, [], dice=Fours()) == 0
    assert paladin_smite("Fighter", paladin, ogre, [], dice=Fours()) == 0


def _big_foe(fighters) -> Combatant:
    foe = next(c for c in fighters if c.side == "enemy")
    foe.max_hp = foe.current_hp = 60
    foe.armor_class = 5
    return foe


def test_a_wizard_companion_spends_a_slot_on_a_big_foe_once_a_fight(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Wizard", 5)
        foe = _big_foe(fighters)
        events: list[str] = []
        assert companion_tactics(session, encounter, me, fighters, events) is True
        # A spell attack can still miss (a natural 1); either way the slot is spent.
        assert foe.current_hp < 60 or any("misses" in e for e in events), events
        slots = json.loads(me.resources_json)["spell_slots"]
        assert sum(slots.values()) == 4 + 3 + 2 - 1
        companion_tactics(session, encounter, me, fighters, [])
        assert json.loads(me.resources_json)["spell_slots"] == slots


def test_small_foes_get_cantrips_and_low_casters_use_what_they_have(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Wizard", 5)
        companion_tactics(session, encounter, me, fighters, [])  # a bandit isn't worth a slot
        assert sum(json.loads(me.resources_json)["spell_slots"].values()) == 4 + 3 + 2
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Cleric", 1)
        _big_foe(fighters)
        events: list[str] = []
        companion_tactics(session, encounter, me, fighters, events)  # Bless first
        encounter.round_number = 2
        assert companion_tactics(session, encounter, me, fighters, events) in {True, False}
        assert not any("None" in e for e in events)


def test_a_companion_told_to_hold_magic_spends_no_slot_on_a_big_foe(engine) -> None:
    with Session(engine) as session:
        encounter, me, fighters = _party_with(session, "Sorcerer", 5)
        _big_foe(fighters)
        ally = session.get(Character, me.character_id)
        resources = json.loads(ally.resources_json)
        resources["orders"] = "hold_magic"
        ally.resources_json = json.dumps(resources)
        session.add(ally)
        session.commit()
        companion_tactics(session, encounter, me, fighters, [])
        assert sum(json.loads(me.resources_json)["spell_slots"].values()) == 4 + 3 + 2

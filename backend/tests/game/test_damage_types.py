"""Damage types by the book: immune takes nothing, resistant half, vulnerable double."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.catalog import COMBAT_ACTIONS
from dndllm26.game.path_moves import STRIKES
from dndllm26.game.spells import SPELLS, again_action
from dndllm26.game.damage_types import ACTION_TYPES, blow_types, temper, weapon_type
from dndllm26.game.weapons import WEAPON_DICE
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_every_damaging_spell_has_a_type() -> None:
    weapons = {"weapon_attack", "offhand_attack", "reckless_attack", "sneak_attack",
               "cunning_trip", "cunning_withdraw", "cunning_poison", *STRIKES}  # fmt: skip
    weapons |= {key for key, spell in SPELLS.items() if spell.does == "smite"}
    for key, action in COMBAT_ACTIONS.items():
        if action.get("kind") in {"attack", "auto_damage", "area_damage"} and key not in weapons:
            assert (again_action(key) or key) in ACTION_TYPES, key


def test_weapons_have_their_types() -> None:
    assert weapon_type("mace") == "bludgeoning" and weapon_type("longsword") == "slashing"
    assert weapon_type("rapier") == "piercing" and weapon_type("") == "bludgeoning"
    assert all(weapon_type(name) for name in WEAPON_DICE)


@pytest.mark.parametrize(
    ("key", "types", "through", "verdict"),
    [
        ("fire_elemental", ("fire",), 0, "immune"),
        ("fire_elemental", ("cold",), 20, ""),
        ("shambling_mound", ("fire",), 10, "resists"),
        ("skeleton", ("bludgeoning",), 40, "vulnerable"),
        ("mummy", ("fire",), 40, "vulnerable"),
        ("fire_elemental", ("fire", "bludgeoning"), 10, "resists"),
        ("orc", ("fire",), 20, ""),
        ("orc", (), 20, ""),
    ],
)
def test_what_gets_through(key, types, through, verdict) -> None:
    assert temper(key, 20, types) == (through, verdict)


def test_the_weapon_in_hand_decides() -> None:
    hero = Character(name="A", ancestry="Human", character_class="Fighter",
                     inventory_json=json.dumps(["mace", "longsword"]))  # fmt: skip
    assert blow_types("weapon_attack", hero) == ("bludgeoning",)
    assert blow_types("weapon_attack", hero, beast=True) == ("piercing",)
    assert blow_types("fire_bolt", hero) == ("fire",)


def _foe_as(session, encounter, key: str) -> Combatant:
    foe = session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "enemy")
    ).first()
    foe.resources_json = json.dumps({"enemy_key": key})
    foe.name, foe.max_hp, foe.current_hp = key.title(), 400, 400
    session.add(foe)
    session.commit()
    return foe


def _cast(engine, monkeypatch, spell: str, klass: str, level: int, key: str):
    from dndllm26.game import spell_effects

    monkeypatch.setattr(spell_effects, "_foe_save_roll", lambda *a, **k: -99)
    with Session(engine) as session:
        encounter, _hero = _fight(session, klass, level=level)
        foe = _foe_as(session, encounter, key)
        events = _act(session, encounter, spell, f"{spell}-{key}", target_id=foe.id, total=40)
        session.refresh(foe)
        return 400 - foe.current_hp, events


def test_fireball_does_nothing_to_living_fire(engine, monkeypatch) -> None:
    dealt, events = _cast(engine, monkeypatch, "fireball", "Wizard", 5, "fire_elemental")
    assert dealt == 0
    assert any("immune to fire" in e for e in events), events


def test_fireball_burns_a_mummy_twice_over(engine, monkeypatch) -> None:
    plain, _ = _cast(engine, monkeypatch, "fireball", "Wizard", 5, "orc")
    mummy, events = _cast(engine, monkeypatch, "fireball", "Wizard", 5, "mummy")
    assert mummy == plain * 2 and any("vulnerable to fire" in e for e in events), events


def test_a_mace_shatters_bone(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _fight(session, "Fighter", level=1)
        character = session.exec(select(Character).where(Character.name == hero.name)).first()
        character.inventory_json = json.dumps(["mace"])
        session.add(character)
        foe = _foe_as(session, encounter, "skeleton")
        events = _act(session, encounter, "weapon_attack", "bone", target_id=foe.id, total=25)
    assert any("vulnerable to bludgeoning" in e for e in events), events


def test_studying_a_foe_tells_you_what_hurts_it() -> None:
    from dndllm26.game.combat import foe_notes

    notes = foe_notes(
        Combatant(
            encounter_id=1,
            name="M",
            side="enemy",
            initiative=1,
            max_hp=9,
            current_hp=9,
            resources_json=json.dumps({"enemy_key": "mummy"}),
        )  # fmt: skip
    )
    assert "Weak to fire" in notes and "Immune to necrotic and poison" in notes

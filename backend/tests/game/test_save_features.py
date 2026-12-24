"""Saving throws follow the rules: Dex save proficiency, Evasion, Danger Sense, Aura of Protection."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import _con_save, dragon_breath, start_encounter
from dndllm26.game.saves import aura_bonus, dex_save_profile
from tests.game.party import make_party


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _hero(klass: str, level: int, **scores: int) -> Character:
    base = {"strength": 10, "dexterity": 14, "constitution": 12, "intelligence": 10,
            "wisdom": 10, "charisma": 10, **scores}  # fmt: skip
    return Character(campaign_id=1, name=klass, ancestry="Human", character_class=klass,
                     level=level, current_hp=20, max_hp=20, **base)  # fmt: skip


def _target(profile: dict, dex: int = 2) -> Combatant:
    return Combatant(
        encounter_id=1, name="Hero", side="party", initiative=1, max_hp=60, current_hp=60,
        armor_class=14, lane="front", dexterity_modifier=dex,
        resources_json=json.dumps({"dex_save": profile}),
    )  # fmt: skip


def _dragon() -> Combatant:
    return Combatant(
        encounter_id=1, name="Dragon", side="enemy", initiative=1, max_hp=150, current_hp=150,
        armor_class=18, resources_json=json.dumps({"enemy_key": "young_dragon"}),
    )  # fmt: skip


def test_dex_save_profiles_follow_class_and_level() -> None:
    assert dex_save_profile(_hero("Fighter", 5), aura=0) == {
        "bonus": 2,
        "evasion": False,
        "advantage": False,
        "reroll": False,
    }
    assert dex_save_profile(_hero("Rogue", 3), aura=0)["bonus"] == 2 + 2  # proficient
    assert dex_save_profile(_hero("Rogue", 7), aura=0)["evasion"] is True
    assert dex_save_profile(_hero("Monk", 6), aura=0)["evasion"] is False
    assert dex_save_profile(_hero("Barbarian", 2), aura=0)["advantage"] is True
    assert dex_save_profile(_hero("Fighter", 5), aura=3)["bonus"] == 5


def test_a_paladins_aura_needs_level_six_and_a_conscious_paladin() -> None:
    assert aura_bonus([_hero("Paladin", 6, charisma=16), _hero("Rogue", 6)]) == 3
    assert aura_bonus([_hero("Paladin", 5, charisma=16)]) == 0
    downed = _hero("Paladin", 8, charisma=8)
    assert aura_bonus([downed]) == 1  # at least +1
    downed.current_hp = 0
    assert aura_bonus([downed]) == 0


def test_evasion_takes_nothing_on_a_save_and_half_on_a_failure() -> None:
    # 16d6 at 3s = 48 damage, DC 17
    saved, failed = (
        _target({"bonus": 5, "evasion": True, "advantage": False}),
        _target({"bonus": 5, "evasion": True, "advantage": False}),
    )
    events: list[str] = []
    dragon_breath(_dragon(), [saved, failed], events, dice=Rolls(12, 2, *[3] * 16))
    assert saved.current_hp == 60 and failed.current_hp == 60 - 24


def test_danger_sense_rolls_twice_and_keeps_the_better() -> None:
    hero = _target({"bonus": 2, "evasion": False, "advantage": True})
    dragon_breath(_dragon(), [hero], [], dice=Rolls(3, 15, *[3] * 16))
    assert hero.current_hp == 60 - 24  # 15 + 2 = 17 saves: half


def test_the_aura_helps_con_saves_and_fights_store_the_profile(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        party = session.exec(select(Character).where(Character.campaign_id == cid)).all()
        ally = next(c for c in party if c.role != "protagonist")
        hero = next(c for c in party if c.role == "protagonist")
        ally.character_class, ally.level, ally.charisma = "Paladin", 6, 16
        session.add(ally)
        session.commit()
        encounter = start_encounter(session, cid, ["bandit"])
        me = next(
            c
            for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id))
            if c.character_id == hero.id
        )
        profile = json.loads(me.resources_json)["dex_save"]
        assert profile["bonus"] == me.dexterity_modifier + 3
        from dndllm26.game.catalog import ability_modifier, proficiency_bonus

        expected = ability_modifier(hero.constitution) + proficiency_bonus(hero.level) + 3
        assert _con_save(session, me) == expected  # a Fighter is proficient in Con saves


def test_the_gm_hears_of_these_features() -> None:
    from dndllm26.game.spellcasting import feature_summary

    assert "Aura of Protection (+3" in feature_summary(_hero("Paladin", 6, charisma=16))
    assert "Evasion" in feature_summary(_hero("Rogue", 7))
    assert "Danger Sense" in feature_summary(_hero("Barbarian", 2))

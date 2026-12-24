"""Weapon masteries: martial heroes get a little extra from the weapon they fight with."""

from __future__ import annotations

import json

from dndllm26.db.models import Character, Combatant
from dndllm26.game.masteries import MASTERIES, mastery_on_hit, mastery_on_miss, weapon_mastery


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _hero(klass: str, pack: list[str]) -> Character:
    return Character(
        campaign_id=1, name="Hero", ancestry="Human", character_class=klass, level=3,
        inventory_json=json.dumps(pack),
    )  # fmt: skip


def _foe(name: str, hp: int = 30, lane: str = "front", ac: int = 12, key: str = "orc") -> Combatant:
    return Combatant(
        encounter_id=1, name=name, side="enemy", initiative=1, max_hp=hp, current_hp=hp,
        armor_class=ac, lane=lane, resources_json=json.dumps({"enemy_key": key}),
    )  # fmt: skip


def _conds(item: Combatant) -> list[str]:
    return json.loads(item.conditions_json or "[]")


def test_martial_classes_get_the_mastery_of_their_first_weapon() -> None:
    assert weapon_mastery(_hero("Fighter", ["longsword", "shield"])) == ("longsword", "sap")
    assert weapon_mastery(_hero("Barbarian", ["greataxe", "handaxe (2)"])) == ("greataxe", "cleave")
    assert weapon_mastery(_hero("Ranger", ["longbow", "shortsword"])) == ("longbow", "slow")
    assert weapon_mastery(_hero("Rogue", ["+1 rapier"])) == ("rapier", "vex")
    assert weapon_mastery(_hero("Fighter", ["light crossbow"])) == ("light crossbow", "slow")
    assert weapon_mastery(_hero("Wizard", ["quarterstaff"])) is None  # casters don't train it
    assert weapon_mastery(_hero("Fighter", ["rope"])) is None
    assert {"sap", "vex", "topple", "push", "graze", "cleave", "slow", "nick"} == set(
        MASTERIES.values()
    )


def test_sap_and_push_leave_the_foe_reeling() -> None:
    foe = _foe("Orc")
    events: list[str] = []
    mastery_on_hit(
        "sap", _foe("Hero"), foe, [foe], events, save_dc=13, attack_bonus=5, weapon_dice="1d8"
    )
    assert "sapped" in _conds(foe) and events


def test_vex_sets_up_the_next_attack() -> None:
    hero = Combatant(
        encounter_id=1,
        name="Hero",
        side="party",
        initiative=1,
        max_hp=20,
        current_hp=20,
        armor_class=15,
    )
    foe = _foe("Orc")
    mastery_on_hit("vex", hero, foe, [foe], [], save_dc=13, attack_bonus=5, weapon_dice="1d6")
    assert "vexing" in _conds(hero)


def test_topple_knocks_a_foe_prone_unless_it_saves() -> None:
    foe, sturdy = _foe("Orc"), _foe("Ogre")
    mastery_on_hit(
        "topple",
        _foe("H"),
        foe,
        [foe],
        [],
        save_dc=13,
        attack_bonus=5,
        weapon_dice="1d8",
        dice=Rolls(2),
    )
    mastery_on_hit(
        "topple",
        _foe("H"),
        sturdy,
        [sturdy],
        [],
        save_dc=13,
        attack_bonus=5,
        weapon_dice="1d8",
        dice=Rolls(15),
    )
    assert "prone" in _conds(foe) and "prone" not in _conds(sturdy)


def test_a_great_foe_can_refuse_to_fall() -> None:
    troll = _foe("Troll", hp=84, key="vampire")
    events: list[str] = []
    mastery_on_hit(
        "topple",
        _foe("H"),
        troll,
        [troll],
        events,
        save_dc=13,
        attack_bonus=5,
        weapon_dice="1d8",
        dice=Rolls(2),
    )
    assert "prone" not in _conds(troll)
    assert any("Legendary Resistance" in e for e in events)


def test_cleave_carries_into_a_second_foe_in_the_same_line() -> None:
    first, second, behind = _foe("Orc 1"), _foe("Orc 2"), _foe("Archer", lane="back")
    events: list[str] = []
    # attack roll 15 + 5 hits AC 12; 1d12 rolls 7
    mastery_on_hit(
        "cleave",
        _foe("H"),
        first,
        [first, second, behind],
        events,
        save_dc=13,
        attack_bonus=5,
        weapon_dice="1d12",
        dice=Rolls(15, 7),
    )
    assert second.current_hp == 23 and behind.current_hp == 30
    assert any("Cleave" in e for e in events)


def test_nick_adds_a_quick_second_strike() -> None:
    foe = _foe("Orc")
    mastery_on_hit(
        "nick",
        _foe("H"),
        foe,
        [foe],
        [],
        save_dc=13,
        attack_bonus=5,
        weapon_dice="1d4",
        dice=Rolls(15, 3),
    )
    assert foe.current_hp == 27


def test_slow_marks_the_foe() -> None:
    foe = _foe("Orc")
    mastery_on_hit("slow", _foe("H"), foe, [foe], [], save_dc=13, attack_bonus=5, weapon_dice="1d8")
    assert "slowed" in _conds(foe)


def test_graze_deals_the_ability_bonus_even_on_a_miss() -> None:
    foe = _foe("Orc")
    events: list[str] = []
    assert mastery_on_miss("graze", foe, 3, events) == 3
    assert foe.current_hp == 27 and any("Graze" in e for e in events)
    assert mastery_on_miss("sap", foe, 3, []) == 0
    assert mastery_on_miss("graze", foe, 0, []) == 0


def test_a_fighters_longsword_saps_in_a_real_fight_and_the_foe_pays_for_it(engine) -> None:
    from sqlmodel import Session

    from dndllm26.db.models import Combatant
    from dndllm26.game.combat import encounter_detail
    from tests.game.test_barbarian_paladin import _fight, _resolve

    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=3)
        me.inventory_json = json.dumps(["longsword", "shield"])
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        attack = next(a for a in detail["legal_actions"] if a["id"] == "weapon_attack")
        assert "Longsword mastery (Sap)" in attack["description"]
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        tough = session.get(Combatant, foe["id"])
        tough.max_hp = tough.current_hp = 80  # the hit must not drop it, or there's no one to sap
        session.add(tough)
        session.commit()
        events = _resolve(session, encounter, "weapon_attack", foe["id"], rolls=(18,), total=30)
    assert any("reels from the blow" in e for e in events)


def test_the_gm_knows_the_heros_mastery() -> None:
    from dndllm26.game.spellcasting import feature_summary

    assert "Greataxe mastery (Cleave)" in feature_summary(_hero("Barbarian", ["greataxe"]))


def test_a_slowed_foe_cannot_run_when_its_side_breaks(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character as Hero_
    from dndllm26.game import combat
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        for character in session.exec(select(Hero_).where(Hero_.campaign_id == cid)).all():
            character.level = 5
            session.add(character)
        session.flush()
        encounter = combat.start_encounter(session, cid, ["bandit", "bandit"])
        first, second = [c for c in combat._combatants(session, encounter.id) if c.side == "enemy"]
        first.defeated, first.current_hp = True, 0
        second.conditions_json = json.dumps(["slowed"])
        session.add_all([first, second])
        session.flush()
        events: list[str] = []
        assert combat.check_morale(session, encounter, events, dice=Rolls(1, 6)) is True
        assert not json.loads(second.resources_json).get("fled")
    assert any("too hobbled to get away" in e for e in events)


def test_vex_gives_advantage_on_the_next_attack(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue", level=3)
        detail = encounter_detail(session, encounter.campaign_id)
        hero = next(c for c in detail["combatants"] if c["side"] == "party")
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        from dndllm26.db.models import Combatant as C

        fighter = session.get(C, hero["id"])
        fighter.conditions_json = json.dumps(["vexing"])
        session.add(fighter)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="vexed-attack",
            action_id="weapon_attack",
            target_id=foe["id"],
            destination_lane=None,
        )
        assert json.loads(pending.context_json).get("helped_by") == "Vex"
        session.refresh(fighter)
        assert "vexing" not in json.loads(fighter.conditions_json)


def test_companions_use_their_weapon_mastery_too(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character as Hero_
    from dndllm26.game import combat
    from tests.game.party import make_party

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=High()))
    monkeypatch.setattr(combat, "hero_initiative", lambda *a, **k: 99)  # nobody goes first
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        ally = session.exec(
            select(Hero_).where(Hero_.campaign_id == cid, Hero_.role != "protagonist")
        ).one()
        ally.character_class, ally.inventory_json = "Fighter", json.dumps(["longsword"])
        session.add(ally)
        for member in session.exec(select(Hero_).where(Hero_.campaign_id == cid)).all():
            member.max_hp = member.current_hp = 300  # nobody drops, whoever acts first
            session.add(member)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["orc"])
        foe = next(c for c in combat._combatants(session, encounter.id) if c.side == "enemy")
        foe.max_hp = foe.current_hp = 200
        session.add(foe)
        session.flush()
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
    assert any("Ally0" in e and "hits" in e for e in events)
    assert any("reels from the blow" in e for e in events)

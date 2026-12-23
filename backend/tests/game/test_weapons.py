"""Hero weapon damage follows the weapon in the pack and the hero's ability, as in the rules."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.weapons import hero_damage, main_weapon


def _hero(klass: str, pack: list[str], level: int = 1, **abilities: int) -> Character:
    scores = {"strength": 10, "dexterity": 10, "constitution": 10, "intelligence": 10,
              "wisdom": 10, "charisma": 10, **abilities}  # fmt: skip
    return Character(
        campaign_id=1, name="H", ancestry="Human", character_class=klass, level=level,
        inventory_json=json.dumps(pack), **scores,
    )  # fmt: skip


def test_the_first_weapon_in_the_pack_is_the_one_used() -> None:
    assert main_weapon(_hero("Fighter", ["shield", "+1 longsword", "dagger"])) == (
        "longsword",
        "1d8",
    )
    assert main_weapon(_hero("Barbarian", ["greataxe", "handaxe (2)"])) == ("greataxe", "1d12")
    assert main_weapon(_hero("Rogue", ["shortbow", "lockpicks"])) == ("shortbow", "1d6")
    assert main_weapon(_hero("Fighter", ["rope"])) == ("", "1d4")


def test_damage_is_weapon_dice_plus_the_attack_ability() -> None:
    assert hero_damage(_hero("Fighter", ["greatsword"], strength=16)) == "2d6+3"
    assert hero_damage(_hero("Rogue", ["rapier"], dexterity=18)) == "1d8+4"
    assert hero_damage(_hero("Fighter", ["longsword", "shield"], strength=16), bonus=3) == "1d8+6"


def test_casters_swing_like_anyone_else() -> None:
    staff = _hero("Wizard", ["quarterstaff"], intelligence=18, dexterity=14)
    assert hero_damage(staff) == "1d8"  # a quarterstaff in two hands uses Strength (10)
    assert hero_damage(_hero("Wizard", ["dagger"], intelligence=18, dexterity=14)) == "1d4+2"


def test_weak_heroes_never_go_below_the_bare_dice() -> None:
    assert hero_damage(_hero("Fighter", ["dagger"], strength=6)) == "1d4"


def test_monks_use_their_martial_arts_die_when_it_is_bigger() -> None:
    assert hero_damage(_hero("Monk", ["shortsword"], dexterity=16)) == "1d6+3"
    assert hero_damage(_hero("Monk", ["dart (10)"], level=5, dexterity=16)) == "1d8+3"
    assert hero_damage(_hero("Monk", [], level=11, dexterity=16)) == "1d10+3"


def test_wielding_a_weapon_moves_it_to_the_front_of_the_pack(engine) -> None:
    import pytest
    from sqlmodel import Session, select

    from dndllm26.core.errors import ConflictError, ValidationError
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.weapons import wield
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["longsword", "rope", "+1 dagger", "12 gp"])
        session.add(hero)
        session.commit()
        wield(session, cid, hero.id, "+1 dagger")
        session.refresh(hero)
        assert json.loads(hero.inventory_json)[0] == "+1 dagger"
        assert main_weapon(hero) == ("dagger", "1d4")
        with pytest.raises(ValidationError):
            wield(session, cid, hero.id, "rope")  # not a weapon
        with pytest.raises(ValidationError):
            wield(session, cid, hero.id, "greataxe")  # not carried
        start_encounter(session, cid, ["bandit"])
        session.commit()
        with pytest.raises(ConflictError):
            wield(session, cid, hero.id, "longsword")


def test_the_app_knows_the_same_weapons() -> None:
    from pathlib import Path

    from dndllm26.game.weapons import WEAPON_DICE

    source = Path(__file__).parents[3] / "frontend" / "src" / "lib" / "weapons.ts"
    text = source.read_text(encoding="utf-8")
    for name in WEAPON_DICE:
        assert f'"{name}"' in text, name


def test_the_app_shows_the_same_class_kits() -> None:
    from pathlib import Path

    from dndllm26.game.catalog import CLASSES

    text = (Path(__file__).parents[3] / "frontend" / "src" / "lib" / "classKits.ts").read_text(
        encoding="utf-8"
    )
    for name, data in CLASSES.items():
        line = next(row for row in text.splitlines() if row.strip().startswith(f"{name}:"))
        for item in data["equipment"]:
            assert f'"{item}"' in line, (name, item)


def test_versatile_weapons_hit_harder_in_two_hands() -> None:
    from dndllm26.game.weapons import hero_damage, main_weapon

    assert main_weapon(_hero("Fighter", ["longsword"])) == ("longsword", "1d10")
    assert main_weapon(_hero("Fighter", ["longsword", "shield"])) == ("longsword", "1d8")
    assert main_weapon(_hero("Monk", ["quarterstaff"]))[1] == "1d8"
    assert main_weapon(_hero("Fighter", ["+1 battleaxe"])) == ("battleaxe", "1d10")
    assert hero_damage(_hero("Fighter", ["warhammer", "shield"], strength=16)) == "1d8+3"


def test_the_weapon_decides_strength_or_dexterity() -> None:
    from dndllm26.game.weapons import weapon_ability

    strong_and_quick = {"strength": 16, "dexterity": 14}
    assert weapon_ability(_hero("Fighter", ["longbow"], **strong_and_quick)) == "dexterity"
    assert weapon_ability(_hero("Rogue", ["greataxe"], **strong_and_quick)) == "strength"
    assert (
        weapon_ability(_hero("Fighter", ["rapier"], **strong_and_quick)) == "strength"
    )  # finesse: the better
    assert weapon_ability(_hero("Fighter", ["rapier"], strength=10, dexterity=16)) == "dexterity"
    assert weapon_ability(_hero("Monk", ["quarterstaff"], strength=10, dexterity=16)) == "dexterity"
    assert hero_damage(_hero("Fighter", ["longbow"], strength=16, dexterity=12)) == "1d8+1"
    assert hero_damage(_hero("Rogue", ["greataxe"], strength=14, dexterity=18)) == "1d12+2"


def test_a_fighter_with_a_bow_aims_with_dexterity_in_a_fight(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character as Hero_, Combatant
    from dndllm26.game.catalog import ability_modifier, proficiency_bonus
    from dndllm26.game.combat import encounter_detail, start_encounter
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        me = session.exec(select(Hero_).where(Hero_.campaign_id == cid)).one()
        me.character_class, me.strength, me.dexterity = "Fighter", 10, 16
        me.inventory_json = json.dumps(["longbow"])
        me.resources_json = "{}"
        session.add(me)
        session.commit()
        encounter = start_encounter(session, cid, ["bandit"])
        mine = session.exec(select(Combatant).where(Combatant.character_id == me.id)).one()
        assert mine.attack_bonus == ability_modifier(16) + proficiency_bonus(me.level)
        me.inventory_json = json.dumps(["greataxe"])  # picked up mid-campaign; fights catch up
        session.add(me)
        session.commit()
        encounter_detail(session, encounter.campaign_id)
        session.refresh(mine)
        assert mine.attack_bonus == ability_modifier(10) + proficiency_bonus(me.level)


def test_rogues_and_monks_lack_training_with_heavy_martial_weapons() -> None:
    from dndllm26.game.weapons import proficient

    assert proficient(_hero("Rogue", ["rapier"]))
    assert proficient(_hero("Rogue", ["shortbow"]))
    assert not proficient(_hero("Rogue", ["greataxe"]))
    assert not proficient(_hero("Monk", ["longsword"]))
    assert proficient(_hero("Monk", ["shortsword"]))
    assert proficient(_hero("Fighter", ["greataxe"]))
    assert proficient(_hero("Rogue", []))  # fists


def test_an_untrained_weapon_misses_more(engine) -> None:
    from dndllm26.game.catalog import ability_modifier, proficiency_bonus
    from dndllm26.game.combat import hero_fight_attack

    axe = _hero("Rogue", ["greataxe"], strength=14)
    assert hero_fight_attack(axe) == ability_modifier(14)
    bow = _hero("Rogue", ["shortbow"], dexterity=16)
    assert hero_fight_attack(bow) == ability_modifier(16) + proficiency_bonus(1)


def test_the_pack_lists_weapons_a_hero_is_untrained_with() -> None:
    from dndllm26.game.weapons import untrained_weapons

    assert untrained_weapons(_hero("Rogue", ["shortbow", "greataxe", "+1 longsword"])) == [
        "greataxe",
        "longsword",
    ]
    assert untrained_weapons(_hero("Fighter", ["greataxe"])) == []


def test_a_silvered_weapon_is_still_that_weapon() -> None:
    assert main_weapon(_hero("Fighter", ["silvered longsword", "shield"])) == ("longsword", "1d8")
    assert main_weapon(_hero("Rogue", ["silver dagger"])) == ("dagger", "1d4")

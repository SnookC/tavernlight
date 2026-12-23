"""Armour class follows the armour a hero actually carries, as in the rules."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.armor import armor_class_for


def _hero(klass: str, pack: list[str], **scores: int) -> Character:
    base = {"strength": 10, "dexterity": 10, "constitution": 10, "intelligence": 10,
            "wisdom": 10, "charisma": 10, **scores}  # fmt: skip
    return Character(campaign_id=1, name="H", ancestry="Human", character_class=klass,
                     inventory_json=json.dumps(pack), **base)  # fmt: skip


def test_light_medium_and_heavy_armour() -> None:
    assert armor_class_for(_hero("Rogue", ["leather armor"], dexterity=16)) == 14
    assert armor_class_for(_hero("Ranger", ["scale mail"], dexterity=18)) == 16  # Dex caps at +2
    assert armor_class_for(_hero("Fighter", ["chain mail", "shield"], dexterity=14)) == 18
    assert armor_class_for(_hero("Fighter", ["+1 chain mail"])) == 16  # the +1 is added in fights


def test_no_armour_and_untrained_armour() -> None:
    assert armor_class_for(_hero("Rogue", ["shortbow"], dexterity=16)) == 13
    assert armor_class_for(_hero("Wizard", ["chain mail"], dexterity=14)) == 12  # can't use it
    assert armor_class_for(_hero("Rogue", ["leather armor", "shield"], dexterity=16)) == 14


def test_unarmoured_defence() -> None:
    assert armor_class_for(_hero("Barbarian", ["greataxe"], dexterity=14, constitution=16)) == 15
    assert armor_class_for(_hero("Monk", ["shortsword"], dexterity=16, wisdom=14)) == 15
    assert armor_class_for(_hero("Barbarian", ["shield"], dexterity=14, constitution=16)) == 17


def test_fights_and_the_sheet_follow_new_armour(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.game.campaigns import campaign_detail
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.character_class, hero.dexterity = "Rogue", 16
        hero.inventory_json = json.dumps(["shortbow"])
        session.add(hero)
        session.commit()
        campaign_detail(session, cid, turn_limit=4)
        session.refresh(hero)
        assert hero.armor_class == 13
        hero.inventory_json = json.dumps(["shortbow", "studded leather armor"])
        session.add(hero)
        session.commit()
        campaign_detail(session, cid, turn_limit=4)
        session.refresh(hero)
    assert hero.armor_class == 15


def test_the_sheet_says_what_is_worn() -> None:
    from dndllm26.game.armor import worn_label

    assert worn_label(_hero("Fighter", ["chain mail", "shield"])) == "Chain mail and shield"
    assert worn_label(_hero("Rogue", ["shortbow"])) == "No armour"
    assert worn_label(_hero("Wizard", ["chain mail"])) == "No armour (not trained for chain mail)"
    assert worn_label(_hero("Monk", [])) == "Unarmored Defense"


def test_noisy_armour_hinders_stealth() -> None:
    from dndllm26.game.armor import stealth_hindrance

    assert stealth_hindrance(_hero("Fighter", ["chain mail"]), "Stealth") == "chain mail is noisy"
    assert stealth_hindrance(_hero("Rogue", ["leather armor"]), "Stealth") is None
    assert stealth_hindrance(_hero("Fighter", ["chain mail"]), "Athletics") is None
    assert stealth_hindrance(_hero("Wizard", ["plate"]), "Stealth") is None  # not worn


def test_a_two_handed_weapon_leaves_no_hand_for_the_shield() -> None:
    from dndllm26.game.armor import worn_label

    axe = _hero("Fighter", ["greataxe", "chain mail", "shield"])
    assert armor_class_for(axe) == 16
    assert worn_label(axe) == "Chain mail (shield unused: two-handed greataxe)"
    assert armor_class_for(_hero("Fighter", ["longsword", "chain mail", "shield"])) == 18


def test_magic_only_counts_on_what_is_used() -> None:
    from dndllm26.game.magic_items import worn_bonuses

    assert worn_bonuses(_hero("Rogue", ["shortbow", "+1 dagger"]))["attack"] == 0
    assert worn_bonuses(_hero("Rogue", ["+1 dagger", "shortbow"]))["attack"] == 1
    assert worn_bonuses(_hero("Wizard", ["+1 chain mail"]))["armor"] == 0  # can't wear it
    axe = _hero("Fighter", ["greataxe", "+1 chain mail", "+2 shield", "cloak of protection"])
    assert worn_bonuses(axe)["armor"] == 2  # mail +1, cloak +1, shield unused
    sword = _hero("Fighter", ["longsword", "+1 chain mail", "+2 shield"])
    assert worn_bonuses(sword)["armor"] == 3


def test_a_change_of_armour_is_noted_in_the_story_log(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Turn
    from dndllm26.game.armor import sync_armor_class
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.character_class, hero.dexterity = "Rogue", 16
        hero.inventory_json = json.dumps(["shortbow"])
        session.add(hero)
        session.commit()
        sync_armor_class(session, cid)
        hero.inventory_json = json.dumps(["shortbow", "studded leather armor"])
        session.add(hero)
        session.commit()
        sync_armor_class(session, cid)
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
    assert any(
        "studded leather armor" in note.casefold() and "AC 13 → 15" in note for note in notes
    )


def test_the_sample_rogue_gets_the_leather_armour_she_was_meant_to_have(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.game.armor import sync_armor_class
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.name, hero.character_class, hero.dexterity = "Mira Voss", "Rogue", 16
        hero.inventory_json = json.dumps(["shortbow", "lockpicks", "hooded lantern", "15 gp"])
        session.add(hero)
        session.commit()
        sync_armor_class(session, cid)
        session.refresh(hero)
        assert "leather armor" in json.loads(hero.inventory_json) and hero.armor_class == 14
        hero.inventory_json = json.dumps(["shortbow", "lockpicks", "hooded lantern"])  # sold it
        session.add(hero)
        session.commit()
        sync_armor_class(session, cid)
        session.refresh(hero)
    assert hero.armor_class == 13  # only once


def test_monks_and_barbarians_move_faster_as_they_grow() -> None:
    from dndllm26.game.armor import speed_for

    def body(klass: str, level: int, items: list[str]) -> Character:
        return Character(campaign_id=1, name="X", role="protagonist", ancestry="Human",
                         character_class=klass, level=level, speed=30, max_hp=10, current_hp=10,
                         armor_class=10, inventory_json=json.dumps(items))  # fmt: skip

    assert speed_for(body("Monk", 1, [])) == 30
    assert speed_for(body("Monk", 2, [])) == 40
    assert speed_for(body("Monk", 6, [])) == 45
    assert speed_for(body("Monk", 10, [])) == 50
    assert speed_for(body("Monk", 10, ["shield"])) == 30
    assert speed_for(body("Barbarian", 4, [])) == 30
    assert speed_for(body("Barbarian", 5, ["hide armor"])) == 40
    assert speed_for(body("Fighter", 10, [])) == 30


def test_an_empty_handed_monk_fights_with_martial_arts_on_the_sheet() -> None:
    from dndllm26.game.hero_sheet import _weapon_line

    monk = Character(campaign_id=1, name="X", role="protagonist", ancestry="Human",
                     character_class="Monk", level=5, speed=30, max_hp=10, current_hp=10,
                     armor_class=10, inventory_json="[]")  # fmt: skip
    assert _weapon_line(monk).startswith("unarmed strike (Martial Arts)")


def test_a_new_hero_sheet_shows_the_armour_class_their_kit_and_scores_give() -> None:
    from dndllm26.game.catalog import build_hero_sheet

    assert build_hero_sheet("Human", "Fighter")["armor_class"] == 18  # chain mail and shield
    elf = build_hero_sheet("Elf", "Wizard")
    assert elf["armor_class"] == 10 + (elf["dexterity"] - 10) // 2
    orc = build_hero_sheet("Half-Orc", "Monk")
    assert orc["armor_class"] == 10 + (orc["dexterity"] - 10) // 2 + (orc["wisdom"] - 10) // 2

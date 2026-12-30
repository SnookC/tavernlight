"""The treasury: what each magic item is, what it does, and who can use it."""

from __future__ import annotations

import json

import pytest

from dndllm26.db.models import Character
from dndllm26.game.treasury import (
    BY_NAME,
    ELEMENTS,
    RARITIES,
    active_items,
    base_name,
    describe,
    identify,
    value_gp,
    weapon_in_hand,
    worn_items,
)


def hero(*pack: str, klass: str = "Fighter", **rest: object) -> Character:
    stats = {"strength": 16, "dexterity": 14, "constitution": 14, "intelligence": 10,
             "wisdom": 12, "charisma": 10}  # fmt: skip
    resources = rest.pop("resources", {})
    return Character(
        campaign_id=1, name="Mira", character_class=klass, ancestry=str(rest.pop("ancestry", "Human")),
        level=int(str(rest.pop("level", 5))), max_hp=40, current_hp=40,
        inventory_json=json.dumps(list(pack)), resources_json=json.dumps(resources),
        **{**stats, **rest},
    )  # fmt: skip


def test_every_item_is_well_formed() -> None:
    assert len(BY_NAME) >= 120
    for name, item in BY_NAME.items():
        assert item.rarity in {*RARITIES, "artifact"}, name
        assert item.note and not item.note.endswith("."), name
        assert identify(name) is item
        assert name == name.casefold()
        if item.spells:
            from dndllm26.game.catalog import COMBAT_ACTIONS
            from dndllm26.game.story_spells import EVERY_SPELL

            assert all(
                spell in COMBAT_ACTIONS or spell in EVERY_SPELL for spell, _cost in item.spells
            ), name
            assert item.charges > 0 or not any(cost for _spell, cost in item.spells), name
        assert set(item.resist) | set(item.immune) <= set(ELEMENTS), name


@pytest.mark.parametrize(
    ("name", "base", "plus"),
    [
        ("+1 longsword", "longsword", 1),
        ("+2 Dagger", "dagger", 2),
        ("flame tongue rapier", "rapier", 0),
        ("Flame Tongue", "longsword", 0),
        ("dragon slayer greatsword", "greatsword", 1),
        ("longsword of sharpness", "longsword", 0),
        ("sword of wounding", "longsword", 0),
        ("vorpal sword", "longsword", 3),
        ("+1 silvered dagger", "dagger", 1),
        ("sun blade", "longsword", 2),
        ("mithral chain shirt", "chain shirt", 0),
        ("adamantine plate armor", "plate armor", 0),
        ("+1 chain mail of fire resistance", "chain mail", 1),
        ("leather armor of poison resistance", "leather armor", 0),
        ("red dragon scale mail", "scale mail", 1),
        ("+1 shield", "shield", 1),
        ("staff of healing", "quarterstaff", 0),
    ],
)
def test_names_are_read_the_way_people_say_them(name: str, base: str, plus: int) -> None:
    item = identify(name)
    assert item is not None
    assert (base_name(name), item.plus) == (base, plus)


@pytest.mark.parametrize(
    "name", ["longsword", "rope", "silver dagger", "+1 ration", "cloak", "torch", "plate armor",
             "a vicious rumour", "adamantine longsword", "weapon"],
)  # fmt: skip
def test_ordinary_things_are_not_magic(name: str) -> None:
    assert identify(name) is None
    assert describe(name) == ""
    assert value_gp(name) == 0


def test_unusual_weapon_names_still_have_their_ordinary_base() -> None:
    assert base_name("longsword") == "longsword"
    assert base_name("silvered shortsword") == "shortsword"
    assert base_name("rope") == "rope"


def test_a_potion_and_an_oil_know_themselves() -> None:
    assert identify("potion of healing").name == "healing potion"
    assert identify("potion of fire resistance").resist == ("fire",)
    assert identify("ring of cold resistance").resist == ("cold",)
    assert identify("ring of cold resistance").kind == "ring"


def test_descriptions_say_rarity_and_attunement() -> None:
    assert describe("cloak of protection") == (
        "Uncommon, needs attunement: +1 AC and +1 to every saving throw."
    )
    assert describe("holy avenger").startswith("Legendary, needs attunement by a Paladin: ")
    assert "by a spellcaster" in describe("wand of fireballs")
    assert describe("wand of magic missiles").endswith("7 charges, 1d6+1 back a day.")


def test_worth_follows_rarity() -> None:
    assert value_gp("+1 longsword") == 400
    assert value_gp("flame tongue rapier") == 4000
    assert value_gp("potion of speed") == 20000
    assert value_gp("healing potion") == 50


def test_a_weapon_only_works_in_hand() -> None:
    both = hero("longsword", "+2 dagger")
    assert weapon_in_hand(both) is None  # the longsword comes first in the pack
    assert weapon_in_hand(hero("+2 dagger", "longsword")).plus == 2


def test_an_unattuned_flame_tongue_is_just_a_sword() -> None:
    cold = hero("flame tongue longsword", resources={"attuned": []})
    assert weapon_in_hand(cold).hit == ()
    lit = hero("flame tongue longsword", resources={"attuned": ["flame tongue longsword"]})
    assert weapon_in_hand(lit).hit == (("2d6", "fire"),)


def test_spare_armour_in_the_pack_does_nothing() -> None:
    wearing = hero("+1 chain mail", "+2 leather armor")
    names = [item.name for item in worn_items(wearing)]
    assert names == ["+1 chain mail"]


def test_items_that_ask_for_attunement_wait_for_it() -> None:
    waiting = hero("cloak of protection", "goggles of night", resources={"attuned": []})
    assert [item.name for item in active_items(waiting)] == ["goggles of night"]

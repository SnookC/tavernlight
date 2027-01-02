"""The whole 2024 equipment chapter: what it costs, what's in the packs, and what gear is good for."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.db.models import Character
from dndllm26.game import combat
from dndllm26.game.crafting import TRADE
from dndllm26.game.flasks import FLASKS
from dndllm26.game.goods import CONTENTS, GOODS, USES, gear_bonus, gear_edge, unpacked
from dndllm26.game.inventory import parse_entry
from dndllm26.game.market import STOCK, stocked
from dndllm26.game.traders import Shop, buys, sells
from dndllm26.game.weapons import WEAPON_DICE
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import _dice_put_away, actions, begin, foe, me


def _hero(*pack: str) -> Character:
    return Character(
        campaign_id=1,
        name="Cora",
        character_class="Rogue",
        level=3,
        inventory_json=json.dumps(pack),
    )


def test_the_shop_has_everything_once() -> None:
    names = [name for name, *_rest in STOCK]
    assert len(names) == len(set(names)) and len(names) >= 190
    for name, price, _shelf, bundle in GOODS:
        assert price > 0 and bundle > 0 and stocked(name), name
    assert set(USES) <= set(names) and set(CONTENTS) <= set(names)
    # Every weapon that a hero can fight with can be bought.
    assert set(WEAPON_DICE) <= set(names)


def test_the_packs_hold_what_the_book_says_and_cost_what_it_costs() -> None:
    worth = {name: price for name, price, *_rest in STOCK}
    for pack, inside in CONTENTS.items():
        total = 0
        for entry in inside:
            parsed = parse_entry(entry)
            assert parsed is not None and parsed[0] in worth, entry
            total += worth[parsed[0]] * parsed[1]
        assert abs(total - worth[pack]) <= 130, (pack, total, worth[pack])
    assert unpacked("explorer's pack")[0] == "backpack" and unpacked("rope") == []


def test_every_trade_makes_things_that_are_for_sale() -> None:
    names = {name for name, *_rest in STOCK}
    for trade in TRADE.values():
        assert set(trade.makes) <= names, trade.name


def test_a_stable_sells_horses_and_a_smith_doesnt() -> None:
    stable, smith = (Shop("x", frozenset({kind}), True) for kind in ("stables", "arms"))
    assert sells(stable, "riding horse", "Stables") and not sells(smith, "riding horse", "Stables")
    assert sells(smith, "lance", "Weapons") and not sells(stable, "lance", "Weapons")
    assert not buys(stable)


@pytest.mark.parametrize(
    ("pack", "skill", "move", "label"),
    [
        ("costume (3)", "Deception", "I put on the costume and pass for a temple guard.", "The costume"),
        ("rope", "Deception", "I put on the costume and pass for a temple guard.", None),
        ("costume", "Deception", "I lie about the money.", None),
        ("magnifying glass", "Investigation", "I look at the seal through my magnifying glass.", "The magnifying glass"),
        ("perfume", "Persuasion", "I dab on some perfume and ask him for the key.", "The perfume"),
        ("climber's kit", "Athletics", "I climb the cliff with my climber's kit.", "The climber's kit"),
        ("pole", "Athletics", "I vault over the ditch with the pole.", "The pole"),
        ("block and tackle", "Athletics", "I hoist the chest with the block and tackle.", "Block and tackle"),
        ("portable ram", "Athletics", "Bo and I run the ram at the door together.", "Two on the ram"),
        ("military saddle", "Animal Handling", "I hang on and try to stay in the saddle.", "The military saddle"),
    ],
)  # fmt: skip
def test_gear_that_gives_advantage(pack: str, skill: str, move: str, label: str | None) -> None:
    assert gear_edge(_hero(pack), skill, move) == label


def test_gear_that_adds_a_number() -> None:
    assert gear_bonus(_hero("old book"), "History", "I look it up in my book.") == (5, "The book")
    assert gear_bonus(_hero("rope"), "History", "I look it up in my book.") == (0, "")
    assert gear_bonus(_hero("map of the region"), "Survival", "I check the map for the way.") == (
        5,
        "The map",
    )
    assert gear_bonus(_hero("portable ram"), "Athletics", "I hit the door with the ram.") == (
        4,
        "The ram",
    )
    assert gear_bonus(_hero("portable ram"), "Athletics", "I climb the wall.") == (0, "")


def test_a_net_a_flask_of_oil_and_a_poisoned_blade(engine, monkeypatch) -> None:
    from dndllm26.game import bosses

    monkeypatch.setattr(bosses, "_spell_save", lambda *_args, **_kwargs: 1)
    pack = (
        "net (2)",
        "flask of oil",
        "ball bearings",
        "basic poison",
        "alchemist's fire",
        "dagger",
    )
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], *pack)
        offered = actions(session, encounter)
        assert set(FLASKS) - {"throw_acid", "throw_holy_water"} <= set(offered)
        assert offered["coat_with_poison"]["bonus"] is True
        assert "DC 10" in offered["spill_ball_bearings"]["description"]
        _resolve(session, encounter, "coat_with_poison", None)
        assert "coated" in json.loads(me(session, encounter).conditions_json)
        _dice_put_away(session)
        ogre = foe(session, encounter)
        _resolve(session, encounter, "throw_oil", ogre.id)
        session.refresh(ogre)
        assert "oiled" in json.loads(ogre.conditions_json)
        session.refresh(who)
        assert "flask of oil" not in who.inventory_json and "basic poison" not in who.inventory_json


def test_a_net_holds_and_a_giant_shrugs_it_off(engine, monkeypatch) -> None:
    from dndllm26.game import bosses

    monkeypatch.setattr(bosses, "_spell_save", lambda *_args, **_kwargs: 1)
    for key, caught in (("ogre", True), ("hill_giant", False)):
        with Session(engine) as session:
            encounter, _who = begin(session, [key], "net", "dagger")
            them = foe(session, encounter)
            told = " ".join(_resolve(session, encounter, "throw_net", them.id))
            assert ("The net comes down over" in told) is caught, (key, told)
            assert ("far too big for the net" in told) is not caught, (key, told)


def test_oil_burns_once(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "alchemist's fire", "dagger")
        ogre, mine = foe(session, encounter), me(session, encounter)
        ogre.conditions_json = '["oiled"]'
        events: list[str] = []
        assert combat._typed(session, mine, ogre, 4, "throw_alchemists_fire", events) == 9
        assert combat._typed(session, mine, ogre, 4, "throw_alchemists_fire", events) == 4
        assert len(events) == 1 and "goes up in flames" in events[0]


def test_nobody_carries_their_pack_twice() -> None:
    from dndllm26.game.catalog import CLASSES
    from dndllm26.game.goods import CONTENTS

    for name, one in CLASSES.items():
        assert not set(one["equipment"]) & set(CONTENTS), name

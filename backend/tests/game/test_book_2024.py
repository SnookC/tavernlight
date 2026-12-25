"""The 2024 stat blocks: what comes with a hit, what a bite leaves behind, and the numbers."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.db.models import Combatant
from dndllm26.game import combat
from dndllm26.game.book_2024 import OLDER, PACK
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.combat import rider_damage, sicken, sickness_passes
from dndllm26.game.monsters import MONSTERS
from tests.game.test_ambush import Rolls
from tests.game.test_magic_in_fights import begin, foe, me


def _c(key: str, side: str = "enemy", **held) -> Combatant:
    return Combatant(
        id=held.pop("id", 1), encounter_id=1, name=key.replace("_", " ").title(), side=side,
        initiative=1, max_hp=60, current_hp=60, armor_class=15, lane="front",
        resources_json=json.dumps(({"enemy_key": key} if side == "enemy" else {}) | held),
    )  # fmt: skip


def _conds(item: Combatant) -> list[str]:
    return json.loads(item.conditions_json or "[]")


@pytest.mark.parametrize(
    ("key", "hp", "ac", "attack", "damage", "attacks"),
    [
        ("goblin", 10, 15, 4, "1d6+2", 1), ("wyvern", 127, 14, 7, "2d8+3", 2),
        ("lich", 315, 20, 12, "4d12", 3), ("balor", 287, 19, 14, "3d8+7", 2),
        ("mage", 81, 15, 6, "3d8+3", 3), ("adult_dragon", 256, 19, 14, "1d10+8", 3),
        ("orc", 15, 13, 5, "1d12+3", 1),  # not in the 2024 book: as it was
    ],
)  # fmt: skip
def test_the_numbers_are_the_2024_ones(key, hp, ac, attack, damage, attacks) -> None:
    row = ENEMIES[key]
    assert (row["hp"], row["ac"], row["attack"], row["damage"]) == (hp, ac, attack, damage)
    assert row.get("attacks", 1) == attacks


def test_every_page_belongs_to_a_monster_and_every_die_can_be_rolled() -> None:
    assert set(OLDER) <= set(ENEMIES) and set(PACK) <= set(MONSTERS)
    assert not set(OLDER) & set(MONSTERS)
    for key in ENEMIES:
        for extra in filter(None, (combat.rider_of(key), combat.sting_of(key))):
            assert combat.roll_formula(extra[0]).total > 0 and extra[1], key


def test_what_comes_with_a_hit() -> None:
    hero, events = _c("Hero", side="party"), []
    # a wyvern's sting: once a turn, whatever else hits
    assert rider_damage(None, _c("wyvern"), hero, events, dice=Rolls(*[3] * 7)) == (21, 0)
    assert rider_damage(None, _c("wyvern"), hero, events, stung=True) == (0, 0)
    # a remorhaz burns with every bite, and hotter with the first
    assert rider_damage(None, _c("remorhaz"), hero, [], dice=Rolls(*[2] * 7)) == (14, 0)
    assert rider_damage(None, _c("remorhaz"), hero, [], stung=True, dice=Rolls(2, 2, 2, 2)) == (
        8,
        0,
    )
    assert events == ["Wyvern's hit carries 21 poison damage as well."]


def test_a_critical_hit_doubles_what_comes_with_it() -> None:
    hero = _c("Hero", side="party")
    burn, _life = rider_damage(None, _c("hell_hound"), hero, [], critical=True, dice=Rolls(5, 4))
    assert burn == 9


def test_resistance_halves_only_its_own_part_and_immunity_stops_it() -> None:
    dwarf = _c("Hero", side="party", dex_save={"resist": ["poison"]})
    proof = _c("Hero", side="party", dex_save={"immune": ["poison"]})
    events: list[str] = []
    assert rider_damage(None, _c("giant_spider"), dwarf, events, dice=Rolls(5, 6)) == (5, 0)
    assert rider_damage(None, _c("giant_spider"), proof, events, dice=Rolls(5, 6)) == (0, 0)
    assert "(resisted)" in events[0] and "immune to poison" in events[1]


def test_a_vampires_bite_can_be_held_off_and_counts_as_life(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["vampire_spawn"])
        spawn, mine = foe(session, encounter), me(session, encounter)
        events: list[str] = []
        bitten = rider_damage(session, spawn, mine, events, dice=Rolls(1, 4, 4, 4))
        assert bitten == (12, 12)
        assert rider_damage(session, spawn, mine, events, dice=Rolls(20)) == (0, 0)
        assert any("escapes the worst" in e for e in events)
        spawn.current_hp, most = 40, mine.max_hp
        mine.current_hp = most
        combat._monster_hit(session, spawn, mine, 20, events, sapped=12)
        assert spawn.current_hp == 52 and mine.max_hp == most - 12


def test_a_bite_that_sickens_until_the_monsters_next_turn() -> None:
    hero, wyvern, other = _c("Hero", side="party", id=7), _c("wyvern", id=2), _c("wyvern", id=3)
    events: list[str] = []
    sicken(wyvern, hero, events)
    assert "poisoned" in _conds(hero) and events == ["Hero is poisoned until Wyvern's next turn."]
    sickness_passes(other, [hero])
    assert "poisoned" in _conds(hero)
    sickness_passes(wyvern, [hero])
    assert "poisoned" not in _conds(hero)


def test_worse_poison_is_not_cured_by_a_lighter_one() -> None:
    hero, wyvern = _c("Hero", side="party", id=7), _c("wyvern", id=2)
    hero.conditions_json = '["poisoned"]'
    sicken(wyvern, hero, [])
    sickness_passes(wyvern, [hero])
    assert "poisoned" in _conds(hero)


def test_an_orc_brings_nothing_but_the_axe() -> None:
    hero = _c("Hero", side="party")
    sicken(_c("orc"), hero, [])
    assert not _conds(hero) and rider_damage(None, _c("orc"), hero, []) == (0, 0)

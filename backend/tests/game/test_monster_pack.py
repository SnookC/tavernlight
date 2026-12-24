"""The monster pack: 65 SRD monsters, each complete, each with a trick that works."""

from __future__ import annotations

import json
import re
import typing

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game import combat
from dndllm26.game.bestiary import TRAITS
from dndllm26.game.bosses import FOE_SAVE_KEYS
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import (
    BLAST_ELEMENT,
    BLASTS,
    ENEMY_COSTS,
    FEARLESS,
    _effective_defense,
    _enemy_template,
    _monster_target,
    dread,
    gaze,
    hold_on,
    minotaur_charge,
    poison_bite,
    regenerate,
    shove_dc,
    swarm_damage,
    toxin_damage,
    trip,
)
from dndllm26.game.dice import roll_formula
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import GREAT_FOES, LOOT
from dndllm26.game.monsters import MONSTERS, OLD_KINDS
from dndllm26.game.schemas import EnemyKey
from tests.game.test_ambush import Rolls


def _c(key: str, side: str = "enemy", hp: int = 60, **held) -> Combatant:
    return Combatant(
        id=held.pop("id", None), encounter_id=1, name=key.replace("_", " ").title(), side=side,
        initiative=1, max_hp=hp, current_hp=hp, armor_class=15, lane="front",
        resources_json=json.dumps(({"enemy_key": key} if side == "enemy" else {}) | held),
    )  # fmt: skip


def _conds(item: Combatant) -> list[str]:
    return json.loads(item.conditions_json or "[]")


def test_there_are_more_than_a_hundred_monsters_and_each_is_complete() -> None:
    assert len(ENEMIES) >= 116
    allowed = set(typing.get_args(EnemyKey))
    for key, stats in ENEMIES.items():
        assert key in ENEMY_GUIDE and key in FATE_BY_ENEMY and key in PLURAL and key in LOOT, key
        assert key in allowed and key in FOE_SAVE_KEYS, key
        assert roll_formula(stats["damage"]).total > 0, key
        assert key in MONSTERS or key in OLD_KINDS, key
    for key, monster in MONSTERS.items():
        assert key in TRAITS and key in ENEMY_COSTS, key
        re.compile(monster.words)
        assert monster.name and monster.plural and len(monster.trait) < 130, key


def test_every_monster_answers_to_its_own_name() -> None:
    for key, stats in ENEMIES.items():
        if key in {"giant_rat", "young_dragon", "brown_bear"}:
            continue
        assert _enemy_template(stats["name"]) == key, stats["name"]
        assert _enemy_template(f"the {PLURAL[key]}") == key, PLURAL[key]


@pytest.mark.parametrize(
    ("said", "key"),
    [
        ("Mummy Lord", "mummy_lord"), ("a mummy", "mummy"), ("the lich", "lich"),
        ("Frost Giant", "frost_giant"), ("a giant", "hill_giant"), ("vampire", "vampire_spawn"),
        ("the Vampire Lord", "vampire"), ("wraith", "wraith"), ("ghost", "ghost"),
        ("ghost light", "will_o_wisp"), ("swarm of spiders", "insect_swarm"),
        ("giant spider", "giant_spider"), ("iron golem", "iron_golem"), ("golem", "stone_golem"),
        ("flesh golem", "flesh_golem"), ("pit fiend", "pit_fiend"), ("devil", "bearded_devil"),
        ("lesser demon", "dretch"), ("demon", "vrock"), ("demon lord", "balor"),
        ("red dragon wyrmling", "dragon_wyrmling"), ("red dragon", "young_dragon"),
        ("winter wolf", "winter_wolf"), ("dire wolf", "dire_wolf"), ("snake", "venomous_snake"),
        ("giant snake", "giant_constrictor"), ("archmage", "archmage"), ("mage", "mage"),
        ("knight", "knight"), ("Kael the barbarian", "bandit"), ("a horse's manes", "bandit"),
    ],
)  # fmt: skip
def test_names_find_the_right_monster(said, key) -> None:
    assert _enemy_template(said) == key


def test_naming_a_monster_in_an_action() -> None:
    assert _monster_target("I attack the liches") == ("Lich", True)
    assert _monster_target("I attack the mummies") == ("Mummy", True)
    assert _monster_target("I swat at the swarm of insects") == ("Swarm Of Insects", False)
    assert _monster_target("I strike the hydra") == ("Hydra", False)


def test_venom_burns_unless_you_resist_it() -> None:
    hero = _c("Hero", side="party")
    events: list[str] = []
    # save 3 fails: all of 2d8; save 15 makes it: half
    assert toxin_damage(_c("giant_spider"), hero, 0, False, events, dice=Rolls(3, 6, 6)) == 12
    assert toxin_damage(_c("giant_spider"), hero, 0, False, events, dice=Rolls(15, 6, 6)) == 6
    # a centipede's is all or nothing
    assert toxin_damage(_c("giant_centipede"), hero, 0, False, events, dice=Rolls(15, 6, 6, 6)) == 0
    assert toxin_damage(_c("orc"), hero, 0, False, events, dice=Rolls(1, 6, 6)) == 0
    assert any("venom" in e and "DC 11" in e for e in events)


def test_a_dwarf_shrugs_off_half_of_any_venom() -> None:
    hero = _c("Hero", side="party", dex_save={"resist": ["poison"]})
    # advantage on the save (3, then 4: both fail), then half of 12
    assert toxin_damage(_c("giant_spider"), hero, 0, True, [], dice=Rolls(3, 4, 6, 6)) == 6


def test_a_poisoned_beard_needs_a_save() -> None:
    sick, fine = _c("Hero", side="party"), _c("Friend", side="party")
    poison_bite(_c("bearded_devil"), sick, 0, False, [], dice=Rolls(5))
    poison_bite(_c("bearded_devil"), fine, 0, False, [], dice=Rolls(12))
    assert "poisoned" in _conds(sick) and "poisoned" not in _conds(fine)


def test_wolves_and_lions_drag_you_down() -> None:
    for key, dc in (("wolf", 11), ("dire_wolf", 13), ("lion", 13), ("winter_wolf", 14)):
        down, up = _c("Hero", side="party"), _c("Friend", side="party")
        trip(_c(key), down, 0, [], dice=Rolls(dc - 1))
        trip(_c(key), up, 0, [], dice=Rolls(dc))
        assert "prone" in _conds(down) and "prone" not in _conds(up), key


def test_a_medusas_eyes() -> None:
    caught = _c("Hero", side="party")
    events: list[str] = []
    assert gaze(_c("medusa"), caught, 0, events, dice=Rolls(13)) is True
    assert "restrained" in _conds(caught) and any("medusa" in e for e in events)
    assert gaze(_c("medusa"), _c("F", side="party"), 0, [], dice=Rolls(14)) is False


def test_dread_comes_once_a_fight_and_passes() -> None:
    mummy, brave, weak = _c("mummy"), _c("Brave", side="party"), _c("Weak", side="party")
    events: list[str] = []
    saves = {"Brave": (0, False), "Weak": (0, False)}
    dread(mummy, [brave, weak], saves, events, dice=Rolls(15, 4))
    assert "terrified" in _conds(weak) and "terrified" not in _conds(brave)
    assert any("Weak" in e for e in events)
    fresh = _c("Third", side="party")
    dread(mummy, [fresh], {"Third": (0, False)}, events, dice=Rolls(1))
    assert "terrified" not in _conds(fresh)  # once a fight


def test_a_stirge_hangs_on() -> None:
    stirge, hero, other = _c("stirge"), _c("Hero", side="party", id=7), _c("O", side="party", id=8)
    assert hold_on(stirge, hero) == 0
    combat.latch(stirge, hero, [])
    assert hold_on(stirge, hero) == 10 and hold_on(stirge, other) == 0


def test_a_swarm_thins_out() -> None:
    swarm = _c("insect_swarm", hp=22)
    assert swarm_damage(swarm, 10) == 10
    swarm.current_hp = 11
    assert swarm_damage(swarm, 10) == 5
    assert swarm_damage(_c("ogre"), 10) == 10


def test_a_rust_monster_eats_metal_but_not_leather() -> None:
    metal, leather = _c("Hero", side="party"), _c("Friend", side="party")
    combat.corrode(_c("rust_monster"), metal, "chain mail", [])
    combat.corrode(_c("rust_monster"), leather, "studded leather", [])
    assert _effective_defense(metal) == 14 and _effective_defense(leather) == 15


def test_a_hydra_regrows_unless_burned() -> None:
    hydra = _c("hydra", hp=172)
    hydra.current_hp = 100
    regenerate(hydra, [])
    assert hydra.current_hp == 110
    hydra.conditions_json = json.dumps(["burned"])
    regenerate(hydra, [])
    assert hydra.current_hp == 110 and "burned" not in _conds(hydra)
    regenerate(hydra, [])
    assert hydra.current_hp == 120


def test_a_doppelganger_strikes_first_and_hard() -> None:
    events: list[str] = []
    fake = _c("doppelganger")
    assert minotaur_charge(fake, events, dice=Rolls(4, 4, 4)) == 12
    assert minotaur_charge(fake, events, dice=Rolls(4, 4, 4)) == 0
    assert any("friendly face" in e for e in events)


def test_the_breathers_and_the_bosses() -> None:
    for key in ("winter_wolf", "chimera", "storm_giant", "iron_golem", "archmage", "ankheg"):
        assert key in BLASTS and key in BLAST_ELEMENT
    assert {"hydra", "lich", "balor", "vampire", "purple_worm"} <= GREAT_FOES
    assert "lich" in FEARLESS and "knight" not in FEARLESS
    assert shove_dc(_c("griffon")) is None and shove_dc(_c("imp")) is not None


def test_a_golem_saves_twice_against_spells() -> None:
    from dndllm26.game.bosses import _foe_save_roll

    assert _foe_save_roll(_c("stone_golem"), Rolls(2, 18), "strength") == 24
    assert _foe_save_roll(_c("ogre"), Rolls(2, 18), "strength") == 6


def test_the_dead_and_the_made_never_sleep() -> None:
    from dndllm26.game.bosses import sleep_takes

    assert sleep_takes(_c("skeleton", hp=5), dice=Rolls(8, 8, 8, 8, 8)) is False
    assert sleep_takes(_c("animated_armor", hp=5), dice=Rolls(8, 8, 8, 8, 8)) is False
    assert sleep_takes(_c("bandit", hp=5), dice=Rolls(8, 8, 8, 8, 8)) is True


@pytest.mark.parametrize("key", list(MONSTERS))
def test_every_monster_can_fight_a_whole_battle(engine, key) -> None:
    """Six rounds against a sturdy party: nothing crashes and nothing breaks."""
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        for hero in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
            hero.max_hp = hero.current_hp = 900
            hero.level = 20
            session.add(hero)
        session.commit()
        encounter = combat.start_encounter(session, campaign_id, [key], picked=True)
        session.commit()
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        assert json.loads(foe.resources_json)["enemy_key"] == key
        foe.max_hp = foe.current_hp = 5000
        session.add(foe)
        session.commit()
        for _ in range(6):
            combat._run_automatic_turns(session, encounter, [])
            session.commit()
            for item in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ):
                assert 0 <= item.current_hp <= max(item.max_hp, 1)

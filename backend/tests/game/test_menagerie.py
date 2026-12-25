"""Every creature of the 2024 rules: found by its name, and by its picture on the map."""

from __future__ import annotations

import json
import re

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Turn, WorldState
from dndllm26.game import combat
from dndllm26.game.book_2024 import blast_save
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import _enemy_template, _monster_target, assess_combat, stand_in
from dndllm26.game.menagerie import MENAGERIE
from dndllm26.game.monsters import MONSTERS, kind_of
from dndllm26.game.prompts import _enemy_guide, build_dm_prompt
from dndllm26.game.road import check_note, trouble_pending, whom_they_meet
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.wilds import _HOMES, LANDS, dwellers, land_of, on_the_road, who_walks
from tests.game.party import make_party
from tests.game.test_book_2024 import _c, _conds
from tests.game.test_ambush import Rolls


def test_the_referee_isnt_given_the_long_list() -> None:
    assert len(MENAGERIE) >= 210 and len(ENEMIES) >= 325
    assert not set(MENAGERIE) & set(ENEMY_GUIDE)
    listed = json.dumps(RollDecisionOutput.model_json_schema())
    assert '"goblin"' in listed and '"otyugh"' not in listed
    assert "otyugh" not in _enemy_guide("", 80, "An otyugh rises from the muck.")


@pytest.mark.parametrize(
    ("said", "key"),
    [
        ("Giant Crab", "giant_crab"), ("the otyugh", "otyugh"), ("Goblin Boss", "goblin_boss"),
        ("a dog", "mastiff"), ("Black Bear", "black_bear"), ("bear", "brown_bear"),
        ("Giant Spider", "giant_spider"), ("a spider", "giant_spider"), ("rat", "giant_rat"),
        ("Dire Wolf", "dire_wolf"), ("silver dragon", "young_silver_dragon"),
        ("old silver dragon", "adult_silver_dragon"), ("Ancient Red Dragon", "ancient_red_dragon"),
        ("red dragon", "young_dragon"), ("Kraken", "kraken"), ("the T-Rex", "tyrannosaurus_rex"),
        ("wererat", "wererat"), ("lycanthrope", "werewolf"), ("Pirate Captain", "pirate_captain"),
        ("Raven Vale", "bandit"), ("Captain Hawk", "bandit"), ("Goblin 2", "goblin"),
        ("three angry goats", "goat"), ("Swarm of Rats", "swarm_of_rats"), ("genie", "djinni"),
    ],
)  # fmt: skip
def test_names_find_the_creature(said: str, key: str) -> None:
    assert _enemy_template(said) == key


@pytest.mark.parametrize(
    ("move", "name", "many"),
    [
        ("I attack the horse", "Horse", False), ("I shoot the two giant wasps", "Giant Wasp", True),
        ("I attack the goats", "Goat", True), ("I charge at the otyugh", "Otyugh", False),
        ("I fight the pirates", "Pirate", True), ("I hit the black bear", "Black Bear", False),
        ("The horse whinnies as bandits attack", "Bandit", True),
        ("I ride my horse at the ogre and attack it", "Ogre", False),
        ("I ask the cat what it wants", "", False), ("I attack Raven", "", False),
    ],
)  # fmt: skip
def test_what_a_move_attacks(move: str, name: str, many: bool) -> None:
    assert _monster_target(move) == (name, many)


def test_the_name_decides_when_the_referee_could_only_pick_the_closest() -> None:
    fight = assess_combat(
        "I draw my rapier.", "The giant crab snaps at you and attacks.",
        model_enemy_keys=("giant_scorpion",), model_names=("Giant Crab",),
    )  # fmt: skip
    assert fight.starts and fight.enemy_keys == ("giant_crab",)
    known = assess_combat(
        "I attack Raven!", model_enemy_keys=("spy",), model_names=("Raven",), known_npcs=("Raven, a thief",)
    )  # fmt: skip
    assert known.enemy_keys == ("spy",)


def test_a_lesser_dragon_keeps_its_colour() -> None:
    assert stand_in("ancient_blue_dragon", 14) == "young_blue_dragon"
    assert stand_in("ancient_blue_dragon", 6) == "blue_dragon_wyrmling"
    assert stand_in("kraken", 5) in ENEMY_GUIDE and kind_of(stand_in("kraken", 5)) == "monstrosity"


def test_a_roar_is_held_off_with_the_mind_and_steam_with_the_body() -> None:
    assert blast_save("rakshasa") == "wisdom" and blast_save("dragon_turtle") == "constitution"
    assert blast_save("ancient_red_dragon") == "dexterity" == blast_save("mage")


def test_a_charge_knocks_you_down_and_an_ogre_zombie_wont_stay_down() -> None:
    hero, elk = _c("Hero", side="party", id=7), _c("elk")
    assert combat.minotaur_charge(elk, [], dice=Rolls(4)) == 4
    combat.trip(elk, hero, 20, [], dice=Rolls(20))
    assert "prone" in _conds(hero)
    other = _c("Hero", side="party", id=8)
    combat.trip(elk, other, 20, [], dice=Rolls(20))
    assert "prone" not in _conds(other)
    assert combat.undead_fortitude(_c("ogre_zombie"), 5, critical=False, dice=Rolls(15))


@pytest.mark.parametrize(
    "key", ["cat", "giant_toad", "marilith", "tarrasque", "swarm_of_bats", "couatl"]
)
def test_they_can_fight(engine, key: str) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        for one in session.exec(select(Character).where(Character.campaign_id == cid)).all():
            one.level, one.max_hp, one.current_hp = 20, 900, 900
            session.add(one)
        session.commit()
        encounter = combat.start_encounter(session, cid, [key], picked=True)
        foe = next(one for one in combat._combatants(session, encounter.id) if one.side == "enemy")
        assert foe.max_hp == MONSTERS[key].hp
        events: list[str] = []
        for _ in range(3):
            combat._run_automatic_turns(session, encounter, events)
        assert events


def test_every_land_has_its_own_and_all_of_them_exist() -> None:
    assert set(_HOMES) == set(LANDS)
    for land in LANDS:
        found = dwellers(land)
        assert len(found) >= 20 and set(found) <= set(ENEMIES), land
        for level in (1, 5, 12, 20):
            key, many = who_walks(land, [level], seed=f"{land}{level}")
            assert key in found and 1 <= many <= 2
            assert combat.ENEMY_COSTS.get(key, 1) <= max(1, level)


def test_the_land_is_read_from_the_story() -> None:
    assert land_of("I ride through the old forest", "city gate") == "forest"
    assert land_of("We set out north.", "a snowed-in pass, all ice") == "arctic"
    assert land_of("We set out.", "the king's road") == "grassland"


def test_what_is_met_reads_well_and_tells_no_numbers() -> None:
    for number in range(400):
        line = on_the_road(
            [LANDS[number % 11]], [1 + number % 20], seed=str(number), night=number % 3 == 0
        )
        assert re.match(r"(?:An? |Two |Three |Four )[a-z]", line), line
        assert "DC" not in line and "  " not in line and "None" not in line, line
    assert on_the_road(["forest"], [5], seed="7", avoid="spiders") == on_the_road(
        ["forest"], [5], seed="7", avoid="spiders"
    )
    assert not any(
        "spider" in on_the_road(["forest"], [5], seed=str(n), avoid="spiders") for n in range(200)
    )


def test_the_storyteller_is_told_who_is_on_the_road(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
        assert state is not None
        for number in range(8):
            session.add(
                Turn(campaign_id=cid, speaker="Player", content="I ride on through the forest.")
            )
            session.flush()
            session.add(Turn(campaign_id=cid, speaker="System", content=check_note(20, True)))
            session.commit()
            line = whom_they_meet(session, cid)
            assert trouble_pending(session, cid) and line == whom_they_meet(session, cid)
            context = build_campaign_context(session, cid, turn_limit=5)
            _system, user = build_dm_prompt(context, "I ride on through the forest.", [], "clean")
            assert (line in user) if line else ("Trouble on the road" in user), number
        session.add(Turn(campaign_id=cid, speaker="DM", content="It lets you pass."))
        session.commit()
        assert whom_they_meet(session, cid) == ""


def test_the_combat_table_knows_them_all() -> None:
    for key, monster in MENAGERIE.items():
        assert monster.guide == "" and len(monster.trait) < 130, key
        assert combat.ENEMY_COSTS[key] == monster.cost and isinstance(monster.lands, tuple), key
        assert Combatant and re.compile(monster.words)

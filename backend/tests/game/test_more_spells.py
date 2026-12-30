"""The rest of the 2024 spellbook: what each one does, in a fight and out of it."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, Combatant, FallenHero
from dndllm26.game import combat, guards
from dndllm26.game.allies import sheet_of
from dndllm26.game.casting import spell_options
from dndllm26.game.combat import _end_concentration, start_encounter
from dndllm26.game.guards import globed, new_round, out_of_reach, spared
from dndllm26.game.materials import MATERIALS
from dndllm26.game.path_fights import shrugs
from dndllm26.game.servants import count_servants
from dndllm26.game.spell_effects import cast, field_harm, standing_spells
from dndllm26.game.spell_states import add_state, away, conditions_of, defense, holds, ongoing_harm
from dndllm26.game.spells import SPELLS
from dndllm26.game.staff_magic import staff_numbers, true_strike_edge
from dndllm26.game.story_magic import at_work, cast_now, has_light
from dndllm26.game.story_spells import EVERY_SPELL
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import actions, begin, me
from tests.game.test_spells_in_fights import Table, _foes, _ready, foes_roll  # noqa: F401
from tests.game.test_story_magic import _party


def test_every_spell_with_a_price_is_a_spell() -> None:
    assert set(MATERIALS) <= set(EVERY_SPELL)
    assert len(EVERY_SPELL) >= 340


# --- Wards ----------------------------------------------------------------------------------------


def test_stoneskin_halves_blows_and_protection_from_energy_halves_fire(engine) -> None:
    """Both were cast, held and paid for, and did nothing at all."""
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "stoneskin")
        cast(c, None)
        assert combat._after_resistance(c.caster, 21) == 10
        c.key = "protection_from_energy"
        cast(c, None)
        assert combat._after_resistance(c.caster, 21) == 21  # one spell held at a time
        assert shrugs(c.caster, "fire") and not shrugs(c.caster, "psychic")
        add_state(c.caster, "fire_shield")
        add_state(c.caster, "mind_blank")
        assert shrugs(c.caster, "cold") and combat._shrugs_off(c.caster, "psychic")


def test_resistance_takes_the_edge_off_once_a_round(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "resistance")
        cast(c, None)
        assert spared(c.caster, 10, c.everyone, c.events, Table()) == 7
        assert spared(c.caster, 10, c.everyone, c.events, Table()) == 10
        new_round(c.everyone, c.events)
        assert spared(c.caster, 10, c.everyone, c.events, Table()) == 7


def _friend(session: Session, c) -> Combatant:
    friend = Combatant(
        encounter_id=c.encounter.id, name="Bo", side="party", lane="front", initiative=1, max_hp=30,
        current_hp=30, armor_class=14,
    )  # fmt: skip
    session.add(friend)
    session.flush()
    c.everyone.append(friend)
    return friend


def test_a_warding_bond_is_shared(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "warding_bond")
        friend = _friend(session, c)
        cast(c, None)  # on the friend, even if nobody was named
        assert "bonded" in conditions_of(friend) and "bonded" not in conditions_of(c.caster)
        assert defense(friend, 14) == 15
        before = c.caster.current_hp
        assert spared(friend, 11, c.everyone, c.events) == 5
        assert c.caster.current_hp == before - 5


def test_the_living_cant_touch_a_druid_in_a_shell(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre", "skeleton"], "antilife_shell")
        cast(c, None)
        ogre, bones = _foes(c)
        assert out_of_reach(ogre, c.caster, True, c.events)
        assert not out_of_reach(ogre, c.caster, False, c.events)
        assert not out_of_reach(bones, c.caster, True, c.events)


def test_a_globe_keeps_a_mages_blast_out(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["mage"], "globe_of_invulnerability", level=12)
        cast(c, None)
        mage = _foes(c)[0]
        assert globed(mage, c.caster) and not globed(c.caster, mage)


def test_an_aura_of_life_sets_a_fallen_friend_on_their_feet(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "aura_of_life")
        friend = _friend(session, c)
        cast(c, None)
        friend.current_hp, friend.death_failures = 0, 2
        new_round(c.everyone, c.events)
        assert (friend.current_hp, friend.death_failures) == (1, 0)
        assert "gets up with 1 HP" in c.events[-1]


def test_beacon_of_hope_makes_the_most_of_healing(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "beacon_of_hope", wisdom=16)
        cast(c, None)
        c.caster.current_hp = 1
        c.key = "cure_wounds"
        cast(c, c.caster)
        assert c.caster.current_hp == 1 + 16 + 3


def test_dispel_magic_and_protection_from_poison_free_a_friend(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "dispel_magic")
        friend = _friend(session, c)
        for state in ("paralyzed", "frightened", "blessed", "poisoned"):
            add_state(friend, state)
        cast(c, friend)
        assert conditions_of(friend) == {"blessed", "poisoned"}
        c.key = "protection_from_poison"
        cast(c, friend)
        assert conditions_of(friend) == {"blessed", "antivenom"} and shrugs(friend, "poison")


def test_minor_elementals_grow_with_the_slot(engine) -> None:
    from dndllm26.game.spell_states import blow_bonus

    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "conjure_minor_elementals")
        c.extra = 1
        cast(c, None)
        assert blow_bonus(c.caster, Table()) == 9  # 3d8, every die a 3


# --- Harm -----------------------------------------------------------------------------------------


def test_an_elemental_seizes_and_goes_on_hurting(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "conjure_elemental")
        ogre = _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 200
        cast(c, ogre)
        assert ogre.current_hp == 200 - 24 and "restrained" in conditions_of(ogre)
        assert holds(ogre)["restrained"]["types"]
        assert not ongoing_harm(ogre, c.events, Table())
        assert ogre.current_hp == 200 - 24 - 12


def test_a_hound_bites_one_foe_a_turn(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre", "ogre"], "faithful_hound")
        first, second = _foes(c)
        cast(c, first)
        assert first.current_hp == first.max_hp and "faithful_hound" in standing_spells(c.caster)

        def make(caster, key, facts):
            c.key = key
            return c

        field_harm(make, second, c.everyone)
        field_harm(make, first, c.everyone)
        assert second.current_hp == second.max_hp and first.current_hp == first.max_hp - 12


def test_a_storm_of_vengeance_brings_something_new_each_turn(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "storm_of_vengeance", level=17)
        ogre = _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 300
        cast(c, ogre)
        lost = [300 - ogre.current_hp]
        for _turn in range(5):
            before = ogre.current_hp
            field_harm(lambda *_a: c, ogre, c.everyone)
            lost.append(before - ogre.current_hp)
        assert lost == [6, 12, 30, 6, 3, 3]
        told = " ".join(c.events)
        assert "Acid rain" in told and "Hail" in told and "Freezing wind" in told


def test_ice_underfoot_does_no_harm_but_trips_again(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "sleet_storm")
        ogre = _foes(c)[0]
        cast(c, ogre)
        assert "prone" in conditions_of(ogre) and ogre.current_hp == ogre.max_hp
        ogre.conditions_json = "[]"
        field_harm(lambda *_a: c, ogre, c.everyone)
        assert "prone" in conditions_of(ogre) and ogre.current_hp == ogre.max_hp


def test_a_foe_in_a_sphere_is_out_of_the_fight_until_it_ends(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "resilient_sphere")
        ogre = _foes(c)[0]
        cast(c, ogre)
        assert away(ogre)
        _end_concentration(c.caster, c.everyone, c.events, "{spell} ends.")
        assert not away(ogre)


# --- Weapons --------------------------------------------------------------------------------------


def test_shillelagh_strikes_with_wisdom(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(
            session, ["ogre"], "quarterstaff", klass="Druid", level=5, wisdom=18, strength=8,
            resources={"cantrips": ["shillelagh"]},
        )  # fmt: skip
        assert staff_numbers(who) == (7, "1d10+4")
        mine = me(session, encounter)
        mine.conditions_json = json.dumps([*json.loads(mine.conditions_json), "shillelagh"])
        session.add(mine)
        session.commit()
        combat.refresh_hero_damage(session, encounter.id)
        session.refresh(mine)
        assert (mine.attack_bonus, mine.damage_formula) == (7, "1d10+4")


def test_true_strike_uses_the_casting_ability(engine) -> None:
    from dndllm26.game.spell_effects import smite_lands

    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "true_strike", intelligence=18, strength=8,
                   dexterity=10)  # fmt: skip
        assert true_strike_edge(c.character) == 4
        assert smite_lands(c, _foes(c)[0], critical=False) == 3  # 1d6 more at level 9
        c.level = 1
        assert smite_lands(c, _foes(c)[0], critical=False) == 0


# --- Servants -------------------------------------------------------------------------------------


def test_a_dragon_comes_and_goes_with_the_spell(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "summon_dragon")
        c.extra = 1
        cast(c, None)
        fighters = session.exec(
            select(Combatant).where(Combatant.encounter_id == c.encounter.id)
        ).all()
        dragon = next(item for item in fighters if item.name == "Draconic Spirit")
        assert (dragon.max_hp, dragon.armor_class, sheet_of(dragon)["swings"]) == (60, 20, 3)
        _end_concentration(c.caster, list(fighters), c.events, "{spell} ends.")
        assert dragon.defeated and "gone with the spell" in c.events[-2] + c.events[-1]


def test_objects_are_as_many_as_the_ability_is_strong(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "animate_objects", intelligence=18)
        cast(c, None)
        swarm = session.exec(select(Combatant).where(Combatant.name == "Swarm of Objects")).one()
        assert (swarm.max_hp, sheet_of(swarm)["swings"], swarm.damage_formula) == (40, 4, "1d4+3")


def test_the_raised_dead_fight_and_stay_down_when_they_fall(engine) -> None:
    with Session(engine) as session:
        cid, cleric = _party(session, ("Ash", "Cleric", 9, ["animate_dead"]), place="Old crypt")
        line = cast_now(session, cid, cleric.id, "animate_dead", slot_level=4)
        assert "3 skeletons rise to serve" in line
        encounter = start_encounter(session, cid, ["ogre"], picked=True)
        everyone = session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all()
        bones = [item for item in everyone if "skeleton" in item.name]
        assert len(bones) == 3 and all(item.side == "party" for item in bones)
        bones[0].current_hp, bones[0].defeated = 0, True
        count_servants(session, everyone)
        session.flush()
        assert [one["count"] for one in at_work(session, cid)] == [2]


def test_a_steed_stays_until_it_falls(engine) -> None:
    with Session(engine) as session:
        cid, paladin = _party(session, ("Ash", "Paladin", 5, ["find_steed"]), place="Old road")
        cast_now(session, cid, paladin.id, "find_steed")
        encounter = start_encounter(session, cid, ["ogre"], picked=True)
        steed = session.exec(select(Combatant).where(Combatant.name == "Otherworldly Steed")).one()
        assert (steed.max_hp, steed.armor_class, steed.damage_formula) == (25, 12, "1d8+2")
        everyone = session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all()
        steed.current_hp, steed.defeated = 0, True
        count_servants(session, everyone)
        assert at_work(session, cid) == []


# --- In the story ---------------------------------------------------------------------------------


def test_ruby_dust_is_used_up(engine) -> None:
    with Session(engine) as session:
        cid, cleric = _party(session, ("Ash", "Cleric", 5, ["continual_flame"]), place="Old crypt")
        cleric.inventory_json = '["40 gp"]'
        with pytest.raises(ConflictError, match="ruby dust worth 50 gp"):
            cast_now(session, cid, cleric.id, "continual_flame")
        cleric.inventory_json = '["60 gp"]'
        line = cast_now(session, cid, cleric.id, "continual_flame")
        assert "ruby dust worth 50 gp" in line and cleric.inventory_json == '["10 gp"]'
        assert has_light(session, cid)


def test_a_cleric_calls_a_friend_back(engine) -> None:
    with Session(engine) as session:
        cid, cleric = _party(session, ("Ash", "Cleric", 9, ["raise_dead"]), place="Old crypt")
        cleric.inventory_json = '["2000 gp"]'
        session.commit()
        with pytest.raises(ConflictError, match="nobody"):
            cast_now(session, cid, cleric.id, "raise_dead")
        session.rollback()
        assert "2000 gp" in cleric.inventory_json  # nothing is spent on it
        session.add(FallenHero(campaign_id=cid, name="Bo", role="companion", level=4,
                               sheet_json=json.dumps({"max_hp": 30, "strength": 14})))  # fmt: skip
        session.commit()
        line = cast_now(session, cid, cleric.id, "raise_dead")
        assert "Bo breathes again" in line and "a diamond worth 500 gp" in line
        back = session.exec(select(Character).where(Character.name == "Bo")).one()
        assert back.current_hp == 1 and "raised" in back.conditions_json
        assert session.exec(select(FallenHero)).all() == []


# --- What is offered ------------------------------------------------------------------------------


def _offered(
    session: Session, klass: str, known: list[str], *pack: str, level: int = 9
) -> set[str]:
    encounter, who = begin(
        session, ["ogre"], *pack, klass=klass, level=level, resources={"prepared": known},
    )  # fmt: skip
    everyone = list(
        session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    )
    return {
        one["id"] for one in spell_options(who, me(session, encounter), everyone, bonus_spent=False)
    }


def test_spells_that_would_do_nothing_are_left_out(engine) -> None:
    with Session(engine) as session:
        alone = _offered(session, "Cleric", ["warding_bond", "dispel_magic", "beacon_of_hope"])
        assert "beacon_of_hope" in alone and not {"warding_bond", "dispel_magic"} & alone


def test_stoneskin_needs_diamond_dust(engine) -> None:
    with Session(engine) as session:
        assert "stoneskin" not in _offered(session, "Druid", ["stoneskin"], "5 gp")
    with Session(engine) as session:
        assert "stoneskin" in _offered(session, "Druid", ["stoneskin"], "150 gp")


def test_new_spells_work_from_the_fight_panel(engine) -> None:
    """Cast through the whole machinery: the button, the dice, the log."""
    for klass, key, level in (
        ("Wizard", "summon_dragon", 9), ("Druid", "wind_wall", 9), ("Cleric", "aura_of_life", 9),
        ("Wizard", "dragons_breath", 5), ("Druid", "conjure_fey", 11), ("Sorcerer", "earthquake", 15),
        ("Cleric", "conjure_celestial", 13), ("Wizard", "true_polymorph", 17), ("Druid", "gust_of_wind", 3),
        ("Wizard", "expeditious_retreat", 3), ("Bard", "compulsion", 7), ("Wizard", "wall_of_ice", 11),
    ):  # fmt: skip
        with Session(engine) as session:
            encounter, _who = begin(session, ["ogre"], "dagger", klass=klass, level=level,
                                    resources={"prepared": [key], "spells_known": [key]})  # fmt: skip
            offered = actions(session, encounter)
            if key not in offered:  # known casters keep their list elsewhere
                continue
            ogre = next(one for one in session.exec(select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy")))  # fmt: skip
            target = ogre.id if offered[key]["target_type"] == "enemy" else None
            told = " ".join(_resolve(session, encounter, key, target))
            assert SPELLS[key].name in told or "calls" in told, (key, told)


def test_guards_leave_foes_alone(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "resistance")
        assert guards.spared(_foes(c)[0], 9, c.everyone, c.events) == 9

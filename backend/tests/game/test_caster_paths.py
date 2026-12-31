"""What casters' paths do in a fight and out of it, by the 2024 rules."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game import combat
from dndllm26.game.armor import armor_class_for, training_of
from dndllm26.game.casting import casting_by, spell_options
from dndllm26.game.caster_paths import (
    evades,
    evens_out,
    halves_weapons,
    lifts,
    lucky_save,
    nudged,
    slips_away,
    tandem,
)
from dndllm26.game.combat import encounter_detail
from dndllm26.game.edges import swing_edges
from dndllm26.game.path_acts import act, move_dice, offered
from dndllm26.game.class_features import class_card
from dndllm26.game.path_choices import choose, path_card, picks
from dndllm26.game.path_fights import (
    blow,
    hero_turn,
    keeps_up,
    landed,
    rescues,
    shrugs,
    softened,
    spoils,
    turned_aside,
    wipe_turn,
)
from dndllm26.game.path_magic import highest
from dndllm26.game.path_pools import left
from dndllm26.game.portents import foresee
from dndllm26.game.spell_effects import cast
from dndllm26.game.spell_lists import always_ready
from dndllm26.game.spell_states import add_state, conditions_of, defense, hold, holds, sheet_of
from dndllm26.game.spell_states import write
from dndllm26.game.surges import SURGES, surge, surge_after
from dndllm26.game.wild_shape import forms_for, leave_shape, take_shape
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_path_fights import _another, _friend, _set
from tests.game.test_spells_in_fights import Table


@pytest.fixture
def foes_roll(monkeypatch):
    """What foes roll on their saves: a 1 unless a test says otherwise."""
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _casting(scene, mine, who, key, *, slot=0):
    c = casting_by(scene.session, scene.encounter, mine, who, scene.everyone, key, scene.events,
                   roll=scene.roll)  # fmt: skip
    c.slot = slot
    return c


def _tell(scene) -> str:
    return " ".join(scene.events)


def _left(item, who, pool) -> int:
    return left(sheet_of(item), who, pool)


# --- Bards --------------------------------------------------------------------------------------


def test_cutting_words_turn_a_close_hit_and_blunt_a_sure_one(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Bard", "lore", 5, "dagger", charisma=16)
        assert turned_aside(scene, foe, mine, total=15, defense=14, natural=12)  # a d8 shows 3
        assert _left(mine, who, "inspiration") == 2
        assert softened(scene, foe, mine, 12, melee=True) == 12  # one reaction a round
        scene.used.clear()
        wipe_turn(scene.everyone)
        assert not turned_aside(scene, foe, mine, total=24, defense=14, natural=15)
        assert softened(scene, foe, mine, 12, melee=True) == 9
        assert "Cutting Words" in _tell(scene)


def test_magical_discoveries_are_the_bards_to_choose(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Bard", "lore", 6, "dagger")
        assert picks(who, "discoveries") == ["fireball", "spirit_guardians"]
        assert {"fireball", "spirit_guardians"} <= set(always_ready(who))
        options = path_card(who)["choices"][0]["options"]
        keys = {one["key"] for one in options}
        assert "healing_word" not in keys  # already the bard's own
        assert "wall_of_fire" not in keys  # level 4: not yet
        scene.encounter.status = "victory"
        session.commit()
        choose(session, who.campaign_id, who.id, "discoveries", ["fireball", "shield"])
        with pytest.raises(ConflictError, match="new level"):
            choose(session, who.campaign_id, who.id, "discoveries", ["shield", "haste"])


def test_peerless_skill_costs_nothing_when_it_isnt_enough(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Bard", "lore", 14, charisma=18)

        class Fives:
            def randint(self, _low: int, high: int) -> int:
                return min(5, high)

        assert lifts(who, 10, 15, dice=Fives()) == (5, "Peerless Skill")
        assert lifts(who, 9, 15, dice=Fives()) == (0, "")
        assert left(json.loads(who.resources_json), who, "inspiration") == 3
        assert lifts(who, 16, 15) == (0, "") and lifts(who, 5, None) == (0, "")


def test_valor_wears_armour_and_shares_its_courage(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Bard", "valor", 6, "longsword", "scale mail", "shield",
            dexterity=14, charisma=16,
        )  # fmt: skip
        assert {"medium", "shield"} <= training_of(who)
        assert armor_class_for(who) == 14 + 2 + 2
        assert combat._more_swings(session, mine) == 1
        friend = _friend(scene)
        add_state(friend, "inspired")
        sheet = sheet_of(friend)
        write(friend, {**sheet, "inspiration_die": "1d8", "inspired_by_valor": True})
        assert turned_aside(scene, foe, friend, total=14, defense=12, natural=11)
        assert "inspired" not in conditions_of(friend)


def test_battle_magic_follows_a_spell_with_a_blow(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "roll_formula", Table(d20=15))
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, _mine, _who, foe = _set(
            session, ["ogre"], "Bard", "valor", 14, "longsword", charisma=16
        )
        events = _resolve(session, scene.encounter, "vicious_mockery", foe.id)
        assert sum("Battle Magic" in line for line in events) == 2  # the cantrip's blow, and one


def test_a_dancing_bard_needs_no_armour(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Bard", "dance", 6, "dagger", dexterity=16, charisma=16
        )
        assert armor_class_for(who) == 16
        who.inventory_json = '["shield"]'
        assert armor_class_for(who) == 13
        assert _left(mine, who, "inspiration") == 2  # one set the pace as the fight began
        assert offered("inspiring_movement", who, mine, scene.everyone)
        lane = mine.lane
        act(scene, mine, who, "inspiring_movement", None, 0)
        assert mine.lane != lane and _left(mine, who, "inspiration") == 1
        assert tandem(scene) == 0  # the last die is kept
        before = foe.current_hp
        combat.inspired(scene, mine, who, mine)
        assert foe.current_hp < before or "misses" in _tell(scene)


def test_leading_evasion_covers_the_lane(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, _foe = _set(session, ["ogre"], "Bard", "dance", 14, "dagger")
        friend = _friend(scene)
        friend.lane = mine.lane
        assert evades(friend, scene.party())
        friend.lane = "front" if mine.lane == "back" else "back"
        assert not evades(friend, scene.party())


def test_glamour_dazzles_and_commands(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Bard", "glamour", 14, charisma=16)
        friend = _friend(scene)
        assert "mirror_image" in always_ready(who)
        assert move_dice("mantle_of_inspiration", who, mine) == "1d10"
        act(scene, mine, who, "mantle_of_inspiration", None, 4)
        assert sheet_of(mine)["temp_hp"] == sheet_of(friend)["temp_hp"] == 8
        assert not offered("majestic_command", who, mine, scene.everyone)
        act(scene, mine, who, "mantle_of_majesty", foe, 0)
        assert "commanded" in conditions_of(foe) and _left(mine, who, "majesty") == 0
        assert offered("majestic_command", who, mine, scene.everyone)
        act(scene, mine, who, "unbreakable_majesty", None, 0)
        assert turned_aside(scene, foe, mine, total=30, defense=12, natural=20)
        assert not turned_aside(scene, foe, mine, total=30, defense=12, natural=20)  # once a turn


def test_beguiling_magic_frightens_once_a_day(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Bard", "glamour", 3, charisma=16)
        cast(_casting(scene, mine, who, "mirror_image", slot=2), None)
        assert "frightened" in conditions_of(foe) and _left(mine, who, "beguiling") == 0


# --- Clerics ------------------------------------------------------------------------------------


def test_life_preserves_heals_itself_and_heals_the_most(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Cleric", "life", 6, wisdom=16)
        friend = _friend(scene, hp=40, now=3)
        mine.current_hp = 50
        assert offered("preserve_life", who, mine, scene.everyone)
        act(scene, mine, who, "preserve_life", None, 0)
        assert friend.current_hp == 20 and mine.current_hp == 50
        assert _left(mine, who, "divinity") == 2
        cast(_casting(scene, mine, who, "cure_wounds", slot=1), friend)
        assert friend.current_hp == 20 + 6 + 3 + 3 and mine.current_hp == 53
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Cleric", "life", 17, wisdom=16)
        friend = _friend(scene, hp=60, now=1)
        cast(_casting(scene, mine, who, "cure_wounds", slot=1), friend)
        assert friend.current_hp == 1 + 16 + 3 + 3


def test_war_guides_blows_and_strikes_again(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "roll_formula", Table(d20=15))
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", "war", 6, "mace", wisdom=16)
        friend = _friend(scene)
        assert rescues(scene, friend, scene.sheet(friend), foe, total=8, defense=11, natural=4)
        assert _left(mine, who, "divinity") == 2 and "Guided Strike" in _tell(scene)
        assert not nudged(scene, friend, foe, total=2, defense=20, natural=2)  # out of reach
        assert _left(mine, who, "war_priest") == 3
        foe.max_hp = foe.current_hp = 300
        act(scene, mine, who, "war_priest", foe, 0)
        assert _left(mine, who, "war_priest") == 2 and "War Priest" in _tell(scene)
        act(scene, mine, who, "blessing_of_the_shield", friend, 0)
        assert "aegis" in conditions_of(friend) and "concentrating" not in sheet_of(mine)
        act(scene, mine, who, "blessing_of_the_blade", foe, 0)
        assert "spiritual_weapon" in sheet_of(mine)["standing"]
        assert "concentrating" not in sheet_of(mine)


def test_an_avatar_of_battle_takes_half(engine) -> None:
    with Session(engine) as session:
        _scene, mine, _who, _foe = _set(session, ["ogre"], "Cleric", "war", 17, "mace")
        assert halves_weapons(mine) and combat._after_resistance(mine, 11) == 5


def test_the_light_burns_and_blinds(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", "light", 6, wisdom=16)
        friend = _friend(scene)
        assert spoils(scene, foe, friend) == "Warding Flare"
        assert sheet_of(friend)["temp_hp"] == 9 and _left(mine, who, "flare") == 2
        assert spoils(scene, foe, friend) == ""  # the reaction is spent
        assert move_dice("radiance_of_the_dawn", who, mine) == "2d10+6"
        act(scene, mine, who, "radiance_of_the_dawn", None, 17)
        assert foe.current_hp == foe.max_hp - 17


def test_flares_come_back_on_a_short_rest_from_level_six() -> None:
    from dndllm26.game.path_pools import short_rest

    def after(level: int) -> int:
        cleric = Character(
            campaign_id=1, name="Sol", role="protagonist", ancestry="Human", level=level,
            character_class="Cleric", max_hp=20, current_hp=20, armor_class=14, speed=30,
            strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=16, charisma=10,
            resources_json='{"subclass": "light"}',
        )  # fmt: skip
        sheet = {"subclass": "light", "path_used": {"flare": 3}}
        short_rest(sheet, cleric)
        return left(sheet, cleric, "flare")

    assert after(3) == 0 and after(6) == 3


def test_a_corona_makes_saves_harder(engine, foes_roll) -> None:
    from dndllm26.game.path_magic import rattles

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", "light", 17, wisdom=16)
        act(scene, mine, who, "corona_of_light", None, 0)
        assert rattles(_casting(scene, mine, who, "fireball"), foe)
        assert not rattles(_casting(scene, mine, who, "hold_person"), foe)


def test_a_double_gives_advantage_and_changes_places(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", "trickery", 6, "mace")
        friend = _friend(scene)
        assert not offered("transposition", who, mine, scene.everyone)
        act(scene, mine, who, "invoke_duplicity", None, 0)
        assert "Invoke Duplicity" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert "Invoke Duplicity" not in swing_edges(friend, foe, scene.everyone, melee=True)[0]
        lane = mine.lane
        act(scene, mine, who, "transposition", None, 0)
        assert mine.lane != lane


# --- Druids -------------------------------------------------------------------------------------


def test_a_beast_form_keeps_the_druids_own_hit_points(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Druid", None, 2, "leather armor")
        assert list(forms_for(who))[:4] == ["wolf", "rat", "spider", "riding_horse"]
        assert {"panther", "boar", "cat"} <= set(forms_for(who)) and "ape" not in forms_for(who)
        take_shape(mine, who, "wolf", scene.events)
        assert sheet_of(mine)["temp_hp"] == 2 and defense(mine, 15) == 12
        assert combat._weapon_formula(mine) == "1d6+2" and combat._swing_bonus(mine) == 4
        friend = _friend(scene)
        assert "Pack Tactics" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        friend.current_hp = 0
        assert "Pack Tactics" not in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        mine.current_hp = 0
        combat._stays_up(session, mine, scene.events, scene)
        assert "wild_shape" not in conditions_of(mine)


def test_fiercer_beasts_come_with_levels_and_the_moon(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Druid", "land", 8)
        assert "brown_bear" in forms_for(who) and "polar_bear" not in forms_for(who)
        assert "pteranodon" in forms_for(who)
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Druid", "moon", 6, wisdom=18)
        assert next(
            iter(forms_for(who))
        ) == "giant_constrictor_snake" and "polar_bear" in forms_for(who)
        take_shape(mine, who, "polar_bear", scene.events)
        assert sheet_of(mine)["temp_hp"] == 18 and defense(mine, 12) == 17
        assert combat._more_swings(session, mine) == 1
        assert combat._typed(session, mine, _foe, 10, "weapon_attack", []) == 10
        leave_shape(mine, scene.events)
        assert defense(mine, 12) == 12


def test_in_beast_form_there_are_no_hands_and_few_spells(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Druid", "land", 5, "healing potion", "quarterstaff"
        )
        take_shape(mine, who, "wolf", scene.events)
        session.add(mine)
        session.commit()
        ids = {a["id"] for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert {"weapon_attack", "leave_shape", "dodge"} <= ids
        assert not {"drink_potion", "wild_shape", "produce_flame", "healing_word"} & ids
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Druid", "moon", 5)
        take_shape(mine, who, "wolf", scene.events)
        keys = {one["id"] for one in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert "moonbeam" in keys and "healing_word" not in keys


def test_a_beasts_bite_knocks_down_and_poisons(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Druid", "moon", 14, wisdom=16)
        take_shape(mine, who, "dire_wolf", scene.events)
        assert blow(scene, mine, who, foe, action="weapon_attack", critical=False, so_far=5) == 6
        assert "Lunar Form" in _tell(scene)
        assert blow(scene, mine, who, foe, action="weapon_attack", critical=False, so_far=5) == 0
        landed(scene, mine, who, foe, action="weapon_attack", total=15)
        assert "prone" in conditions_of(foe)


def test_a_whole_turn_as_a_beast(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "roll_formula", Table(d20=15))
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        picked = {"path_picks": {"wild_form": ["wolf", "brown_bear"]}}
        scene, mine, who, foe = _set(session, ["ogre"], "Druid", "moon", 4, more=picked)
        events = _resolve(session, scene.encounter, "become:brown_bear", None)
        assert "becomes a brown bear" in " ".join(events)
        assert left(json.loads(who.resources_json), who, "shape") == 1
        from tests.game.test_magic_in_fights import _dice_put_away

        _dice_put_away(session)
        events = _resolve(session, scene.encounter, "weapon_attack", foe.id)
        assert foe.current_hp == foe.max_hp - 12  # a bite of 1d8+3 and a claw of 1d4+3, three a die


def test_moonlight_step_gives_an_opening(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Druid", "moon", 10, wisdom=16)
        act(scene, mine, who, "moonlight_step", None, 0)
        assert "Moonlight Step" in swing_edges(mine, foe, scene.everyone, melee=True)[0]


def test_the_land_decides_spells_and_wards(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Druid", "land", 10, wisdom=16,
            more={"path_picks": {"terrain": ["arid"]}},
        )  # fmt: skip
        assert {"fireball", "blur"} <= set(always_ready(who))
        assert "lightning_bolt" not in always_ready(who)
        assert shrugs(mine, "fire") and not shrugs(mine, "cold")
        mine.current_hp = 40
        assert move_dice("lands_aid", who, mine) == "3d6"
        act(scene, mine, who, "lands_aid", foe, 10)
        assert foe.current_hp == foe.max_hp - 10 and mine.current_hp == 50


def test_natures_sanctuary_shelters_everyone(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Druid", "land", 14, wisdom=16)
        friend = _friend(scene)
        act(scene, mine, who, "natures_sanctuary", None, 0)
        assert defense(friend, 12) == 14 and shrugs(friend, "lightning")


def test_the_sea_strikes_each_turn(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Druid", "sea", 10, wisdom=16)
        foe.max_hp = foe.current_hp = 60
        assert not offered("sea_wave", who, mine, scene.everyone)
        act(scene, mine, who, "wrath_of_the_sea", foe, 0)
        assert foe.current_hp == 60 - 9 and foe.lane == "back"
        assert offered("sea_wave", who, mine, scene.everyone)
        assert shrugs(mine, "cold") and "flying" in conditions_of(mine)
        foes_roll.d20 = 20
        act(scene, mine, who, "sea_wave", foe, 0)
        assert foe.current_hp == 51


def test_starry_forms(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Druid", "stars", 3, roll=Table(d20=15), wisdom=16
        )
        act(scene, mine, who, "starry_archer", foe, 0)
        assert foe.current_hp == foe.max_hp - 6 and offered(
            "starry_arrow", who, mine, scene.everyone
        )
        assert not offered("starry_chalice", who, mine, scene.everyone)  # already in a form
        assert "turn_chalice" not in combat.known_moves(who)  # level 10
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Druid", "stars", 10, wisdom=16)
        friend = _friend(scene, now=5)
        act(scene, mine, who, "starry_dragon", None, 0)
        assert "flying" in conditions_of(mine)
        write(mine, {**sheet_of(mine), "concentrating": {"label": "Bless", "condition": "blessed",
                                                         "targets": []}})  # fmt: skip
        assert combat.concentration_check(mine, 10, 0, scene.everyone, [], dice=_Ones())
        act(scene, mine, who, "turn_chalice", None, 0)
        assert "flying" not in conditions_of(mine)
        assert not offered("turn_archer", who, mine, scene.everyone)  # once a turn
        mine.current_hp = 50
        cast(_casting(scene, mine, who, "cure_wounds", slot=1), mine)
        assert friend.current_hp == 5 + 6 + 3


class _Ones:
    def randint(self, _low: int, _high: int) -> int:
        return 1


def test_guiding_bolts_are_free_for_the_stars(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Druid", "stars", 3, wisdom=16)
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["guiding_bolt"]["resource"] == "Free (Star Map) · 3 left"
        before = json.loads(who.resources_json).get("spell_slots")
        _resolve(session, scene.encounter, "guiding_bolt", foe.id)
        after = json.loads(who.resources_json)
        assert left(after, who, "star_map") == 2 and not after.get("slot_spent")
        assert before is None or after["spell_slots"] == before


def test_a_cosmic_omen_helps_or_hinders(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Druid", "stars", 6, wisdom=16, more={"omen": "weal"}
        )
        friend = _friend(scene)
        assert nudged(scene, friend, foe, total=10, defense=12, natural=5)
        assert not turned_aside(scene, foe, friend, total=13, defense=12, natural=9)
        scene.used.clear()
        wipe_turn(scene.everyone)
        write(mine, {**sheet_of(mine), "omen": "woe"})
        assert turned_aside(scene, foe, friend, total=13, defense=12, natural=9)
        assert _left(mine, who, "omen") == 1


# --- Sorcerers ----------------------------------------------------------------------------------


def test_a_dragons_blood_shows(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Sorcerer", "draconic", 14, dexterity=14, charisma=18
        )
        assert armor_class_for(who) == 16 and shrugs(mine, "fire")
        cast(_casting(scene, mine, who, "fire_bolt"), foe, landed=True, natural=12)
        assert foe.current_hp == foe.max_hp - (3 * 3 + 4)
        act(scene, mine, who, "dragon_wings", None, 0)
        assert offered("take_wing", who, mine, scene.everyone)
        act(scene, mine, who, "take_wing", None, 0)
        assert not offered("take_wing", who, mine, scene.everyone)  # once a turn
        assert combat.opportunity_attack(mine, scene.everyone, []) is None


def test_a_dragon_spirit_answers(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Sorcerer", "draconic", 18, charisma=18)
        act(scene, mine, who, "dragon_companion", None, 0)
        spirit = scene.everyone[-1]
        assert spirit.name == "Draconic Spirit" and spirit.max_hp == 50 and spirit.armor_class == 19
        assert not offered("dragon_companion", who, mine, scene.everyone)


def test_tides_of_chaos_bring_a_surge(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Sorcerer", "wild_magic", 3, charisma=16)
        surge_after(scene, mine, who)
        assert "Wild magic!" not in _tell(scene)  # a 10 on the d20
        act(scene, mine, who, "tides_of_chaos", None, 0)
        assert "Tides of Chaos" in swing_edges(mine, foe, scene.everyone, melee=False)[0]
        assert not offered("tides_of_chaos", who, mine, scene.everyone)
        cast(_casting(scene, mine, who, "magic_missile", slot=1), foe)
        assert "Wild magic!" in _tell(scene) and _left(mine, who, "tides") == 1


@pytest.mark.parametrize("which", range(len(SURGES)))
def test_every_surge_can_happen(engine, foes_roll, which) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre", "orc"], "Sorcerer", "wild_magic", 5)
        mine.current_hp = 20
        scene.roll = Table(d20=12, rest=which + 1)
        surge(scene, mine, who)
        session.commit()
        assert SURGES[which].line.format(hero=mine.name) in _tell(scene)
        assert encounter_detail(session, who.campaign_id)["status"] in {"active", "victory"}


def test_a_surge_can_be_steered(engine) -> None:
    from dndllm26.game.surges import best_surge

    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre", "orc"], "Sorcerer", "wild_magic", 18)
        mine.current_hp = 5
        act(scene, mine, who, "tamed_surge", None, 0)
        assert _left(mine, who, "tamed") == 0
        best_surge(scene, mine, who)
        assert "potted plant" not in _tell(scene)


def test_a_potted_plant_takes_it_twice_over(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, _foe = _set(session, ["ogre"], "Sorcerer", "wild_magic", 3)
        add_state(mine, "plant")
        assert combat.ward_absorb(mine, 7, []) == 14
        wipe_turn(scene.everyone)
        assert combat.ward_absorb(mine, 7, []) == 7
        add_state(mine, "proof")
        assert combat.ward_absorb(mine, 7, []) == 3


def test_bend_luck_works_both_ways(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Sorcerer", "wild_magic", 6, charisma=16)
        assert nudged(scene, mine, foe, total=10, defense=12, natural=6)
        assert _left(mine, who, "sorcery") == 5
        scene.used.clear()
        wipe_turn(scene.everyone)
        assert turned_aside(scene, foe, mine, total=14, defense=13, natural=9)


def test_psionic_sorcery_pays_with_points(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Sorcerer", "aberrant", 6, charisma=16,
            more={"spell_slots": {"1": 0, "2": 0, "3": 0}},
        )  # fmt: skip
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["hunger_of_hadar"]["resource"] == "3 sorcery points · 6 left"
        assert "fireball" not in options
        _resolve(session, scene.encounter, "dissonant_whispers", foe.id)
        assert left(json.loads(who.resources_json), who, "sorcery") == 5
        assert shrugs(mine, "psychic")


def test_space_folds_and_the_body_changes(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Sorcerer", "aberrant", 18, charisma=16)
        mine.lane = "front"
        act(scene, mine, who, "implosion", None, 16)
        assert foe.current_hp == foe.max_hp - 16 and mine.lane == "back"
        assert offered("implosion", who, mine, scene.everyone)  # five points the next time
        act(scene, mine, who, "implosion", None, 16)
        assert _left(mine, who, "sorcery") == 13
        act(scene, mine, who, "revelation", None, 0)
        assert "flying" in conditions_of(mine) and _left(mine, who, "sorcery") == 12


def test_clockwork_sets_the_scales_straight(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Sorcerer", "clockwork", 18, charisma=16)
        friend = _friend(scene, now=4)
        good = ["Prone"]
        evens_out(scene, friend, good)
        assert good == [] and _left(mine, who, "balance") == 2
        assert move_dice("bastion_of_law", who, mine) == "5d8"
        act(scene, mine, who, "bastion_of_law", friend, 15)
        assert combat.ward_absorb(friend, 20, []) == 5 and _left(mine, who, "sorcery") == 13
        act(scene, mine, who, "trance_of_order", None, 0)
        good = ["Prone"]
        evens_out(scene, mine, good)
        assert good == []
        assert nudged(scene, mine, foe, total=8, defense=12, natural=5)  # the 5 is a 10
        assert not nudged(scene, mine, foe, total=8, defense=19, natural=5)
        add_state(friend, "poisoned")
        act(scene, mine, who, "cavalcade", None, 0)
        assert friend.current_hp == friend.max_hp and "poisoned" not in conditions_of(friend)


# --- Warlocks -----------------------------------------------------------------------------------


def test_the_fiend_hurls_a_foe_through_hell(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["hill_giant"], "Warlock", "fiend", 14, charisma=18,
            more={"path_picks": {"resilience": ["cold"]}},
        )  # fmt: skip
        assert shrugs(mine, "cold") and not shrugs(mine, "fire")
        act(scene, mine, who, "hurl_through_hell", None, 0)
        cast(_casting(scene, mine, who, "eldritch_blast"), foe, landed=True, natural=12)
        assert "comes back a moment later, 24 psychic" in _tell(scene)
        assert "stunned" in conditions_of(foe) and "hellbound" not in conditions_of(mine)


def test_dark_ones_own_luck_saves(engine) -> None:
    with Session(engine) as session:
        _scene, mine, who, _foe = _set(session, ["ogre"], "Warlock", "fiend", 6, charisma=16)
        assert lucky_save(mine, 9) == 0  # hardly worth it
        assert lucky_save(mine, 3) >= 1 and _left(mine, who, "own_luck") == 2


def test_the_fey_step_sideways(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "archfey", 6, charisma=16)
        friend = _friend(scene)
        mine.lane = "front"
        act(scene, mine, who, "taunting_step", None, 0)
        assert mine.lane == "back" and _left(mine, who, "fey_steps") == 2
        assert "Taunting Step" in swing_edges(foe, friend, scene.everyone, melee=True)[1]
        assert "Taunting Step" not in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        act(scene, mine, who, "refreshing_step", None, 7)
        assert sheet_of(mine)["temp_hp"] == 7 and mine.lane == "front"
        mine.current_hp = 20
        slips_away(scene, mine, 45)
        assert mine.lane == "back" and "vanished" in conditions_of(mine)
        assert combat.enemy_target(foe, [mine, friend]) is friend
        wipe_turn(scene.everyone)
        assert "vanished" not in conditions_of(mine)


def test_beguiling_defenses_and_bewitching_magic(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "archfey", 14, charisma=16)
        assert softened(scene, foe, mine, 20, melee=True) == 10
        assert foe.current_hp == foe.max_hp - 10
        mine.lane = "front"
        cast(_casting(scene, mine, who, "mirror_image", slot=5), None)
        assert mine.lane == "back"


def test_a_celestial_heals_and_avenges(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "celestial", 14, charisma=16)
        friend = _friend(scene, now=12)
        assert _left(mine, who, "healing_light") == 15
        assert move_dice("healing_light", who, mine, scene.everyone) == "3d6"
        act(scene, mine, who, "healing_light", friend, 8)
        assert friend.current_hp == 20 and _left(mine, who, "healing_light") == 12
        friend.current_hp = 0
        keeps_up(scene, friend)
        assert friend.current_hp == 10 and "blinded" in conditions_of(foe)
        assert foe.current_hp == foe.max_hp - 9
        friend.current_hp = 0
        keeps_up(scene, friend)
        assert friend.current_hp == 0


def test_a_radiant_soul_burns_brighter(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "celestial", 6, charisma=16)
        cast(_casting(scene, mine, who, "sacred_flame"), foe, total=6)
        assert foe.max_hp - foe.current_hp in {0, 9} and shrugs(mine, "radiant")


def test_a_patrons_watch_over_a_rest(engine) -> None:
    from dndllm26.game.progression import celestial_comforts

    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Warlock", "celestial", 10, charisma=16)
        friend = scene.sheet(_friend(scene))
        assert celestial_comforts([who, friend])
        assert json.loads(who.resources_json)["temp_hp"] == 13
        assert json.loads(friend.resources_json)["temp_hp"] == 8


def test_the_old_one_reads_minds(engine, foes_roll) -> None:
    from dndllm26.game.path_magic import rattles

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "great_old_one", 14, charisma=16)
        act(scene, mine, who, "clairvoyant_combatant", foe, 0)
        assert "Clairvoyant Combatant" in swing_edges(mine, foe, scene.everyone, melee=False)[0]
        assert "Clairvoyant Combatant" in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        assert "hex" in always_ready(who)
        hold(foe, "marked", by=mine.id, label="Hex")
        assert rattles(_casting(scene, mine, who, "hold_person"), foe)
        act(scene, mine, who, "create_thrall", None, 0)
        thrall = scene.everyone[-1]
        assert thrall.name == "Aberrant Spirit" and sheet_of(thrall)["temp_hp"] == 17


def test_psychic_spells_get_past_resistance(engine) -> None:
    from dndllm26.game.spell_effects import types_of

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Warlock", "great_old_one", 3)
        c = _casting(scene, mine, who, "hellish_rebuke")
        assert types_of(c, foe) == ("fire",)
        write(foe, {"enemy_key": "hell_hound"})
        assert types_of(c, foe) == ("psychic",)


# --- Wizards ------------------------------------------------------------------------------------


def test_potent_cantrips_and_empowered_spells(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Wizard", "evocation", 3, intelligence=16)
        cast(_casting(scene, mine, who, "fire_bolt"), foe, landed=False, natural=5)
        assert foe.current_hp == foe.max_hp - 1 and "grazes" in _tell(scene)
        foes_roll.d20 = 20
        cast(_casting(scene, mine, who, "acid_splash"), foe, total=8)
        assert foe.current_hp == foe.max_hp - 5
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Wizard", "evocation", 10, intelligence=18)
        cast(_casting(scene, mine, who, "fire_bolt"), foe, landed=True, natural=12)
        assert foe.current_hp == foe.max_hp - 10


def test_overchannel_does_the_most_and_burns_later(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["fire_giant"], "Wizard", "evocation", 14, intelligence=18
        )
        foe.max_hp = foe.current_hp = 500
        act(scene, mine, who, "overchannel", None, 0)
        cast(_casting(scene, mine, who, "lightning_bolt", slot=3), foe, total=20)
        assert foe.current_hp == 500 - (48 + 4) and mine.current_hp == 60
        act(scene, mine, who, "overchannel", None, 0)
        cast(_casting(scene, mine, who, "lightning_bolt", slot=3), foe, total=20)
        assert mine.current_hp == 60 - 6 * 3
        assert highest("8d6+3") == 51 and highest("=12") == 12 and highest("1d10-1") == 9


def test_the_arcane_ward_lasts_and_leaps(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Wizard", "abjuration", 6, intelligence=16)
        assert combat.ward_absorb(mine, 10, scene.events) == 0  # 15 in all
        assert sheet_of(mine)["arcane_ward"] == 5
        cast(_casting(scene, mine, who, "mage_armor", slot=1), None)
        assert sheet_of(mine)["arcane_ward"] == 7
        friend = _friend(scene)
        assert softened(scene, foe, friend, 9, melee=True) == 2
        combat._clear_encounter_conditions(session, scene.encounter)
        assert sheet_of(mine)["arcane_ward"] == 0


def test_portents_settle_a_foes_save(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Wizard", "divination", 3, more={"portents": [17, 2]}
        )
        act(scene, mine, who, "portent", foe, 0)
        assert sheet_of(mine)["portents"] == [17] and holds(foe)["foretold"]["amount"] == 2
        assert not offered("portent", who, mine, scene.everyone)  # once a turn
        cast(_casting(scene, mine, who, "hold_monster"), foe)
        assert "paralyzed" in conditions_of(foe) and "foretold" not in conditions_of(foe)


def test_the_sheet_says_what_the_day_has_brought(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(
            session, ["ogre"], "Wizard", "divination", 3, more={"portents": [17, 2]}
        )
        assert path_card(who)["notes"] == ["Portents: 17, 2"]
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(
            session, ["ogre"], "Wizard", "abjuration", 3, intelligence=16, more={"arcane_ward": 4}
        )
        assert path_card(who)["notes"] == ["Arcane Ward: 4 of 9"]


def test_a_new_day_brings_new_visions(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Wizard", "divination", 14)
        assert "dreams of what's to come" in foresee(who, dice=_Ones())
        assert json.loads(who.resources_json)["portents"] == [1, 1, 1]


def test_expert_divination_gives_back_a_lower_slot(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Wizard", "divination", 6, more={"spell_slots": {"1": 1, "2": 2}}
        )
        cast(_casting(scene, mine, who, "mind_spike", slot=2), foe)
        assert sheet_of(mine)["spell_slots"]["1"] == 2


def test_an_illusionists_tricks(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Wizard", "illusion", 14, intelligence=16)
        act(scene, mine, who, "phantasmal_creature", None, 0)
        assert scene.everyone[-1].max_hp == 15
        assert turned_aside(scene, foe, mine, total=30, defense=12, natural=20)
        assert not turned_aside(scene, foe, mine, total=30, defense=12, natural=20)
        cast(_casting(scene, mine, who, "blur", slot=2), None)
        assert defense(mine, 12) == 14


def test_wild_magic_knits_wounds_each_turn(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, _foe = _set(session, ["ogre"], "Sorcerer", "wild_magic", 3)
        add_state(mine, "knitting")
        mine.current_hp = 10
        hero_turn(scene, mine)
        assert mine.current_hp == 15


def test_a_druid_without_a_path_has_a_form_to_choose(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Druid", None, 2)
        assert path_card(who) is None
        card = {one["key"]: one for one in class_card(who)["choices"]}
        assert card["wild_form"]["chosen"] == ["wolf", "rat", "spider", "riding_horse"]
        scene.encounter.status = "victory"
        session.commit()
        choose(session, who.campaign_id, who.id, "wild_form", ["panther"])
        assert picks(who, "wild_form") == ["panther", "wolf", "rat", "spider"]
        with pytest.raises(ValidationError):
            choose(session, who.campaign_id, who.id, "wild_form", ["mammoth"])


def test_two_orcs_share_an_area(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Druid", "land", 3, wisdom=16)
        other = _another(scene)
        act(scene, mine, who, "lands_aid", foe, 6)
        assert foe.current_hp == other.current_hp == 9

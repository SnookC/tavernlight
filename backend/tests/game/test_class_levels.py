"""What each class gains from level 1 to 20, by the 2024 rules."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game import combat
from dndllm26.game.armor import training_of
from dndllm26.game.between import acts_for, perform
from dndllm26.game.casting import spell_options
from dndllm26.game.class_features import FEATURES, class_card, gained_at, settle_grants
from dndllm26.game.class_fights import (
    deflected,
    lifts,
    mighty,
    missed,
    rages_on,
    rouse,
    second_try,
    slippery,
    traits_of,
    turns_a_miss,
)
from dndllm26.game.edges import swing_edges
from dndllm26.game.path_acts import act, move_dice, offered
from dndllm26.game.path_choices import choose, picks, swaps_left
from dndllm26.game.path_fights import blow, landed, note_turn, wipe_turn
from dndllm26.game.path_pools import left
from dndllm26.game.saves import trained_saves
from dndllm26.game.skills import skill_bonus
from dndllm26.game.spell_effects import cast, marked_bonus
from dndllm26.game.spell_lists import always_ready, cantrip_places, open_list
from dndllm26.game.spell_states import add_state, conditions_of, hold, sheet_of, write
from dndllm26.game.weapons import proficient_with, weapon_ability
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_caster_paths import _casting
from tests.game.test_path_fights import _another, _friend, _set
from tests.game.test_spells_in_fights import Table


@pytest.fixture
def foes_roll(monkeypatch):
    """What foes roll on their saves: a 1 unless a test says otherwise."""
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _tell(scene) -> str:
    return " ".join(scene.events)


def _left(item, who, pool) -> int:
    return left(sheet_of(item), who, pool)


def _hit(scene, mine, who, foe, action="weapon_attack", rider="", so_far=5):
    more = blow(scene, mine, who, foe, action=action, critical=False, so_far=so_far, rider=rider)
    landed(scene, mine, who, foe, action=action, total=20, rider=rider)
    return more


# --- The card -------------------------------------------------------------------------------------


def test_every_class_has_something_at_every_stage(engine) -> None:
    from dndllm26.game.catalog import CLASSES

    assert set(FEATURES) == set(CLASSES)
    for klass, features in FEATURES.items():
        levels = [level for level, _name, _text in features]
        assert levels == sorted(levels) and levels[0] == 1 and 18 <= levels[-1] <= 20, klass
        assert (19, "Epic boon") in {(level, name) for level, name, _text in features}
    assert gained_at("Rogue", 13, 14) == ["Devious Strikes"]
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Rogue", None, 5)
        card = class_card(who)
        assert card["name"] == "Rogue features"
        reached = {one["name"] for one in card["features"] if one["reached"]}
        assert "Cunning Strike" in reached and "Devious Strikes" not in reached


# --- Barbarians -----------------------------------------------------------------------------------


def test_a_brutal_strike_gives_up_the_advantage(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", None, 9, "greataxe")
        entry = combat.COMBAT_ACTIONS["brutal_drive"]
        add_state(foe, "blinded")
        assert combat.attack_edges("brutal_drive", entry, who, mine, foe, scene.everyone)[0] == []
        assert offered("brutal_drive", who, mine, scene.everyone)
        assert "brutal_stagger" not in combat.known_moves(who)
        assert _hit(scene, mine, who, foe, rider="brutal_drive") == 3 and foe.lane == "back"
        _hit(scene, mine, who, foe, rider="brutal_hobble")
        assert {"slowed", "jolted"} <= conditions_of(foe)


def test_later_brutal_strikes_stagger_and_sunder(engine, foes_roll) -> None:
    from dndllm26.game.bosses import _foe_save_roll
    from dndllm26.game.spell_states import attack_shift

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", None, 17, "greataxe")
        assert _hit(scene, mine, who, foe, rider="brutal_stagger") == 6
        assert "staggered" in conditions_of(foe) and "slowed" in conditions_of(foe)
        _foe_save_roll(foe, None, "wisdom")
        assert "staggered" not in conditions_of(foe)
        _hit(scene, mine, who, foe, rider="brutal_sunder")
        friend = _friend(scene)
        assert attack_shift(mine, foe) == 0
        assert attack_shift(friend, foe) == 5 and attack_shift(friend, foe) == 0


def test_a_relentless_rage_gets_harder_to_keep_up(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, _foe = _set(
            session, ["ogre"], "Barbarian", None, 11, roll=Table(d20=10), constitution=16
        )
        mine.current_hp = 0
        assert not rages_on(scene, mine)
        add_state(mine, "raging")
        assert rages_on(scene, mine) and mine.current_hp == 22  # 10 + 3 + 4 against 10
        assert rages_on(scene, mine) and not rages_on(scene, mine)  # 15, then 20


def test_rages_come_back_and_strength_holds(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Barbarian", None, 18, more={"class_uses": {"rage": 0}}, strength=20
        )
        assert _left(mine, who, "rage") == 6 and _left(mine, who, "persistence") == 0
        assert mighty(who, "Strength", "Athletics", 12) == 8
        assert mighty(who, "Dexterity", "Stealth", 12) == 0
        assert not offered("instinctive_pounce", who, mine, scene.everyone)
        note_turn(mine, "raged")
        lane = mine.lane
        act(scene, mine, who, "instinctive_pounce", None, 0)
        assert mine.lane != lane


# --- Bards ----------------------------------------------------------------------------------------


def test_a_bards_later_gifts(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Bard", None, 5, charisma=16,
            more={"class_uses": {"bardic_inspiration": 0}, "spell_slots": {"1": 1, "2": 3}},
        )  # fmt: skip
        act(scene, mine, who, "font_of_inspiration", None, 0)
        assert _left(mine, who, "inspiration") == 1
        assert sheet_of(mine)["spell_slots"]["1"] == 0
        assert "fireball" not in open_list(who)
        who.level = 10
        assert "fireball" in open_list(who) and "fire_bolt" not in open_list(who)
        who.level = 20
        assert {"power_word_heal", "power_word_kill"} <= set(always_ready(who))
    with Session(engine) as session:
        _scene, mine, who, _foe = _set(
            session, ["ogre"], "Bard", None, 18, charisma=16,
            more={"class_uses": {"bardic_inspiration": 0}},
        )  # fmt: skip
        assert _left(mine, who, "inspiration") == 2


# --- Clerics and druids ---------------------------------------------------------------------------


def test_divine_and_primal_orders(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Cleric", None, 1, wisdom=16)
        assert "heavy" in training_of(who) and proficient_with(who, "longsword")
        known = cantrip_places(who)
        scene.encounter.status = "victory"
        session.commit()
        choose(session, who.campaign_id, who.id, "divine_order", ["thaumaturge"])
        assert "heavy" not in training_of(who) and cantrip_places(who) == known + 1
        who.skills_json = "[]"
        assert skill_bonus(who, "Religion") == (who.intelligence - 10) // 2 + 3
        with pytest.raises(ConflictError, match="for good"):
            choose(session, who.campaign_id, who.id, "divine_order", ["protector"])


def test_blessed_strikes_and_elemental_fury(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", None, 7, "mace", wisdom=16)
        cast(_casting(scene, mine, who, "sacred_flame"), foe, total=8)
        assert foe.max_hp - foe.current_hp in {0, 11}
        assert _hit(scene, mine, who, foe) == 0
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Cleric", None, 14, "mace", wisdom=16,
            more={"path_picks": {"blessed_strikes": ["divine_strike"]}},
        )  # fmt: skip
        assert _hit(scene, mine, who, foe) == 6 and _hit(scene, mine, who, foe) == 0
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Druid", None, 7, wisdom=16,
            more={"path_picks": {"elemental_fury": ["primal_strike"]}},
        )  # fmt: skip
        assert _hit(scene, mine, who, foe) == 3 and "Primal Strike" in _tell(scene)


def test_divine_intervention_brings_any_cleric_spell(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Cleric", None, 10, wisdom=16,
            more={"prepared": ["bless"], "spell_slots": {str(level): 0 for level in range(1, 6)}},
        )  # fmt: skip
        assert offered("divine_intervention", who, mine, scene.everyone)
        act(scene, mine, who, "divine_intervention", None, 0)
        who.resources_json = mine.resources_json
        session.add(mine)
        session.commit()
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["flame_strike"]["resource"] == "Free (Divine Intervention)"
        _resolve(session, scene.encounter, "flame_strike", foe.id)
        assert "intervening" not in conditions_of(mine) and _left(mine, who, "intervention") == 0


def test_a_spark_can_burn(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Cleric", None, 13, wisdom=16)
        assert move_dice("divine_spark_burn", who, mine) == "3d8+3"
        act(scene, mine, who, "divine_spark_burn", foe, 14)
        assert foe.current_hp == foe.max_hp - 14


def test_wild_resurgence_trades_both_ways(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Druid", None, 5,
            more={"class_uses": {"wild_shape": 0}, "spell_slots": {"1": 1, "2": 3, "3": 2}},
        )  # fmt: skip
        act(scene, mine, who, "wild_resurgence", None, 0)
        assert _left(mine, who, "shape") == 1
        act(scene, mine, who, "resurgent_slot", None, 0)
        assert _left(mine, who, "shape") == 0 and sheet_of(mine)["spell_slots"]["1"] == 1
        assert not offered("resurgent_slot", who, mine, scene.everyone)


# --- Fighters and monks ---------------------------------------------------------------------------


def test_a_fighter_thinks_and_tries_again(engine) -> None:
    class Eights:
        def randint(self, _low: int, high: int) -> int:
            return min(8, high)

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Fighter", None, 13, "longsword",
            more={"class_uses": {"second_wind": 2}},
        )  # fmt: skip
        assert lifts(who, 8, 15, 5, dice=Eights()) == (8, "Tactical Mind")
        assert lifts(who, 5, 15, 5, dice=Eights()) == (0, "")
        assert second_try(mine, 0, 20, scene.events, dice=Eights())  # 8 and level 13
        assert second_try(mine, 0, 20, scene.events, dice=Eights())
        assert not second_try(mine, 0, 20, scene.events, dice=Eights())  # twice a day
        missed(scene, mine, foe)
        assert "Studied Attacks" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        _hit(scene, mine, who, foe)
        assert "Studied Attacks" not in swing_edges(mine, foe, scene.everyone, melee=True)[0]


def test_a_tactical_master_picks_the_mastery(engine) -> None:
    from dndllm26.game.masteries import weapon_mastery

    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(
            session, ["ogre"], "Fighter", None, 9, "greataxe",
            more={"path_picks": {"tactical_master": ["slow"]}},
        )  # fmt: skip
        assert weapon_mastery(who) == ("greataxe", "slow")


def test_a_monk_turns_blows_and_sends_them_back(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _set(session, ["ogre"], "Monk", None, 5, dexterity=16)
        assert deflected(scene, foe, mine, 20) == 20 - 3 - 3 - 5
        assert deflected(scene, foe, mine, 20) == 20  # once a round
        scene.used.clear()
        wipe_turn(scene.everyone)
        assert deflected(scene, foe, mine, 9) == 0
        assert foe.current_hp == foe.max_hp - (3 * 2 + 3)
        assert _left(mine, _who, "focus") == 4


def test_stunning_strikes_cost_focus_and_open_even_the_tough(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Monk", None, 5, wisdom=16)
        note_turn(mine, "stunning")
        _hit(scene, mine, who, foe, rider="stunning_strike")
        assert "stunned" in conditions_of(foe) and _left(mine, who, "focus") == 4
        _hit(scene, mine, who, foe)
        assert _left(mine, who, "focus") == 4  # only the first hit
        foe.conditions_json = "[]"
        foes_roll.d20 = 20
        note_turn(mine, "stunning")
        _hit(scene, mine, who, foe, rider="stunning_strike")
        assert conditions_of(foe) == {"lit"}


def test_a_monk_finds_focus_as_a_fight_begins(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Monk", None, 15, more={"class_uses": {"flurry_of_blows": 2}}
        )
        assert _left(mine, who, "focus") == 15 and _left(mine, who, "metabolism") == 0
        write(mine, {**sheet_of(mine), "class_uses": {"flurry_of_blows": 1}})
        rouse(scene)
        assert _left(mine, who, "focus") == 4
        assert "charisma" in trained_saves(who)
        assert "superior_defense" not in combat.known_moves(who)
        who.level = 18
        assert "superior_defense" in combat.known_moves(who)


# --- Paladins, rangers and rogues -----------------------------------------------------------------


def test_paladins_shine_and_abjure(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre", "orc"], "Paladin", None, 11, "longsword", charisma=16
        )
        assert _hit(scene, mine, who, foe) == 3
        act(scene, mine, who, "abjure_foes", None, 0)
        assert all("abjured" in conditions_of(one) for one in scene.foes())
        assert "Cowering" in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        from dndllm26.game.spell_states import strike

        strike(foe, 1)
        assert "abjured" not in conditions_of(foe)


def test_the_first_smite_of_the_day_is_free(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Paladin", None, 2, "longsword")
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["divine_smite"]["resource"] == "Free once a day"
        _resolve(session, scene.encounter, "divine_smite", foe.id, hit=False)
        assert left(json.loads(who.resources_json), who, "smite") == 1  # a miss costs nothing


def test_touch_restores(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Paladin", None, 14, "longsword")
        mine.current_hp = 40
        add_state(mine, "poisoned")
        add_state(mine, "blinded")
        session.add(mine)
        session.commit()
        _resolve(session, scene.encounter, "lay_on_hands", mine.id)
        assert mine.current_hp == 60 and not {"poisoned", "blinded"} & conditions_of(mine)
        assert sheet_of(mine)["class_uses"]["lay_on_hands"] == 70 - 20 - 10


def test_rangers_marks_and_veils(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Ranger", None, 20, "longbow", wisdom=16)
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["hunters_mark"]["resource"] == "Free (Favored Enemy) · 6 left"
        hold(foe, "marked", by=mine.id, label="Hunter's Mark")
        assert "Precise Hunter" in swing_edges(mine, foe, scene.everyone, melee=False)[0]
        table = Table()
        assert marked_bonus(mine, foe, table) == 3 and table.asked == ["1d10"]
        write(mine, {**sheet_of(mine), "concentrating": {
            "label": "Hunter's Mark", "condition": "marked", "targets": [foe.id],
            "spell": "hunters_mark"}})  # fmt: skip
        assert combat.concentration_check(mine, 50, -5, scene.everyone, [])
        act(scene, mine, who, "natures_veil", None, 0)
        assert "Can't see them" in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        assert _left(mine, who, "natures_veil") == 2


def test_two_effects_with_one_sneak_attack(engine, monkeypatch, foes_roll) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    monkeypatch.setattr(combat, "roll_formula", Table(d20=1))
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Rogue", None, 11, "rapier", dexterity=18)
        foe.max_hp = foe.current_hp = 200
        mine.lane = "front"
        add_state(mine, "hidden")
        session.add_all([foe, mine])
        session.commit()
        detail = combat.encounter_detail(session, who.campaign_id)
        trip = next(a for a in detail["legal_actions"] if a["id"] == "cunning_trip")
        assert [one["id"] for one in trip["also"]] == ["cunning_withdraw"]
        pending, _ = combat.prepare_combat_action(
            session, campaign_id=who.campaign_id, encounter_id=scene.encounter.id,
            idempotency_key="two", action_id="cunning_trip", target_id=foe.id,
            destination_lane=None, also="cunning_withdraw",
        )  # fmt: skip
        assert json.loads(pending.context_json)["also"] == "cunning_withdraw"
        assert combat.attack_damage_formula("cunning_trip", "1d8+4", 11, "cunning_withdraw") == (
            "1d8+4d6+4"
        )


def test_devious_strikes(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "roll_formula", Table(d20=1))
    with Session(engine) as session:
        scene, mine, _who, foe = _set(session, ["orc"], "Rogue", None, 14, "rapier", dexterity=18)
        for key, state in (
            ("cunning_daze", "dazed"), ("cunning_obscure", "blinded"),
            ("cunning_knock_out", "sleeping"),
        ):  # fmt: skip
            combat.cunning_strike(session, key, mine, foe, scene.events)
            assert state in conditions_of(foe), key


def test_a_rogue_nobody_can_pin_down(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Rogue", None, 20, "rapier")
        good = ["Prone"]
        slippery(mine, good)
        assert good == []
        assert {"wisdom", "charisma"} <= trained_saves(who)
        assert not turns_a_miss(scene, mine, who, "weapon_attack")
        assert turns_a_miss(scene, mine, who, "sneak_attack")
        assert not turns_a_miss(scene, mine, who, "sneak_attack")
        assert lifts(who, 9, 25, 4) == (16, "Stroke of Luck")


# --- Sorcerers ------------------------------------------------------------------------------------


def test_points_and_slots_change_places(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Sorcerer", None, 5,
            more={"spell_slots": {"1": 4, "2": 0, "3": 1}, "path_used": {"sorcery": 2}},
        )  # fmt: skip
        from dndllm26.game.class_acts import levels_for

        assert levels_for("points_to_slot", who, mine) == [2]  # three points: a level 2 slot
        act(scene, mine, who, "points_to_slot", None, 2)
        assert sheet_of(mine)["spell_slots"]["2"] == 1 and _left(mine, who, "sorcery") == 0
        act(scene, mine, who, "slot_to_points", None, 3)
        assert sheet_of(mine)["spell_slots"]["3"] == 0 and _left(mine, who, "sorcery") == 3


def test_metamagic_bends_the_next_spell(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Sorcerer", None, 17, charisma=18, wisdom=10,
        )  # fmt: skip
        assert len(picks(who, "metamagic")) == 6
        act(scene, mine, who, "quickened_spell", None, 0)
        assert not offered("heightened_spell", who, mine, scene.everyone)  # one a spell
        assert offered("empowered_spell", who, mine, scene.everyone)
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["fire_bolt"]["bonus"]
        other = _another(scene)
        cast(_casting(scene, mine, who, "fire_bolt"), foe, landed=False)
        assert "quickened" not in conditions_of(mine)
        act(scene, mine, who, "twinned_spell", None, 0)
        foe.conditions_json = other.conditions_json = "[]"
        cast(_casting(scene, mine, who, "hold_monster", slot=5), foe)
        assert "paralyzed" in conditions_of(foe) and "paralyzed" in conditions_of(other)


def test_poor_dice_roll_again(engine) -> None:
    from dndllm26.game.path_magic import reroll_low

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Sorcerer", None, 5, roll=Table(rest=6), charisma=14
        )
        c = _casting(scene, mine, who, "fireball", slot=3)
        assert reroll_low(c, "8d6", [1, 2, 3, 6, 6, 5, 4, 1]) == 10  # the two ones, now sixes
        act(scene, mine, who, "empowered_spell", None, 0)
        c = _casting(scene, mine, who, "chromatic_orb", slot=1)
        c.faces = [1, 1, 1]
        cast(c, foe, landed=True, natural=12)
        assert "empowered" not in conditions_of(mine)


def test_a_seeking_spell_goes_round_once(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Sorcerer", None, 5, roll=Table(d20=15), charisma=16,
            more={"path_picks": {"metamagic": ["seeking_spell", "transmuted_spell"]}},
        )  # fmt: skip
        cast(_casting(scene, mine, who, "chromatic_orb", slot=1), foe, landed=False, natural=3)
        assert "it finds its mark" in _tell(scene) and foe.current_hp < foe.max_hp
        assert _left(mine, who, "sorcery") == 4
        write(foe, {"enemy_key": "fire_elemental"})
        foe.current_hp = foe.max_hp
        c = _casting(scene, mine, who, "scorching_ray", slot=2)
        cast(c, foe, landed=True, natural=12)
        assert "Transmuted Spell" in _tell(scene) and foe.current_hp < foe.max_hp


def test_apotheosis_and_incarnation(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Sorcerer", None, 20, more={"class_uses": {"innate_sorcery": 0}}
        )
        act(scene, mine, who, "sorcery_incarnate", None, 0)
        assert "innate_sorcery" in conditions_of(mine) and _left(mine, who, "sorcery") == 18
        act(scene, mine, who, "quickened_spell", None, 0)
        assert _left(mine, who, "sorcery") == 18  # the first one is free
        act(scene, mine, who, "heightened_spell", None, 0)  # two at once during Innate Sorcery
        assert _left(mine, who, "sorcery") == 16


# --- Warlocks and wizards -------------------------------------------------------------------------


def test_invocations_grow_and_build_on_each_other(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Warlock", None, 5, "longsword")
        assert picks(who, "invocations") == [
            "agonizing_blast", "repelling_blast", "armor_of_shadows", "eldritch_mind",
            "fiendish_vigor",
        ]  # fmt: skip
        scene.encounter.status = "victory"
        session.commit()
        card = {one["key"]: one for one in class_card(who)["choices"]}
        keys = {one["key"] for one in card["invocations"]["options"]}
        assert "pact_of_the_blade" in keys and "thirsting_blade" not in keys
        assert "tome" not in card
        choose(session, who.campaign_id, who.id, "invocations",
               ["pact_of_the_blade", "pact_of_the_tome"])  # fmt: skip
        assert weapon_ability(who) == "charisma" and proficient_with(who, "longsword")
        card = {one["key"]: one for one in class_card(who)["choices"]}
        assert "thirsting_blade" in {one["key"] for one in card["invocations"]["options"]}
        assert "tome" in card
        assert set(picks(who, "tome")) <= set(always_ready(who))


def test_a_blade_pact_fights(engine, foes_roll) -> None:
    more = {"path_picks": {"invocations": [
        "pact_of_the_blade", "thirsting_blade", "eldritch_smite", "lifedrinker"]}}  # fmt: skip
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Warlock", None, 9, "longsword", charisma=18, more=more
        )
        foe.max_hp = foe.current_hp = 200
        assert combat._more_swings(session, mine) == 1
        assert offered("eldritch_smite", who, mine, scene.everyone)
        assert _hit(scene, mine, who, foe, rider="eldritch_smite") == 3 + 6 * 3
        assert "prone" in conditions_of(foe) and sheet_of(mine)["spell_slots"]["5"] == 1
        assert not offered("eldritch_smite", who, mine, scene.everyone)  # one slot a turn


def test_a_warlocks_gifts_at_will(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Warlock", None, 5, charisma=16)
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["mage_armor"]["resource"] == "As often as you like"
        cast(_casting(scene, mine, who, "false_life"), None)
        assert sheet_of(mine)["temp_hp"] == 12
        cast(_casting(scene, mine, who, "eldritch_blast"), foe, landed=True, natural=12)
        assert foe.lane == "back" and "Repelling Blast" in _tell(scene)


def test_wizards_master_their_favourites(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Wizard", None, 20, intelligence=18)
        first, second = picks(who, "mastered_1")[0], picks(who, "mastered_2")[0]
        write(mine, {**sheet_of(mine), "prepared": [first, second]})
        who.resources_json = mine.resources_json
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options[first]["resource"] == "As often as you like"
        signed = picks(who, "signature")
        assert len(signed) == 2 and set(signed) <= set(always_ready(who))
        assert options[signed[0]]["resource"] == "Free once between rests"


# --- Between fights -------------------------------------------------------------------------------


def test_trades_between_fights(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(
            session, ["ogre"], "Warlock", None, 5, more={"spell_slots": {"3": 0}}
        )
        with pytest.raises(ConflictError):
            perform(session, who.campaign_id, who.id, "magical_cunning")  # not in a fight
        scene.encounter.status = "victory"
        session.commit()
        assert [one["key"] for one in acts_for(who)] == ["magical_cunning"]
        perform(session, who.campaign_id, who.id, "magical_cunning")
        assert json.loads(who.resources_json)["spell_slots"] == {"3": 1}
        with pytest.raises(ConflictError):
            perform(session, who.campaign_id, who.id, "magical_cunning")


def test_a_short_rest_restores_some_sorcery(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        scene, _mine, who, _foe = _set(
            session, ["ogre"], "Sorcerer", None, 6, more={"path_used": {"sorcery": 5}}
        )
        scene.encounter.status = "victory"
        session.commit()
        rest_party(session, who.campaign_id, "short", 0)
        session.refresh(who)
        assert left(json.loads(who.resources_json), who, "sorcery") == 4


def test_levels_bring_picks_once(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Wizard", None, 2)
        who.skills_json = '["Arcana", "Insight"]'
        assert settle_grants(who)
        sheet = json.loads(who.resources_json)
        assert sheet["expertise_picks"] == 1 and not settle_grants(who)
        from dndllm26.game.feats import feat_choices

        assert feat_choices(who)["expertise"] == ["Arcana"]


def test_new_levels_bring_swaps(engine) -> None:
    from dndllm26.game.path_choices import learn

    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Warlock", None, 5)
        learn(who, 4, 5)
        assert swaps_left(json.loads(who.resources_json), "invocations") == 1
        assert swaps_left({"path_swaps": 2}, "maneuvers") == 2  # older saves
        assert "agonizing_blast" in traits_of(who)


def test_a_touch_ends_poison_between_fights(engine) -> None:
    from dndllm26.game.field_healing import field_heal

    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Paladin", None, 2, "longsword")
        scene.encounter.status = "victory"
        who.current_hp, who.conditions_json = who.max_hp, '["poisoned"]'
        session.commit()
        said = field_heal(session, who.campaign_id, who.id, "lay_on_hands", who.id)
        assert "no longer poisoned" in said and who.conditions_json == "[]"
        assert json.loads(who.resources_json)["class_uses"]["lay_on_hands"] == 5


def test_the_storyteller_hears_what_a_class_can_do_in_the_story(engine) -> None:
    from dndllm26.game.spellcasting import feature_list

    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(
            session, ["ogre"], "Warlock", None, 5,
            more={"path_picks": {"invocations": ["mask_of_many_faces", "eldritch_mind"]}},
        )  # fmt: skip
        told = " ".join(feature_list(who))
        assert "Mask of Many Faces (Disguise Self at will, in the story)" in told
        assert "Eldritch Mind" in told
        assert "Mask of Many Faces" not in " ".join(feature_list(who, on_sheet=True))


def test_luck_can_be_kept_for_a_fight(engine) -> None:
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        cid = make_party(session)
        who = protagonist(session, cid)
        who.character_class, who.level = "Rogue", 20
        session.add(who)
        session.commit()
        assert "luck_keep" in {one["key"] for one in acts_for(who)}
        who = perform(session, cid, who.id or 0, "luck_keep")
        assert lifts(who, 9, 25, 4) == (0, "")
        assert "luck_use" in {one["key"] for one in acts_for(who)}
        who = perform(session, cid, who.id or 0, "luck_use")
        assert lifts(who, 9, 25, 4) == (16, "Stroke of Luck")

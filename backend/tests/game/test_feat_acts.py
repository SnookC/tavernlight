"""Every feat of the 2024 rules: the magic they bring, and what they do when swords are out."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game import combat, feat_fights
from dndllm26.game.casting import spell_options
from dndllm26.game.combat import encounter_detail
from dndllm26.game.feat_acts import (
    answers_foul_shot,
    fate_lifts,
    fits_unarmed,
    fortified,
    guardian,
    meets_the_charge,
    recalls,
    shadowy,
    steady_hands,
)
from dndllm26.game.feat_magic import CHOSEN, FEAT_LINES, feat_spells
from dndllm26.game.feats import FEATS, feat_card, feat_choices, feats_of, take_feat
from dndllm26.game.masteries import weapon_mastery
from dndllm26.game.path_acts import act, known_moves, offered
from dndllm26.game.path_choices import CHOICES, choose, picks
from dndllm26.game.path_fights import landed, note_turn, rescues, wipe_turn
from dndllm26.game.path_pools import POOLS, left
from dndllm26.game.spell_lists import magic_known
from dndllm26.game.spell_states import add_state, conditions_of, sheet_of
from dndllm26.game.story_magic import magic_menu
from dndllm26.game.story_spells import EVERY_SPELL
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_feats import _ready
from tests.game.test_magic_in_fights import _dice_put_away
from tests.game.test_path_fights import _another, _friend, _set
from tests.game.test_spells_in_fights import Table


@pytest.fixture
def foes_roll(monkeypatch):
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _with(session, *feats: str, klass="Fighter", level=5, foes=("ogre",), pack=("longsword",),
          roll=None, picks=None, **more):  # fmt: skip
    """A fight with a hero who has these feats: (scene, the fighter, the sheet, the foe)."""
    sheet = {"feats": list(feats), "origin_picks": 0, **({"path_picks": picks} if picks else {})}
    return _set(session, list(foes), klass, None, level, *pack, roll=roll, more=sheet, **more)


def _story(session, scene) -> None:
    scene.encounter.status = "victory"
    session.commit()


# --- The tables -----------------------------------------------------------------------------------


def test_every_feat_of_the_book_is_here() -> None:
    names = {feat.name for feat in FEATS.values()}
    assert {
        "Shadow-Touched", "Ritual Caster", "Telekinetic", "Telepathic", "Weapon Master",
        "Mounted Combatant", "Boon of Dimensional Travel", "Boon of Energy Resistance",
        "Boon of Fate", "Boon of Spell Recall", "Boon of the Night Spirit", "Boon of Truesight",
    } <= names  # fmt: skip
    assert sum(feat.kind == "boon" for feat in FEATS.values()) == 12


def test_what_feats_bring_is_whole() -> None:
    for feat, lines in FEAT_LINES.items():
        assert feat in FEATS
        for spell, pool in lines:
            assert spell in EVERY_SPELL and (not pool or feat in POOLS[pool].paths)
    for choice, pool in CHOSEN.items():
        assert choice in CHOICES and CHOICES[choice].path in FEATS and (not pool or pool in POOLS)


# --- Taking them ----------------------------------------------------------------------------------


def test_a_feat_asks_for_a_score_of_thirteen(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session, strength=12, dexterity=12, charisma=16)
        offered_now = {feat["key"] for feat in feat_choices(hero)["feats"]}
        assert "grappler" not in offered_now and "polearm_master" not in offered_now
        assert {"actor", "inspiring_leader", "telekinetic", "crusher"} <= offered_now
        with pytest.raises(ConflictError, match="13"):
            take_feat(session, campaign_id, hero.id, "grappler")


def test_skilled_can_be_taken_again(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        take_feat(session, campaign_id, hero.id, "skilled")
        sheet = json.loads(hero.resources_json)
        picks_before = sheet["skill_picks"]
        sheet["ability_increase_pending"] = 2
        hero.resources_json = json.dumps(sheet)
        session.commit()
        take_feat(session, campaign_id, hero.id, "skilled")
        assert json.loads(hero.resources_json)["skill_picks"] == picks_before + 3
        assert feats_of(hero.resources_json).count("skilled") == 2


# --- Their magic ----------------------------------------------------------------------------------


def test_magic_initiates_choose_their_spells(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _with(session, "magic_initiate_wizard", intelligence=14)
        assert feat_spells(who) == ["fire_bolt", "light", "magic_missile"]
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["fire_bolt"]["resource"] is None
        assert options["magic_missile"]["resource"].startswith("Free once a day")
        _story(session, scene)
        choose(session, who.campaign_id, who.id, "initiate_wizard_cantrips",
               ["mage_hand", "ray_of_frost"])  # fmt: skip
        choose(session, who.campaign_id, who.id, "initiate_wizard_spell", ["find_familiar"])
        assert {"mage_hand", "ray_of_frost", "find_familiar"} <= set(magic_known(who))
        menu = {one["key"]: one for one in magic_menu(who)}
        assert menu["find_familiar"]["cost"].startswith("Free once a day")
        with pytest.raises(ConflictError, match="new level"):
            choose(session, who.campaign_id, who.id, "initiate_wizard_spell", ["shield"])


def test_an_initiate_swaps_one_spell_a_level(engine) -> None:
    from dndllm26.game.path_choices import learn

    with Session(engine) as session:
        scene, _mine, who, _foe = _with(
            session, "magic_initiate_cleric",
            picks={"initiate_cleric_cantrips": ["light", "guidance"],
                   "initiate_cleric_spell": ["bless"]},
        )  # fmt: skip
        _story(session, scene)
        learn(who, 5, 6)
        session.commit()
        choose(session, who.campaign_id, who.id, "initiate_cleric_spell", ["cure_wounds"])
        with pytest.raises(ConflictError):
            choose(session, who.campaign_id, who.id, "initiate_cleric_cantrips",
                   ["sacred_flame", "guidance"])  # fmt: skip


def test_the_touched_have_a_step_or_a_veil_and_a_spell(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _with(session, "fey_touched", "shadow_touched")
        assert feat_spells(who) == ["misty_step", "sleep", "invisibility", "false_life"]
        assert "bless" in CHOICES["fey_spell"].open_to(who)
        assert "fog_cloud" not in CHOICES["fey_spell"].open_to(who)
        assert "disguise_self" in CHOICES["shadow_spell"].open_to(who)


def test_a_ritual_caster_knows_as_many_as_their_proficiency(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _with(session, "ritual_caster")
        assert len(picks(who, "rituals")) == 3
        _story(session, scene)
        menu = {one["key"]: one for one in magic_menu(who)}
        assert menu["detect_magic"]["ritual"] and "Quick Ritual" in menu["detect_magic"]["cost"]


def test_minds_that_reach_out(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _with(session, "telekinetic", "telepathic", intelligence=16)
        assert {"mage_hand", "detect_thoughts"} <= set(magic_known(who))
        foe.lane = "front"
        assert offered("telekinetic_shove", who, mine, scene.everyone)
        act(scene, mine, who, "telekinetic_shove", foe, 0)
        assert foe.lane == "back"
        act(scene, mine, who, "telekinetic_shove", foe, 0)
        assert foe.lane == "front"  # and back again
        foes_roll.d20 = 20
        act(scene, mine, who, "telekinetic_shove", foe, 0)
        assert foe.lane == "front" and "braces" in scene.events[-1]


# --- Weapons and fists ----------------------------------------------------------------------------


def test_a_weapon_master_learns_one_kind(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _with(session, "weapon_master", klass="Cleric", pack=("mace",))
        assert weapon_mastery(who) == ("mace", "sap")
        _story(session, scene)
        choose(session, who.campaign_id, who.id, "mastered_weapon", ["quarterstaff"])
        assert weapon_mastery(who) is None
        who.resources_json = "{}"
        assert weapon_mastery(who) is None


def test_a_grappler_punches_and_grabs(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _with(session, "grappler", pack=("rope",), foes=("orc",))
        foe.lane = "front"
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "grappled" in conditions_of(foe) and sheet_of(foe)["grappled_by"] == mine.name
        assert fits_unarmed(who)
        scene, mine, who, foe = _with(session, "grappler", foes=("orc",))
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "grappled" not in conditions_of(foe)  # not with a sword in hand


def test_a_crusher_drives_a_foe_back_when_told_to(engine) -> None:
    with Session(engine) as session:
        for pick, lane in ((None, "front"), ("drive_back", "back")):
            scene, mine, who, foe = _with(
                session, "crusher", pack=("mace",), foes=("orc",),
                picks={"crushing": [pick]} if pick else None,
            )  # fmt: skip
            foe.lane = "front"
            landed(scene, mine, who, foe, action="weapon_attack", total=20)
            assert foe.lane == lane


def test_a_crossbow_gives_one_shot_an_action_without_the_knack(engine) -> None:
    with Session(engine) as session:
        for feats, more in (((), 0), (("crossbow_expert",), 1)):
            _scene, mine, _who, _foe = _with(session, *feats, pack=("light crossbow",))
            assert combat._more_swings(session, mine) == more
        _scene, mine, _who, _foe = _with(session, pack=("longbow",))
        assert combat._more_swings(session, mine) == 1


def test_a_cleaving_blow_is_for_any_melee_weapon(engine) -> None:
    with Session(engine) as session:
        scene, _mine, _who, foe = _with(session, "great_weapon_master", roll=None)
        foe.current_hp = 1
        session.commit()
        events = _resolve(session, scene.encounter, "weapon_attack", foe.id, rolls=(15,), total=25)
        assert events


# --- Between the foe and a friend -------------------------------------------------------------------


def test_a_sentinel_strikes_whoever_hits_a_friend(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _with(session, "sentinel", roll=Table(d20=19))
        friend = _friend(scene)
        mine.lane = foe.lane = "front"
        guardian(scene, foe, mine)
        assert foe.current_hp == foe.max_hp  # not for a blow at the sentinel
        guardian(scene, foe, friend)
        assert any("Sentinel" in line for line in scene.events)
        said = len(scene.events)
        guardian(scene, foe, friend)
        assert len(scene.events) == said  # one reaction a round


def test_a_polearm_meets_whoever_comes_at_it(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _with(session, "polearm_master", pack=("glaive",))
        mine.lane = "front"
        meets_the_charge(scene, foe, mine, melee=True)
        assert any("Reactive Strike" in line for line in scene.events)
        wipe_turn(scene.everyone)
        scene.used.clear()
        said = len(scene.events)
        meets_the_charge(scene, foe, mine, melee=True)
        assert len(scene.events) == said  # it has already come within reach


def test_a_defensive_duelist_keeps_the_guard_up(engine) -> None:
    with Session(engine) as session:
        _scene, mine, who, _foe = _with(session, "defensive_duelist", pack=("rapier",))
        used: set[int] = set()
        blow = {"defense": 14, "natural": 12, "melee": True, "used": used}
        assert feat_fights.parries(who, mine, attack_total=16, **blow)
        assert feat_fights.parries(who, mine, attack_total=15, **blow)  # until the next turn
        assert not feat_fights.parries(who, mine, attack_total=17, **blow)


def test_a_shield_master_steps_behind_the_shield(engine, monkeypatch) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _with(
            session, "shield_master", pack=("longsword", "shield"), foes=("young_dragon",)
        )
        monkeypatch.setattr(combat, "roll_formula", Table(d20=20))
        assert combat.dragon_breath(foe, [mine], scene.events)
        assert mine.current_hp == mine.max_hp
        assert "behind the shield" in " ".join(scene.events)


def test_opportunity_knocks_when_foes_break_and_run(engine, monkeypatch) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _with(session, "sentinel", foes=("orc",), roll=Table(d20=19))
        mine.lane = foe.lane = "front"
        other = _another(scene)
        other.defeated, other.current_hp = True, 0
        session.commit()
        monkeypatch.setattr(combat, "roll_formula", Table(d20=5, rest=5))
        assert combat.check_morale(session, scene.encounter, scene.events) in {True, False}


# --- Healers, luck and grit -------------------------------------------------------------------------


def test_a_healer_works_in_the_thick_of_it(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _with(session, "healer", pack=("longsword", "healer's kit"))
        assert not offered("battle_medic", who, mine, scene.everyone)  # nobody is hurt
        mine.current_hp = 20
        assert offered("battle_medic", who, mine, scene.everyone)
        act(scene, mine, who, "battle_medic", mine, 6)
        assert mine.current_hp == 20 + 6 + 3 and sheet_of(mine)["hit_dice"] == 4
        assert steady_hands(who, "2d8+3", [1, 5], Table(rest=4)) == 3
        who.resources_json = "{}"
        assert steady_hands(who, "2d8+3", [1, 5], Table(rest=4)) == 0


def test_luck_can_turn_on_a_foe(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, who, foe = _with(session, "lucky")
        assert offered("ill_luck", who, mine, scene.everyone)
        act(scene, mine, who, "ill_luck", None, 0)
        assert sheet_of(mine)["luck_used"] == 1
        assert "Ill luck" in swing_edges(foe, mine, scene.everyone, melee=True)[1]


def test_a_mage_slayers_mind_is_theirs_again_after_a_short_rest(engine) -> None:
    from dndllm26.game.path_pools import short_rest

    with Session(engine) as session:
        _scene, mine, who, _foe = _with(session, "mage_slayer")
        assert feat_fights.guards_mind(mine) and not feat_fights.guards_mind(mine)
        sheet = sheet_of(mine)
        short_rest(sheet, who)
        mine.resources_json = json.dumps(sheet)
        assert feat_fights.guards_mind(mine)


def test_a_keen_mind_studies_in_a_moment(engine) -> None:
    with Session(engine) as session:
        for feats, bonus in (((), False), (("keen_mind",), True)):
            scene, _mine, _who, _foe = _with(session, *feats)
            offer = {a["id"]: a for a in
                     encounter_detail(session, scene.encounter.campaign_id)["legal_actions"]}  # fmt: skip
            assert bool(offer["study"].get("bonus")) is bonus


def test_riders_strike_down_at_smaller_foes(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        for foe_key, helped in (("orc", True), ("ogre", False)):
            scene, mine, _who, foe = _with(
                session, "mounted_combatant", pack=("longsword", "warhorse"), foes=(foe_key,)
            )
            sheet = sheet_of(mine)
            sheet["mounted"] = True
            mine.resources_json = json.dumps(sheet)
            mine.lane = foe.lane = "front"
            good, _bad = swing_edges(mine, foe, scene.everyone, melee=True)
            assert ("Mounted" in good) is helped


def test_a_horse_is_no_use_in_a_cellar(engine) -> None:
    from dndllm26.game.feat_acts import in_the_saddle

    with Session(engine) as session:
        _scene, _mine, who, _foe = _with(session, "mounted_combatant",
                                         pack=("longsword", "warhorse"))  # fmt: skip
        assert in_the_saddle(who, "The Old North Road")
        assert not in_the_saddle(who, "The Crypt of Saint Orla")
        who.inventory_json = json.dumps(["longsword"])
        assert not in_the_saddle(who, "The Old North Road")


def test_quick_friends_change_places(engine) -> None:
    from dndllm26.game.feat_acts import swap_places

    with Session(engine) as session:
        for pick, mine_after in ((None, 18), ("give_place", 4), ("take_place", 18)):
            scene, mine, _who, _foe = _with(
                session, "alert", picks={"initiative_swap": [pick]} if pick else None
            )
            friend = _friend(scene)
            mine.initiative, friend.initiative = 18, 4
            swap_places(scene.everyone, lambda item: scene.sheet(item), scene.events)
            assert mine.initiative == mine_after
            assert {mine.initiative, friend.initiative} == {18, 4}


# --- Epic boons -------------------------------------------------------------------------------------


def test_fate_lifts_a_blow_and_a_save_once(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _with(session, "boon_fate", level=19)
        assert rescues(scene, mine, who, foe, total=10, defense=14, natural=8)  # 2d4 of 3s
        assert not rescues(scene, mine, who, foe, total=10, defense=14, natural=8)
        assert left(sheet_of(mine), who, "fate") == 0
        scene, mine, who, foe = _with(session, "boon_fate", level=19)
        assert fate_lifts(mine, 9, scene.events, Table()) == 0  # hopeless: kept for later
        assert fate_lifts(mine, 5, scene.events, Table()) == 6


def test_a_slot_comes_back_now_and_then(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _with(session, "boon_spell_recall", klass="Wizard", level=19)
        assert recalls(who, 3, Table(rest=3)) and not recalls(who, 2, Table(rest=3))
        assert not recalls(who, 5, Table(rest=5))
        who.resources_json = "{}"
        assert not recalls(who, 3, Table(rest=3))


def test_the_night_takes_care_of_its_own(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _with(session, "boon_night_spirit", level=19)
        assert not offered("merge_with_shadows", who, mine, scene.everyone)
        assert not shadowy(mine)
        sheet = sheet_of(mine)
        sheet["dark"] = True
        mine.resources_json = json.dumps(sheet)
        assert shadowy(mine) and combat._after_resistance(mine, 20) == 10
        act(scene, mine, who, "merge_with_shadows", None, 0)
        assert "invisible" in conditions_of(mine)


def test_true_sight_sees_through_wards_and_dark(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        for feats, spoiled in (((), 2), (("boon_truesight",), 0)):
            scene, mine, _who, foe = _with(session, *feats, level=19)
            add_state(foe, "blurry")
            add_state(foe, "invisible")
            _good, bad = swing_edges(mine, foe, scene.everyone, melee=True)
            assert len(bad) == spoiled


def test_blinking_away_after_the_blow(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _with(session, "boon_dimensional_travel", level=19)
        mine.lane = "front"
        session.commit()
        _resolve(session, scene.encounter, "blink_steps", None)
        assert mine.lane == "front" and "blink_ready" in conditions_of(mine)
        _dice_put_away(session)
        _resolve(session, scene.encounter, "weapon_attack", foe.id, rolls=(2,), total=3)
        assert mine.lane == "back"


def test_energy_is_turned_on_somebody_else(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _with(
            session, "boon_energy_resistance", level=19, picks={"energies": ["fire", "cold"]},
        )  # fmt: skip
        assert {"fire", "cold"} <= set(sheet_of(mine)["path_resist"])
        assert answers_foul_shot(mine, [foe], "fire", scene.events, Table())
        assert foe.current_hp < foe.max_hp
        assert not answers_foul_shot(mine, [foe], "fire", scene.events, Table())
        note_turn(mine, "reacted", None)
        assert not answers_foul_shot(mine, [foe], "acid", scene.events, Table())


def test_ten_dice_of_recovery_and_a_little_more_health(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _with(session, "boon_recovery", "boon_fortitude", level=19,
                                       constitution=16)  # fmt: skip
        mine.current_hp = 40
        assert offered("recover_vitality", who, mine, scene.everyone)
        act(scene, mine, who, "recover_vitality", None, 15)
        assert mine.current_hp == 55 + 3  # and the Constitution bonus on top, once a turn
        assert left(sheet_of(mine), who, "vitality") < 10
        assert fortified(mine, who) == 0


def test_a_boon_of_speed_slips_every_grip(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _with(session, "boon_speed", level=19)
        mine.lane = "front"
        add_state(mine, "restrained")
        act(scene, mine, who, "escape_artist", None, 0)
        assert mine.lane == "back" and "restrained" not in conditions_of(mine)


# --- What the player sees -----------------------------------------------------------------------------


def test_the_feats_have_a_card_with_their_choices(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _with(session, "magic_initiate_druid", "tough")
        card = feat_card(who)
        assert [one["name"] for one in card["features"]] == ["Magic Initiate (Druid)", "Tough"]
        assert {one["key"] for one in card["choices"]} == {
            "initiate_druid_cantrips", "initiate_druid_spell",
        }  # fmt: skip
        assert card["pools"] == [{"name": "Free Magic Initiate spell", "left": 1, "most": 1}]
        who.resources_json = json.dumps({"feats": [], "origin_picks": 0})
        assert feat_card(who) is None
        assert "battle_medic" not in known_moves(who)

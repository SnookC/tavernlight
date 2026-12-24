"""What warriors' paths do in a fight, by the 2024 rules."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Character, Combatant
from dndllm26.game import combat
from dndllm26.game.combat import _run_automatic_turns, encounter_detail, extra_attack
from dndllm26.game.path_acts import act, move_dice, offered
from dndllm26.game.path_fights import (
    ACTED,
    Scene,
    answered,
    avenged,
    blow,
    foe_turn,
    hero_turn,
    keeps_up,
    landed,
    on_rage,
    rescues,
    shrugs,
    softened,
    turned_aside,
    wipe_turn,
)
from dndllm26.game.path_pools import left
from dndllm26.game.spell_states import add_state, conditions_of, defense, hold, holds, sheet_of
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import _dice_put_away, begin
from tests.game.test_spells_in_fights import Table


@pytest.fixture
def foes_roll(monkeypatch):
    """What foes roll on their saves: a 1 unless a test says otherwise."""
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _set(session, foes, klass, path, level, *pack, roll=None, more=None, **stats):
    """A fight about to be told: (scene, the hero's fighter, their sheet, the first foe)."""
    encounter, who = begin(
        session, foes, *pack, klass=klass, level=level,
        resources={"subclass": path, **(more or {})}, **stats,
    )  # fmt: skip
    everyone = list(
        session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    )
    mine = next(item for item in everyone if item.character_id == who.id)
    foe = next(item for item in everyone if item.side == "enemy")
    return Scene(session, encounter, everyone, [], roll or Table()), mine, who, foe


def _friend(scene: Scene, hp: int = 20, now: int | None = None) -> Combatant:
    """A companion without a class's tricks, in the front line."""
    sheet = Character(
        campaign_id=scene.encounter.campaign_id, name="Bran", role="companion", ancestry="Human",
        character_class="Fighter", level=5, max_hp=hp, current_hp=hp, armor_class=12, speed=30,
        strength=16, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10,
        inventory_json='["longsword"]',
    )  # fmt: skip
    scene.session.add(sheet)
    scene.session.flush()
    item = Combatant(
        encounter_id=scene.encounter.id, character_id=sheet.id, name="Bran", side="party",
        lane="front", max_hp=hp, current_hp=hp if now is None else now, armor_class=12,
        attack_bonus=6, damage_formula="1d8+3", initiative=1,
    )  # fmt: skip
    scene.session.add(item)
    scene.session.flush()
    scene.everyone.append(item)
    return item


def _another(scene: Scene) -> Combatant:
    """A second orc beside the first."""
    item = Combatant(
        encounter_id=scene.encounter.id, name="Orc 2", side="enemy", lane="front", max_hp=15,
        current_hp=15, armor_class=13, attack_bonus=5, damage_formula="1d12+3", initiative=1,
        resources_json='{"enemy_key": "orc"}',
    )  # fmt: skip
    scene.session.add(item)
    scene.session.flush()
    scene.everyone.append(item)
    return item


def _hits(scene, mine, who, foe, action="weapon_attack", critical=False, so_far=5, rider=""):
    return blow(scene, mine, who, foe, action=action, critical=critical, so_far=so_far, rider=rider)


# --- Barbarians ---------------------------------------------------------------------------------


def test_frenzy_needs_a_reckless_rage_and_comes_once_a_turn(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", "berserker", 9, "greataxe")
        add_state(mine, "raging")
        assert _hits(scene, mine, who, foe) == 0
        add_state(mine, "reckless")
        assert _hits(scene, mine, who, foe) == 9  # 3d6 at three each
        assert _hits(scene, mine, who, foe) == 0
        wipe_turn(scene.everyone)
        assert _hits(scene, mine, who, foe, critical=True) == 18


def test_divine_fury_and_the_gods_dice(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", "zealot", 6, "greataxe")
        add_state(mine, "raging")
        assert _hits(scene, mine, who, foe) == 6  # 1d6 and half of six
        mine.current_hp = 20
        assert offered("warrior_of_the_gods", who, mine, scene.everyone)
        assert move_dice("warrior_of_the_gods", who, mine) == "5d12"
        act(scene, mine, who, "warrior_of_the_gods", None, 30)
        assert mine.current_hp == 50 and left(sheet_of(mine), who, "gods_dice") == 0
        assert not offered("warrior_of_the_gods", who, mine, scene.everyone)


def test_small_wounds_take_few_of_the_gods_dice(engine) -> None:
    with Session(engine) as session:
        _scene, mine, who, _foe = _set(session, ["ogre"], "Barbarian", "zealot", 6, "greataxe")
        mine.current_hp = mine.max_hp - 10
        assert move_dice("warrior_of_the_gods", who, mine) == "2d12"


def test_a_bears_rage_resists_nearly_everything(engine) -> None:
    with Session(engine) as session:
        _scene, mine, _who, _foe = _set(session, ["ogre"], "Barbarian", "bear", 3, "greataxe")
        assert not shrugs(mine, "fire")
        add_state(mine, "raging")
        assert shrugs(mine, "fire") and shrugs(mine, "poison")
        assert not shrugs(mine, "necrotic") and not shrugs(mine, "force")


def test_a_wolfs_rage_helps_friends_and_not_the_barbarian(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", "bear", 3, "greataxe")
        friend = _friend(scene)
        act(scene, mine, who, "rage_wolf", None, 1)
        assert {"raging", "wolf_rage"} <= conditions_of(mine)
        assert left(sheet_of(mine), who, "rage") == 2
        assert "The pack" in swing_edges(friend, foe, scene.everyone, melee=True)[0]
        assert "The pack" not in swing_edges(mine, foe, scene.everyone, melee=True)[0]


def test_the_ram_bowls_foes_over_but_not_giants(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Barbarian", "bear", 14, "greataxe")
        add_state(mine, "raging")
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "prone" in conditions_of(foe)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["hill_giant"], "Barbarian", "bear", 14, "greataxe")
        add_state(mine, "raging")
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "prone" not in conditions_of(foe)


def test_the_world_tree_lends_strength_and_drags_foes_in(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["goblin"], "Barbarian", "world_tree", 6, "greataxe")
        friend = _friend(scene)
        add_state(mine, "raging")
        on_rage(scene, mine, who)
        assert sheet_of(mine)["temp_hp"] == 6
        hero_turn(scene, mine)
        assert sheet_of(friend)["temp_hp"] == 6  # 2d6 at three each
        foe.lane = "back"
        foe_turn(scene, foe)
        assert foe.lane == "front" and "slowed" in conditions_of(foe)
        foe.lane = "back"
        foe_turn(scene, foe)
        assert foe.lane == "back"  # one reaction a round


def test_a_berserker_strikes_back_and_knows_no_fear(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Barbarian", "berserker", 10, "greataxe", roll=Table(d20=15)
        )
        foe.lane = mine.lane = "front"
        answered(scene, foe, mine, hit=True, melee=True)
        assert any("Retaliation" in line for line in scene.events)
        count = len(scene.events)
        answered(scene, foe, mine, hit=True, melee=True)
        assert len(scene.events) == count
        from dndllm26.game.path_fights import fearless

        assert not fearless(mine)
        add_state(mine, "raging")
        assert fearless(mine)


def test_an_intimidating_presence_costs_a_rage_the_second_time(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Barbarian", "berserker", 14, "greataxe")
        act(scene, mine, who, "intimidating_presence", None, 1)
        assert "frightened" in conditions_of(foe)
        rages = left(sheet_of(mine), who, "rage")
        act(scene, mine, who, "intimidating_presence", None, 1)
        assert left(sheet_of(mine), who, "rage") == rages - 1


def test_a_zealots_god_keeps_friends_up(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Barbarian", "zealot", 14, "greataxe")
        friend = _friend(scene, now=0)
        keeps_up(scene, friend)
        assert friend.current_hp == 0
        add_state(mine, "raging")
        rages = left(sheet_of(mine), who, "rage")
        keeps_up(scene, friend)
        assert friend.current_hp == 14 and left(sheet_of(mine), who, "rage") == rages - 1
        assert shrugs(mine, "psychic") and not shrugs(mine, "fire")


# --- Fighters -----------------------------------------------------------------------------------


def test_a_champion_is_first_off_the_mark_and_hard_to_kill(engine) -> None:
    from dndllm26.game.path_fights import initiative_twice

    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Fighter", "champion", 18, "greatsword", constitution=16
        )
        assert initiative_twice(who)
        mine.current_hp = 20
        hero_turn(scene, mine)
        assert mine.current_hp == 28
        assert sheet_of(mine)["inspiration"] is True


def test_maneuvers_cost_a_die_only_when_they_hit(engine, foes_roll, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "battle_master", 3, "longsword")
        foe.max_hp = foe.current_hp = 60
        session.commit()
        _resolve(session, scene.encounter, "trip_attack", foe.id, rolls=(3,), total=5, hit=False)
        assert left(sheet_of(mine), who, "superiority") == 4
        _dice_put_away(session)
        pending = {a["id"]: a for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert "4 left" in pending["trip_attack"]["resource"]


def test_a_trip_attack_hurts_more_and_knocks_down(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "battle_master", 3, "longsword")
        assert _hits(scene, mine, who, foe, rider="trip_attack") == 3
        landed(scene, mine, who, foe, action="weapon_attack", total=20, rider="trip_attack")
        assert "prone" in conditions_of(foe)
        assert left(sheet_of(mine), who, "superiority") == 3


@pytest.mark.parametrize(
    ("rider", "state"),
    [("menacing_attack", "frightened"), ("goading_attack", "challenged"),
     ("distracting_strike", "distracted")],
)  # fmt: skip
def test_other_maneuvers_leave_their_mark(engine, foes_roll, rider, state) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "battle_master", 3, "longsword")
        _hits(scene, mine, who, foe, rider=rider)
        landed(scene, mine, who, foe, action="weapon_attack", total=20, rider=rider)
        assert state in conditions_of(foe)


def test_pushing_and_sweeping(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "battle_master", 3, "longsword")
        other = _another(scene)
        assert _hits(scene, mine, who, foe, rider="sweeping_attack") == 0
        landed(scene, mine, who, foe, action="weapon_attack", total=20, rider="sweeping_attack")
        assert other.current_hp == other.max_hp - 3
        _hits(scene, mine, who, foe, rider="pushing_attack")
        landed(scene, mine, who, foe, action="weapon_attack", total=20, rider="pushing_attack")
        assert foe.lane == "back"


def test_precision_turns_a_near_miss_and_leaves_hopeless_ones(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "battle_master", 3, "longsword")
        near = dict(total=10, defense=13, natural=5)
        assert rescues(scene, mine, who, foe, **near)
        assert not rescues(scene, mine, who, foe, total=5, defense=13, natural=3)
        assert not rescues(scene, mine, who, foe, total=10, defense=13, natural=1)
        assert left(sheet_of(mine), who, "superiority") == 3


def test_parry_and_riposte(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Fighter", "battle_master", 3, "longsword", roll=Table(d20=15),
            more={"path_picks": {"maneuvers": ["parry", "riposte"]}}, strength=16,
        )  # fmt: skip
        assert softened(scene, foe, mine, 10, melee=True) == 4  # a 3 and Strength
        scene.used.clear()
        wipe_turn(scene.everyone)
        foe.lane = mine.lane = "front"
        answered(scene, foe, mine, hit=False, melee=True)
        assert any("Riposte" in line for line in scene.events)


def test_a_feint_gives_advantage_and_a_die_against_that_foe(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Fighter", "battle_master", 3, "longsword",
            more={"path_picks": {"maneuvers": ["feinting_attack"]}},
        )  # fmt: skip
        other = _another(scene)
        act(scene, mine, who, "feinting_attack", foe, 1)
        assert "Feint" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert "Feint" not in swing_edges(mine, other, scene.everyone, melee=True)[0]
        assert _hits(scene, mine, who, foe) == 3
        assert _hits(scene, mine, who, foe) == 0


def test_footwork_rally_and_a_commanders_strike(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "roll_formula", Table(d20=15))
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Fighter", "battle_master", 5, "longsword", roll=Table(d20=15),
            more={"path_picks": {"maneuvers": ["evasive_footwork", "rally", "commanders_strike"]}},
        )  # fmt: skip
        assert not offered("commanders_strike", who, mine, scene.everyone)  # nobody to command
        friend = _friend(scene)
        act(scene, mine, who, "evasive_footwork", None, 1)
        assert defense(mine, 16) == 19
        act(scene, mine, who, "rally", friend, 6)
        assert sheet_of(friend)["temp_hp"] == 6
        before = foe.current_hp
        act(scene, mine, who, "commanders_strike", foe, 1)
        assert foe.current_hp < before and any("Bran strikes at" in line for line in scene.events)
        assert any("Extra Attack" in line for line in scene.events)
        assert left(sheet_of(mine), who, "superiority") == 1


def test_only_chosen_maneuvers_are_offered(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(
            session, ["ogre"], "Fighter", "battle_master", 7, "longsword",
            more={"path_picks": {"maneuvers": ["rally", "goading_attack"]}},
        )  # fmt: skip
        ids = {a["id"] for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert {"rally", "goading_attack", "know_your_enemy"} <= ids
        assert "distracting_strike" not in ids


def test_know_your_enemy_needs_no_roll(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Fighter", "battle_master", 7, "longsword")
        act(scene, mine, who, "know_your_enemy", foe, 1)
        assert sheet_of(foe)["studied"] and "sizes Ogre up" in scene.events[0]
        assert not offered("know_your_enemy", who, mine, scene.everyone)


def test_a_psi_warrior_shields_friends_and_strikes_with_force(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Fighter", "psi_warrior", 7, "longsword", intelligence=16
        )
        friend = _friend(scene)
        assert softened(scene, foe, friend, 10, melee=True) == 4  # 3 and Intelligence
        assert left(sheet_of(mine), who, "psi") == 5
        assert _hits(scene, mine, who, foe) == 6
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "prone" in conditions_of(foe)
        assert _hits(scene, mine, who, foe, so_far=99) == 0  # no die on a foe already felled


def test_an_eldritch_knight_casts_and_keeps_swinging(engine, monkeypatch, foes_roll) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    monkeypatch.setattr(combat, "roll_formula", Table(d20=15))
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Fighter", "eldritch_knight", 7, "longsword", intelligence=14
        )
        options = {a["id"]: a for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert "fire_bolt" in options and "magic_missile" in options
        assert "4 remaining" in options["magic_missile"]["resource"]
        events = _resolve(session, scene.encounter, "fire_bolt", foe.id, rolls=(15,), total=20)
        assert sum("War Magic" in line for line in events) == 1


def test_an_eldritch_strike_spoils_the_next_save(engine, monkeypatch) -> None:
    from dndllm26.game import spell_effects
    from dndllm26.game.casting import casting_by

    rolls = iter([18, 3, 18])
    monkeypatch.setattr(spell_effects, "_foe_save_roll", lambda *_a, **_k: next(rolls))
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Fighter", "eldritch_knight", 10, "longsword", intelligence=14
        )
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        c = casting_by(session, scene.encounter, mine, who, scene.everyone, "burning_hands", [])
        assert not spell_effects.saves(c, foe, "dexterity")
        assert spell_effects.saves(c, foe, "dexterity")


# --- Monks --------------------------------------------------------------------------------------


def test_an_open_hand_topples_whoever_fails(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Monk", "open_hand", 17)
        landed(scene, mine, who, foe, action="flurry_of_blows", total=20)
        assert {"prone", "jolted", "quivering"} <= conditions_of(foe)
        assert offered("quivering_palm", who, mine, scene.everyone)
        act(scene, mine, who, "quivering_palm", foe, 60)
        assert foe.defeated and left(sheet_of(mine), who, "focus") == 13
    with Session(engine) as session:
        foes_roll.d20 = 20
        scene, mine, who, foe = _set(session, ["orc"], "Monk", "open_hand", 3)
        landed(scene, mine, who, foe, action="flurry_of_blows", total=20)
        assert "prone" not in conditions_of(foe) and "jolted" in conditions_of(foe)


def test_hands_of_mercy_harm_and_heal(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Monk", "mercy", 6, wisdom=16)
        assert _hits(scene, mine, who, foe, action="flurry_of_blows") == 6  # a d8 and Wisdom
        landed(scene, mine, who, foe, action="flurry_of_blows", total=20)
        assert "poisoned" in conditions_of(foe)
        assert left(sheet_of(mine), who, "focus") == 5
        friend = _friend(scene, now=5)
        add_state(friend, "blinded")
        act(scene, mine, who, "hand_of_healing", friend, 8)
        assert friend.current_hp == 13 and "blinded" not in conditions_of(friend)
        assert left(sheet_of(mine), who, "focus") == 4


def test_shadow_arts_hide_the_monk_from_everyone(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Monk", "shadow", 6)
        assert not offered("shadow_step", who, mine, scene.everyone)  # broad daylight
        act(scene, mine, who, "shadow_arts", None, 1)
        assert "Can't see them" in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        assert "Unseen" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert offered("shadow_step", who, mine, scene.everyone)
        lane = mine.lane
        act(scene, mine, who, "shadow_step", None, 1)
        assert mine.lane != lane and "steady" in conditions_of(mine)


def test_the_elements_reach_the_back_lane(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc", "goblin"], "Monk", "elements", 6, wisdom=16)
        goblin = next(item for item in scene.foes() if item.name == "Goblin")
        goblin.lane, foe.lane, mine.lane = "back", "front", "front"
        session.commit()
        with pytest.raises(ValidationError, match="blocks"):
            _resolve(session, scene.encounter, "flurry_of_blows", goblin.id)
        act(scene, mine, who, "elemental_attunement", None, 1)
        assert left(sheet_of(mine), who, "focus") == 5
        assert move_dice("elemental_burst", who, mine) == "3d8"
        hurt = foe.current_hp
        act(scene, mine, who, "elemental_burst", foe, 12)
        assert foe.current_hp == max(0, hurt - 12)
        assert any("thunder" in line for line in scene.events)


# --- Paladins -----------------------------------------------------------------------------------


def test_a_sacred_weapon_finds_its_mark(engine) -> None:
    from dndllm26.game.combat import lingering_penalty

    with Session(engine) as session:
        scene, mine, who, _foe = _set(
            session, ["ogre"], "Paladin", "devotion", 3, "longsword", charisma=16
        )
        act(scene, mine, who, "sacred_weapon", None, 1)
        assert lingering_penalty(mine) == 3
        assert left(sheet_of(mine), who, "channel") == 1
        assert not offered("sacred_weapon", who, mine, scene.everyone)


def test_a_vow_holds_until_the_foe_falls_and_then_passes_on(engine) -> None:
    from dndllm26.game.edges import swing_edges
    from dndllm26.game.path_fights import vow_passes

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Paladin", "vengeance", 3, "longsword")
        other = _another(scene)
        act(scene, mine, who, "vow_of_enmity", foe, 1)
        assert "Vow of Enmity" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert not offered("vow_of_enmity", who, mine, scene.everyone)
        foe.current_hp, foe.defeated = 0, True
        vow_passes(scene, foe)
        assert "Vow of Enmity" in swing_edges(mine, other, scene.everyone, melee=True)[0]


def test_a_soul_of_vengeance_answers_the_sworn_foe(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _set(
            session, ["ogre"], "Paladin", "vengeance", 15, "longsword", roll=Table(d20=15)
        )
        foe.lane = mine.lane = "front"
        avenged(scene, foe)
        assert scene.events == []
        hold(foe, "vowed", by=mine.id)
        avenged(scene, foe)
        assert any("Soul of Vengeance" in line for line in scene.events)


def test_vines_hold_the_front_line(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc", "goblin"], "Paladin", "ancients", 3, "longsword"
        )
        act(scene, mine, who, "natures_wrath", None, 1)
        front = [item for item in scene.foes() if item.lane == "front"]
        assert front and all("restrained" in conditions_of(item) for item in front)
        assert holds(foe)["restrained"]["lasts"] == "save"


def test_an_undying_sentinel_gets_up_once_a_day(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, _foe = _set(session, ["ogre"], "Paladin", "ancients", 15, "longsword")
        assert shrugs(mine, "radiant")  # Aura of Warding
        mine.current_hp = 0
        keeps_up(scene, mine)
        assert mine.current_hp == 45
        mine.current_hp = 0
        keeps_up(scene, mine)
        assert mine.current_hp == 0


def test_glory_shares_its_smites_and_turns_blows_aside(engine) -> None:
    from dndllm26.game.path_fights import smite_landed

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Paladin", "glory", 15, "longsword", charisma=16,
            roll=Table(d20=15),
        )  # fmt: skip
        friend = _friend(scene)
        smite_landed(scene, mine, who)
        assert sheet_of(mine)["temp_hp"] + sheet_of(friend)["temp_hp"] == 21
        foe.lane = mine.lane = "front"
        assert not turned_aside(scene, foe, friend, total=20, defense=12, natural=12)
        assert turned_aside(scene, foe, friend, total=14, defense=12, natural=8)
        assert any("Glorious Defense" in line for line in scene.events)
        assert not turned_aside(scene, foe, friend, total=14, defense=12, natural=8)


def test_champions_of_their_oaths_at_twenty(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Paladin", "devotion", 20, "longsword", charisma=20
        )
        act(scene, mine, who, "holy_nimbus", None, 1)
        foe.lane = "front"
        before = foe.current_hp
        foe_turn(scene, foe)
        assert foe.current_hp == before - 11
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Paladin", "vengeance", 20, "longsword")
        act(scene, mine, who, "avenging_angel", None, 1)
        foe.lane = "front"
        foe_turn(scene, foe)
        assert "frightened" in conditions_of(foe)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Paladin", "glory", 20, "longsword")
        act(scene, mine, who, "living_legend", None, 1)
        assert rescues(scene, mine, who, foe, total=3, defense=20, natural=2)
        assert not rescues(scene, mine, who, foe, total=3, defense=20, natural=2)


# --- Rangers ------------------------------------------------------------------------------------


def test_a_hunters_prey(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Ranger", "hunter", 3, "longsword")
        assert _hits(scene, mine, who, foe) == 0
        foe.current_hp -= 1
        assert _hits(scene, mine, who, foe) == 3
        assert _hits(scene, mine, who, foe) == 0
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Ranger", "hunter", 3, "longsword", roll=Table(d20=15),
            more={"path_picks": {"prey": ["horde_breaker"]}},
        )  # fmt: skip
        _another(scene)
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert any("Horde Breaker" in line for line in scene.events)


def test_multiattack_defense_spoils_the_blows_that_follow(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, _who, foe = _set(session, ["ogre"], "Ranger", "hunter", 7, "longsword")
        foe.lane = mine.lane = "front"
        answered(scene, foe, mine, hit=True, melee=True)
        assert "Multiattack Defense" in swing_edges(foe, mine, scene.everyone, melee=True)[1]
        foe_turn(scene, foe)
        assert "fended" not in conditions_of(foe)


def test_a_gloom_stalker_strikes_out_of_the_dark(engine, foes_roll) -> None:
    from dndllm26.game.path_fights import initiative_lift

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Ranger", "gloom_stalker", 11, "longsword", wisdom=16
        )
        assert initiative_lift(who) == 3
        assert _hits(scene, mine, who, foe) == 6  # 2d8 at three each
        landed(scene, mine, who, foe, action="weapon_attack", total=20)
        assert "frightened" in conditions_of(foe)
        assert left(sheet_of(mine), who, "dread") == 2


def test_a_fey_wanderer_charms_and_cuts(engine) -> None:
    from dndllm26.game.skills import skill_bonus

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc"], "Ranger", "fey_wanderer", 11, "longsword", wisdom=16, charisma=10
        )
        assert _hits(scene, mine, who, foe) == 3
        assert skill_bonus(who, "Persuasion") == 3
        count = len(scene.everyone)
        act(scene, mine, who, "fey_reinforcements", None, 1)
        assert len(scene.everyone) == count + 1 and scene.everyone[-1].max_hp == 30
        assert not offered("fey_reinforcements", who, mine, scene.everyone)


def test_a_beast_fights_at_its_masters_word(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["ogre"], "Ranger", "beast_master", 3, "longsword", wisdom=16,
            roll=Table(d20=15),
        )  # fmt: skip
        beast = next(item for item in scene.everyone if item.character_id is None
                     and item.side == "party")  # fmt: skip
        assert (beast.max_hp, beast.armor_class, beast.attack_bonus) == (20, 16, 5)
        act(scene, mine, who, "command_beast", foe, 1)
        assert foe.current_hp == foe.max_hp - (3 + 5 + 3)  # 1d8, 2 + Wisdom, and the charge
        act(scene, mine, who, "command_beast", foe, 1)
        assert foe.current_hp == foe.max_hp - 11 - 8
        detail = encounter_detail(session, who.campaign_id)
        assert next(c for c in detail["combatants"] if c["id"] == beast.id)["kind"] == "wolf"


def test_a_fallen_beast_stays_down_until_its_master_can_bring_it_back(engine) -> None:
    from dndllm26.game.allies import BEAST_HP, beast_hp, tend_beast
    from dndllm26.game.combat import _finish_victory, _stays_up

    with Session(engine) as session:
        scene, _mine, who, foe = _set(session, ["ogre"], "Ranger", "beast_master", 3, "longsword")
        beast = next(item for item in scene.everyone if item.character_id is None
                     and item.side == "party")  # fmt: skip
        beast.current_hp = 0
        _stays_up(session, beast, scene.events)
        assert beast.defeated and "falls" in scene.events[0]
        foe.current_hp, foe.defeated = 0, True
        _finish_victory(session, scene.encounter, scene.events)
        session.commit()
        session.refresh(who)
        assert beast_hp(who) == (0, 20)
        assert f"{who.name} wins the fight." in scene.events
        sheet = json.loads(who.resources_json)
        sheet["spell_slots"] = {"1": 1}
        assert "back on its feet" in tend_beast(who, sheet)
        assert sheet["spell_slots"] == {"1": 0} and BEAST_HP not in sheet


# --- Rogues -------------------------------------------------------------------------------------


def test_an_assassin_strikes_before_the_foe_has_moved(engine, foes_roll) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Rogue", "assassin", 3, "rapier")
        assert "Assassinate" in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert _hits(scene, mine, who, foe, action="sneak_attack") == 3
        foe_turn(scene, foe)
        assert sheet_of(foe)[ACTED]
        assert "Assassinate" not in swing_edges(mine, foe, scene.everyone, melee=True)[0]
        assert _hits(scene, mine, who, foe, action="sneak_attack") == 0
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Rogue", "assassin", 17, "rapier")
        assert _hits(scene, mine, who, foe, action="sneak_attack", so_far=20) == 17 + 37


def test_a_thief_throws_and_waves_wands_as_a_bonus_action(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(
            session, ["ogre"], "Rogue", "thief", 3, "rapier", "vial of acid",
            "wand of magic missiles",
        )  # fmt: skip
        options = {a["id"]: a for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert options["throw_acid"].get("bonus")
        assert next(a for key, a in options.items() if key.startswith("wand_")).get("bonus")


def test_a_thief_goes_twice_in_the_first_round(engine, monkeypatch) -> None:
    turns = []
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: turns.append(1))
    with Session(engine) as session:
        scene, _mine, _who, foe = _set(session, ["ogre"], "Rogue", "thief", 17, "rapier")
        foe.max_hp = foe.current_hp = 200
        session.commit()
        turns.clear()
        events = _resolve(session, scene.encounter, "weapon_attack", foe.id)
        assert any("Thief's Reflexes" in line for line in events) and not turns
        _dice_put_away(session)
        _resolve(session, scene.encounter, "sneak_attack", foe.id)
        assert turns


def test_supreme_sneak_keeps_the_thief_hidden(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Rogue", "thief", 9, "rapier")
        foe.max_hp = foe.current_hp = 200
        assert not offered("cunning_stealth", who, mine, scene.everyone)
        add_state(mine, "hidden")
        session.commit()
        _resolve(session, scene.encounter, "cunning_stealth", foe.id)
        assert "hidden" in conditions_of(mine)


def test_an_arcane_trickster_has_a_few_spells(engine) -> None:
    from dndllm26.game.spell_lists import cantrips, prepared, spell_card

    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Rogue", "arcane_trickster", 3, "rapier")
        assert len(cantrips(who)) == 2 and len(prepared(who)) == 3
        assert spell_card(who)["prepared_limit"] == 3
        ids = {a["id"] for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert "sleep" in ids


def test_psychic_blades_are_a_weapon_of_their_own(engine) -> None:
    from dndllm26.game.damage_types import blow_types
    from dndllm26.game.masteries import weapon_mastery
    from dndllm26.game.weapons import main_weapon, offhand_formula, wield

    with Session(engine) as session:
        scene, mine, who, foe = _set(
            session, ["orc", "goblin"], "Rogue", "soulknife", 9, "rapier", dexterity=16
        )
        assert main_weapon(who) == ("psychic blade", "1d6")
        assert offhand_formula(who) == "1d4+3" and weapon_mastery(who)[1] == "vex"
        assert blow_types("weapon_attack", who) == ("psychic",)
        ids = {a["id"] for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert {"offhand_attack", "mind_step"} <= ids
        assert rescues(scene, mine, who, foe, total=10, defense=13, natural=5)
        assert left(sheet_of(mine), who, "psi") == 7
        assert not rescues(scene, mine, who, foe, total=5, defense=13, natural=5)
        assert left(sheet_of(mine), who, "psi") == 7  # not spent when it doesn't help
        scene.encounter.status = "victory"
        session.commit()
        wield(session, who.campaign_id, who.id, "rapier")
        assert main_weapon(who)[0] == "rapier"
        wield(session, who.campaign_id, who.id, "psychic blade")
        assert main_weapon(who)[0] == "psychic blade"


def test_a_mind_rent_by_the_blade(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Rogue", "soulknife", 17, "rapier")
        landed(scene, mine, who, foe, action="sneak_attack", total=20)
        assert "stunned_long" in conditions_of(foe) and left(sheet_of(mine), who, "rend") == 0


def test_a_knack_spends_its_die_only_on_success(engine) -> None:
    from dndllm26.game.skills import psi_knack

    class Fours:
        def randint(self, _low: int, high: int) -> int:
            return min(4, high)

    with Session(engine) as session:
        _scene, _mine, who, _foe = _set(session, ["ogre"], "Rogue", "soulknife", 3, "rapier")
        who.skills_json = '["Stealth"]'
        assert psi_knack(who, "Stealth", 10, 13, dice=Fours()) == 4
        assert psi_knack(who, "Stealth", 5, 13, dice=Fours()) == 0
        assert psi_knack(who, "Arcana", 10, 13, dice=Fours()) == 0
        assert left(json.loads(who.resources_json), who, "psi") == 3


# --- Whole turns --------------------------------------------------------------------------------


PATHS_AND_CLASSES = [
    (klass, path) for klass, paths in __import__(
        "dndllm26.game.paths", fromlist=["PATHS"]).PATHS.items() for path in paths
]  # fmt: skip


@pytest.mark.parametrize(("klass", "path"), PATHS_AND_CLASSES)
def test_every_path_gets_through_a_round_with_every_move_it_has(engine, klass, path) -> None:
    """Each move that's offered can be made, and the foes take their turns after it."""
    for level in (3, 11, 20):
        with Session(engine) as session:
            scene, mine, who, _foe = _set(
                session, ["ogre", "orc", "goblin"], klass, path, level, "longsword", wisdom=16
            )
            for item in scene.foes():
                item.max_hp = item.current_hp = 300
                session.add(item)
            session.commit()
            tried: set[str] = set()
            for _step in range(14):
                detail = encounter_detail(session, who.campaign_id)
                if detail is None or detail["status"] != "active":
                    break
                options = {a["id"]: a for a in detail["legal_actions"]}
                fresh = [
                    key for key in options
                    if key not in tried and key not in {
                        "flee", "surrender", "move_lane", "study", "cunning_action",
                        "step_of_the_wind", "improvise",
                    }
                ]  # fmt: skip
                if not fresh:
                    break
                key = next((one for one in fresh if one in combat.MOVES), fresh[0])
                tried.add(key)
                option = options[key]
                target = None
                if option["requires_target"]:
                    side = "enemy" if option["target_type"] == "enemy" else "party"
                    fit = option.get("only_targets")
                    target = next(
                        c["id"] for c in detail["combatants"]
                        if c["side"] == side and not c["defeated"] and (not fit or c["id"] in fit)
                    )  # fmt: skip
                _resolve(session, scene.encounter, key, target, rolls=(12,), total=17)
                _dice_put_away(session)
                mine.current_hp = max(mine.current_hp, 30)
                session.add(mine)
                session.commit()


def test_companions_use_what_their_paths_give_them(engine) -> None:
    with Session(engine) as session:
        scene, _mine, _who, foe = _set(session, ["ogre"], "Fighter", "champion", 5, "longsword")
        foe.max_hp = foe.current_hp = 300
        friend = _friend(scene, hp=200)
        sheet = scene.sheet(friend)
        sheet.character_class = "Barbarian"
        sheet.resources_json = friend.resources_json = json.dumps(
            {"subclass": "berserker", "hero_level": 5}
        )
        session.commit()
        events: list[str] = []
        for _round in range(6):
            _run_automatic_turns(session, scene.encounter, events)
        assert any("Frenzy" in line for line in events)


def test_reactions_can_end_a_fight(engine, monkeypatch) -> None:
    """A riposte that fells the last foe wins the fight there and then."""
    monkeypatch.setattr(combat, "roll_formula", Table(d20=9, rest=8))
    with Session(engine) as session:
        scene, mine, _who, foe = _set(
            session, ["orc"], "Fighter", "battle_master", 5, "longsword", strength=20,
            more={"path_picks": {"maneuvers": ["riposte"]}},
        )  # fmt: skip
        mine.armor_class, foe.current_hp = 25, 5
        mine.lane = foe.lane = "front"
        session.commit()
        events: list[str] = []
        _run_automatic_turns(session, scene.encounter, events)
        assert scene.encounter.status == "victory" and any("Riposte" in line for line in events)


def test_the_fight_log_counts_the_blows_that_paths_add() -> None:
    from dndllm26.game.combat import summarise_fight

    told = summarise_fight(
        [
            "Mira Voss strikes back (Riposte) and hits Orc for 7 damage.",
            "Mira Voss swings again (Extra Attack) and hits Orc for 5 damage.",
        ],
        party=["Mira Voss"],
        rounds=2,
    )
    assert told["damage"] == [{"name": "Mira Voss", "dealt": 12}]


def test_an_extra_swing_says_what_it_is(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _set(session, ["ogre"], "Fighter", "champion", 5, "longsword")
        extra_attack(session, scene.encounter, mine, foe, scene.events, how="tries (A Test)",
                     more="1d6")  # fmt: skip
        assert "tries (A Test)" in scene.events[-1] or "tries (A Test)" in " ".join(scene.events)


def test_blows_that_cant_reach_the_back_lane_say_so(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["orc"], "Fighter", "champion", 3, "longsword")
        other = _another(scene)
        mine.lane, foe.lane, other.lane = "front", "front", "back"
        session.commit()
        options = {a["id"]: a for a in encounter_detail(session, who.campaign_id)["legal_actions"]}
        assert options["weapon_attack"]["only_targets"] == [foe.id]
        assert "only_targets" not in options["study"]

"""Spells by the 2024 book, one engine for the hero and for companions."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Combatant, Encounter
from dndllm26.game import combat
from dndllm26.game.casting import casting_by, choose_spell, companion_cantrip, spell_numbers
from dndllm26.game.combat import _run_automatic_turns, encounter_detail
from dndllm26.game.dice import RollResult
from dndllm26.game.spell_effects import (
    Casting,
    cast,
    field_harm,
    ray_count,
    spell_dice,
    spell_line,
    standing_spells,
    strike_again,
)
from dndllm26.game.spell_states import holds, idle_turn, next_turn, ongoing_harm, shake_off
from dndllm26.game.spells import SPELLS
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import _dice_put_away, begin


class Table:
    """Dice that always show the same face: a die of 20 its own, the rest another."""

    def __init__(self, d20: int = 10, rest: int = 3) -> None:
        self.d20, self.rest = d20, rest
        self.asked: list[str] = []

    def __call__(self, formula: str, random_source=None) -> RollResult:
        from dndllm26.game.dice import roll_formula

        self.asked.append(formula)
        table = self

        class Source:
            def randint(self, _low: int, high: int) -> int:
                return min(high, table.d20 if high == 20 else table.rest)

        return roll_formula(formula, random_source=Source())


@pytest.fixture
def foes_roll(monkeypatch):
    """What foes roll on their saves."""
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _ready(
    session: Session, klass: str, foes: list[str], key: str, *, level: int = 9, roll=None, **more
) -> Casting:
    encounter, who = begin(session, foes, "dagger", klass=klass, level=level, **more)
    everyone = list(
        session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    )
    mine = next(item for item in everyone if item.side == "party")
    return casting_by(session, encounter, mine, who, everyone, key, [], roll=roll or Table())


def _foes(c: Casting) -> list[Combatant]:
    return [item for item in c.everyone if item.side == "enemy"]


def _states(item: Combatant) -> list[str]:
    return json.loads(item.conditions_json)


# --- Numbers -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "level", "extra", "mod", "dice"),
    [
        ("fire_bolt", 1, 0, 3, "1d10"), ("fire_bolt", 5, 0, 3, "2d10"),
        ("fire_bolt", 17, 0, 3, "4d10"), ("eldritch_blast", 11, 0, 3, "1d10"),
        ("cure_wounds", 1, 0, 3, "2d8+3"), ("cure_wounds", 5, 2, 4, "6d8+4"),
        ("healing_word", 1, 0, 3, "2d4+3"), ("fireball", 5, 1, 4, "9d6"),
        ("heal", 13, 1, 5, "=80"), ("magic_missile", 1, 1, 3, "4d4+4"),
        ("ice_storm", 7, 1, 4, "3d10+4d6"), ("disintegrate", 11, 1, 4, "13d6+40"),
        ("false_life", 1, 1, 3, "2d4+9"), ("spiritual_weapon", 3, 0, 3, "1d8+3"),
    ],
)  # fmt: skip
def test_dice_grow_with_level_slot_and_ability(key, level, extra, mod, dice) -> None:
    assert spell_dice(key, level, extra, mod) == dice


def test_rays_and_beams() -> None:
    assert [ray_count("eldritch_blast", level, 0) for level in (1, 5, 11, 17)] == [1, 2, 3, 4]
    assert ray_count("scorching_ray", 3, 0) == 3 and ray_count("scorching_ray", 5, 2) == 5


def test_a_spells_small_print_says_what_matters() -> None:
    line = spell_line("fireball", 5)
    assert "8d6 fire" in line and "Dexterity save for half" in line and "up to 4 foes" in line
    assert "concentration" in spell_line("hold_person", 3)


def test_casters_use_their_own_ability_for_spells_and_their_arm_for_weapons(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "guiding_bolt", level=5, wisdom=18, strength=8)
        assert spell_numbers(c.character) == (7, 15, 4)
        assert c.caster.attack_bonus < 7


# --- Damage and saves --------------------------------------------------------------------------


def test_a_fireball_takes_in_four_and_a_save_halves_it(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "fireball")
        ogre = _foes(c)[0]
        for index in range(5):
            goblin = Combatant(encounter_id=c.encounter.id, name=f"Goblin {index}", side="enemy",
                               max_hp=40, current_hp=40, armor_class=12, lane="front",
                               resources_json='{"enemy_key": "goblin"}')  # fmt: skip
            session.add(goblin)
            c.everyone.append(goblin)
        session.flush()
        foes_roll.d20 = 1
        cast(c, ogre, total=28)
        assert ogre.current_hp == ogre.max_hp - 28
        assert sum(item.current_hp < item.max_hp for item in _foes(c)) == 4
        foes_roll.d20 = 20
        c.events.clear()
        cast(c, ogre, total=20)
        assert ogre.current_hp == ogre.max_hp - 38
        assert "(half)" in c.events[0]


def test_each_ray_rolls_to_hit_and_turns_to_another_foe_when_one_falls(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre", "ogre"], "scorching_ray", roll=Table(15, 6))
        first, second = _foes(c)
        first.current_hp = 5
        cast(c, first)
        assert first.defeated
        assert second.current_hp < second.max_hp
        assert sum("Scorching Ray" in line for line in c.events) == 3


def test_agonizing_blast_adds_charisma_to_every_beam(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Warlock", ["ogre"], "eldritch_blast", level=5, charisma=18,
                   roll=Table(15, 2))  # fmt: skip
        ogre = _foes(c)[0]
        cast(c, ogre)
        assert ogre.max_hp - ogre.current_hp == 2 * (2 + 4)


def test_a_natural_20_doubles_the_dice_and_not_the_bonus(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "guiding_bolt", roll=Table(20, 3))
        ogre = _foes(c)[0]
        cast(c, ogre)
        assert ogre.max_hp - ogre.current_hp == 8 * 3
        assert "lit" in _states(ogre)


def test_magic_missile_never_misses(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "magic_missile")
        cast(c, _foes(c)[0], total=11)
        assert _foes(c)[0].max_hp - _foes(c)[0].current_hp == 11


def test_vampiric_touch_heals_half(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Warlock", ["ogre"], "vampiric_touch", roll=Table(15, 4))
        c.caster.current_hp = 10
        cast(c, _foes(c)[0])
        assert c.caster.current_hp == 16


# --- States ------------------------------------------------------------------------------------


def test_a_held_foe_loses_its_turn_and_saves_at_the_end_of_it(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["bandit"], "hold_person")
        bandit = _foes(c)[0]
        cast(c, bandit)
        assert "paralyzed" in _states(bandit)
        assert idle_turn(bandit, c.events)
        shake_off(bandit, c.events, Table(d20=2))
        assert "paralyzed" in _states(bandit)
        shake_off(bandit, c.events, Table(d20=20))
        assert "paralyzed" not in _states(bandit) and holds(bandit) == {}
        assert any("breaks free" in line for line in c.events)


def test_hold_person_works_on_people_only(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["wolf"], "dagger", klass="Wizard", level=9)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "hold_person" not in ids and "fire_bolt" in ids
        with pytest.raises(ValidationError):
            _resolve(session, encounter, "hold_person", 1)


def test_sleep_by_the_new_book(engine, foes_roll) -> None:
    """A failed save makes a foe drowsy; a second one puts it to sleep; the undead never sleep."""
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["bandit"], "sleep")
        bandit = _foes(c)[0]
        cast(c, bandit)
        assert "drowsy" in _states(bandit)
        shake_off(bandit, c.events, Table(d20=2))
        assert "sleeping" in _states(bandit) and "drowsy" not in _states(bandit)
        from dndllm26.game.spell_states import strike

        strike(bandit, 1)
        assert "sleeping" not in _states(bandit)
        c = _ready(session, "Wizard", ["skeleton"], "sleep")
        cast(c, _foes(c)[0])
        assert _states(_foes(c)[0]) == []


def test_losing_concentration_lets_everyone_go(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["bandit", "bandit"], "web")
        cast(c, _foes(c)[0])
        assert all("restrained" in _states(item) for item in _foes(c))
        c2 = casting_by(session, c.encounter, c.caster, c.character, c.everyone, "haste", c.events)
        cast(c2, c.caster)
        assert not any("restrained" in _states(item) for item in _foes(c))
        assert "hasted" in _states(c.caster)
        assert any("Web ends" in line for line in c.events)


def test_command_and_color_spray_pass(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["bandit"], "command")
        bandit = _foes(c)[0]
        cast(c, bandit)
        assert idle_turn(bandit, c.events) and not idle_turn(bandit, c.events)
        c = _ready(session, "Wizard", ["bandit"], "color_spray")
        bandit = _foes(c)[0]
        cast(c, bandit)
        next_turn(c.everyone)
        assert "blinded" in _states(bandit)
        next_turn(c.everyone)
        assert "blinded" not in _states(bandit)


def test_flames_and_nightmares_bite_each_turn(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "phantasmal_killer")
        ogre = _foes(c)[0]
        cast(c, ogre, total=20)
        before = ogre.current_hp
        assert ongoing_harm(ogre, c.events, Table(rest=5)) is False
        assert before - ogre.current_hp == 20


def test_flesh_to_stone_takes_three_failures(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "flesh_to_stone", level=11)
        ogre = _foes(c)[0]
        cast(c, ogre)
        shake_off(ogre, c.events, Table(d20=1))
        assert not ogre.defeated
        shake_off(ogre, c.events, Table(d20=1))
        assert ogre.defeated and any("turns to stone" in line for line in c.events)


def test_a_banished_foe_is_gone_and_the_fight_is_won(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "banishment")
        cast(c, _foes(c)[0])
        session.commit()
        assert combat._no_foes_standing(session, c.encounter)


# --- Spells that go on -------------------------------------------------------------------------


def test_guardian_spirits_burn_the_front_lane_every_turn(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "spirit_guardians")
        ogre = _foes(c)[0]
        ogre.lane = "front"
        cast(c, ogre, total=0)
        before = ogre.current_hp

        def make(caster, key, _facts):
            return casting_by(session, c.encounter, caster, c.character, c.everyone, key,
                              c.events, roll=Table(rest=4))  # fmt: skip

        field_harm(make, ogre, c.everyone)
        field_harm(make, ogre, c.everyone)
        assert before - ogre.current_hp == 24
        ogre.lane = "back"
        field_harm(make, ogre, c.everyone)
        assert before - ogre.current_hp == 24


def test_a_cloud_catches_a_foe_once_more_unless_it_cant_get_out(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "cloudkill")
        ogre = _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 300
        cast(c, ogre, total=10)

        def make(caster, key, _facts):
            return casting_by(session, c.encounter, caster, c.character, c.everyone, key,
                              c.events, roll=Table(rest=4))  # fmt: skip

        for _turn in range(3):
            field_harm(make, ogre, c.everyone)
        assert 300 - ogre.current_hp == 10 + 20


def test_a_spiritual_weapon_strikes_again_for_a_bonus_action(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["troll"], "mace", klass="Cleric", level=5, wisdom=18)
        troll = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        _resolve(session, encounter, "spiritual_weapon", troll.id)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert "spiritual_weapon" in standing_spells(me)
        slots = json.loads(me.resources_json)["spell_slots"]["2"]
        sheet = json.loads(me.resources_json)
        sheet.pop("bonus_used", None)
        me.resources_json = json.dumps(sheet)
        session.add(me)
        session.commit()
        _dice_put_away(session)
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert actions["again_spiritual_weapon"]["bonus"] is True
        _resolve(session, encounter, "again_spiritual_weapon", troll.id)
        session.refresh(me)
        assert json.loads(me.resources_json)["spell_slots"]["2"] == slots


def test_a_marked_foe_that_falls_frees_the_mark_to_move(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Ranger", ["bandit", "bandit"], "hunters_mark", level=5)
        first, second = _foes(c)
        cast(c, first)
        first.defeated = True
        strike_again(c, second)
        assert "marked" in _states(second)


# --- Wards and reactions -----------------------------------------------------------------------


def test_wards_do_what_they_say(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["bandit"], "mirror_image")
        cast(c, None)
        assert json.loads(c.caster.resources_json)["images"] == 3
        c = _ready(session, "Cleric", ["bandit"], "shield_of_faith")
        before = combat._effective_defense(c.caster)
        cast(c, c.caster)
        assert combat._effective_defense(c.caster) == before + 2
        c = _ready(session, "Bard", ["bandit"], "heroism", charisma=16)
        cast(c, c.caster)
        assert json.loads(c.caster.resources_json)["temp_hp"] == 3


def test_shield_goes_up_only_when_it_helps(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["bandit"], "shield")
        me, used = c.caster, set()
        assert not combat.shield_reaction(session, me, 25, 12, used, c.events)
        assert combat.shield_reaction(session, me, 14, 12, used, c.events)
        assert "shielded" in _states(me) and me.id in used
        me.conditions_json = "[]"
        assert not combat.shield_reaction(session, me, 14, 12, used, c.events)  # one reaction
        sheet = json.loads(me.resources_json)
        me.resources_json = json.dumps({**sheet, "reactions_off": ["shield"]})
        assert not combat.shield_reaction(session, me, 14, 12, set(), c.events)


def test_one_slot_a_turn(engine) -> None:
    """2024: a bonus-action spell from a slot leaves only cantrips and the like for the action."""
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "mace", klass="Cleric", level=5)
        who.current_hp = 20
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = 20
        session.add_all([who, me])
        session.commit()
        _resolve(session, encounter, "healing_word", me.id)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "sacred_flame" in ids and "guiding_bolt" not in ids


def test_a_smite_that_misses_keeps_its_slot(engine, monkeypatch) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword", klass="Paladin", level=5)
        ogre = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        events = _resolve(session, encounter, "divine_smite", ogre.id, hit=False)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert json.loads(me.resources_json)["spell_slots"]["1"] == 4
        assert any("saved for a blow that lands" in line for line in events)


# --- Companions --------------------------------------------------------------------------------


def test_companions_cast_their_own_cantrips(engine, foes_roll) -> None:
    with Session(engine) as session:
        c = _ready(session, "Cleric", ["ogre"], "sacred_flame", level=5)
        assert companion_cantrip(session, c.encounter, c.caster, c.character, c.everyone, c.events,
                                 roll=Table(rest=5))  # fmt: skip
        assert any("Sacred Flame" in line or "Toll the Dead" in line for line in c.events)


def test_companions_pick_the_blast_for_a_crowd_and_keep_slots_for_small_fry(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["goblin", "goblin"], "fire_bolt")
        assert choose_spell(c.character, c.caster, c.everyone, 3) is None
        c = _ready(session, "Wizard", ["ogre", "ogre"], "fire_bolt")
        key, _flag = choose_spell(c.character, c.caster, c.everyone, 3)
        assert SPELLS[key].dice


def test_every_spell_can_be_cast_without_falling_over(engine, foes_roll) -> None:
    for key, spell in SPELLS.items():
        if key == "counterspell" or spell.power:  # a reaction; what items do is in test_relics.py
            continue
        klass = {"B": "Bard", "C": "Cleric", "D": "Druid", "P": "Paladin", "R": "Ranger",
                 "S": "Sorcerer", "K": "Warlock", "W": "Wizard"}[spell.classes[-1]]  # fmt: skip
        with Session(engine) as session:
            c = _ready(session, klass, ["bandit", "bandit"], key, level=20, roll=Table(15, 3))
            target = c.caster if spell.does in {"heal", "vigor"} or (
                spell.does in {"ward", "word"} and spell.who != "enemy"
            ) else _foes(c)[0]  # fmt: skip
            if spell.does == "smite":
                from dndllm26.game.spell_effects import smite_after, smite_lands

                smite_lands(c, target, critical=False)
                smite_after(c, target)
                continue
            cast(c, target)
            assert c.events, key
            if spell.again:
                strike_again(c, _foes(c)[0] if spell.does != "heal" else c.caster)
            session.commit()
            encounter = session.get(Encounter, c.encounter.id)
            _run_automatic_turns(session, encounter, c.events)


def test_the_app_explains_every_state_a_spell_can_lay() -> None:
    from pathlib import Path

    words = (Path(__file__).parents[3] / "frontend/src/lib/conditions.ts").read_text("utf-8")
    known = words[words.index("const EFFECTS") :]
    moves = {"", "driven", "pulled"}  # these move the foe and are gone
    missing = [
        spell.state
        for spell in SPELLS.values()
        if spell.state not in moves and f"\n  {spell.state}: " not in known
    ]
    assert missing == []


def test_the_fight_summary_counts_spell_damage() -> None:
    lines = [
        "Vex's Fireball hits Ogre for 28 and Orc for 14 (half) fire damage. Orc falls.",
        "Vex hits Ogre with Fire Bolt for 9 damage.",
        "Mara's Burning Hands hit Ogre for 10 fire damage.",
        "Ogre hits Vex for 12 damage.",
        "Vex swings again (Extra Attack) and hits Ogre for 5 damage.",
    ]
    summary = combat.summarise_fight(lines, party=["Vex", "Mara"], rounds=2)
    assert summary["damage"] == [{"name": "Vex", "dealt": 56}, {"name": "Mara", "dealt": 10}]

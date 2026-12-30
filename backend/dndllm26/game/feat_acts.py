"""What the newer feats and the epic boons do: the moves they add to the fight panel, and what goes
off by itself at the same moments as for paths and folk (path_fights.py asks here).

What older feats do to an attack is in feat_fights.py, and the spells feats bring in feat_magic.py.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.catalog import CLASSES, proficiency_bonus
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RollResult, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.feat_fights import CROSSBOWS, POLES, held_by, note
from dndllm26.game.feats import feats_of, has_feat
from dndllm26.game.inspiration import LUCK_USED, luck_left
from dndllm26.game.path_choices import picks
from dndllm26.game.path_fights import (
    Scene,
    _react,
    _ready,
    first,
    foe_saves,
    marked,
    note_turn,
    path_dc,
    too_big,
    up,
)
from dndllm26.game.path_pools import left, spend
from dndllm26.game.scores import modifier
from dndllm26.game.spell_states import add_state, drop_state, key_of, sheet_of, strike, write
from dndllm26.game.weapons import main_entry, main_weapon

Roller = Callable[..., RollResult]
KITS = frozenset({"healer's kit", "healers kit"})
REACHED = "reached"  # the foes that have already come within a polearm's reach
FATE_REACH = 5  # what 2d4 come to on average: more than this is thrown away
LOADED = CROSSBOWS | {"pistol", "musket", "blowgun"}
MIND = ("intelligence", "wisdom", "charisma")
# People and beasts a horse is bigger than: anything that isn't large or huge itself.
LARGE = frozenset(
    """ogre brown_bear manticore wyvern gelatinous_cube giant_scorpion giant_spider dire_wolf owlbear
    young_white_dragon young_blue_dragon young_green_dragon young_black_dragon ettin troll crocodile lion
    ankheg ochre_jelly griffon winter_wolf phase_spider nightmare black_pudding bulette shambling_mound
    air_elemental earth_elemental fire_elemental water_elemental chimera vrock oni stone_golem iron_golem
    pit_fiend axe_beak camel constrictor_snake draft_horse elk giant_bat giant_lizard giant_owl
    riding_horse swarm_of_bats giant_eagle giant_goat giant_hyena giant_octopus giant_seahorse giant_toad
    giant_vulture hippogriff tiger warhorse warhorse_skeleton worg allosaurus giant_boar hunter_shark
    merrow minotaur_skeleton ogre_zombie pegasus plesiosaurus polar_bear rhinoceros saber_toothed_tiger
    chuul hippopotamus lamia gorgon otyugh roper salamander unicorn drider invisible_stalker
    young_brass_dragon shield_guardian young_copper_dragon cloaker hezrou spirit_naga young_bronze_dragon
    bone_devil clay_golem glabrezu young_silver_dragon aboleth guardian_naga young_gold_dragon djinni
    efreeti horned_devil sphinx_of_lore nalfeshnee ice_devil marilith planetar sphinx_of_valor solar
    minotaur young_dragon centaur rug_of_smothering""".split()
)
HORSES = re.compile(r"\b(?:horse|warhorse|pony|mule|camel|elephant|steed)\b", re.I)


def _has(item: Combatant, feat: str) -> bool:
    return feat in feats_of(item.resources_json)


# --- As a fight begins ----------------------------------------------------------------------------


def carried_in(character: Character) -> dict[str, Any]:
    """What feats put on the fighter's sheet as the fight begins."""
    from dndllm26.game.armor import shield_in_use
    from dndllm26.game.feat_magic import energies

    feats = feats_of(character.resources_json)
    found: dict[str, Any] = {}
    if "shield_master" in feats and shield_in_use(character):
        found["interposes"] = True
    if tough := energies(character):
        found["path_resist"] = sorted(tough)
    if "boon_fate" in feats:  # it's ready again with every roll for initiative
        used = json.loads(character.resources_json or "{}").get("path_used", {})
        found["path_used"] = {**used, "fate": 0}
    return found


def in_the_saddle(character: Character, place: str) -> bool:
    """Whether a Mounted Combatant can fight from the horse they own: not in a cellar or a chapel."""
    from dndllm26.game.darkness import INDOORS, UNDERGROUND

    if not has_feat(character, "mounted_combatant"):
        return False
    if UNDERGROUND.search(place or "") or INDOORS.search(place or ""):
        return False
    return any(HORSES.search(str(entry)) for entry in json.loads(character.inventory_json or "[]"))


def swap_places(
    everyone: Sequence[Combatant], sheet: Callable[[Combatant], Character | None],
    events: list[str],
) -> None:  # fmt: skip
    """Alert: once the order is rolled, trade places in it with a willing friend."""
    for item in everyone:
        character = sheet(item) if item.side == "party" else None
        if character is None or not has_feat(character, "alert"):
            continue
        wish = next(iter(picks(character, "initiative_swap")), "keep_place")
        friends = [one for one in everyone
                   if one.side == "party" and one is not item and one.character_id
                   and one.current_hp > 0]  # fmt: skip
        if wish == "give_place":
            other = min(friends, key=lambda one: one.initiative, default=None)
            better = other is not None and other.initiative < item.initiative
        elif wish == "take_place":
            other = max(friends, key=lambda one: one.initiative, default=None)
            better = other is not None and other.initiative > item.initiative
        else:
            continue
        if other is not None and better:
            item.initiative, other.initiative = other.initiative, item.initiative
            events.append(f"{item.name} and {other.name} trade places in the order (Alert).")


# --- Attacks --------------------------------------------------------------------------------------


def one_shot(character: Character) -> bool:
    """Loading: a crossbow or a gun is good for one shot an action, except in an expert's hands."""
    name = main_weapon(character)[0]
    if name not in LOADED:
        return False
    return not (name in CROSSBOWS and has_feat(character, "crossbow_expert"))


def fits_unarmed(character: Character) -> bool:
    return not main_entry(character)


def feat_landed(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant
) -> None:  # fmt: skip
    """What a landed blow sets off: the Grappler's grip, the Crusher's shove."""
    if foe.defeated or "wild_shape" in conditions_of(actor):
        return
    if (
        _has(actor, "grappler") and fits_unarmed(character) and foe.lane == "front"
        and actor.lane == "front" and not too_big(foe) and "grappled" not in conditions_of(foe)
        and first(actor, "punch_and_grab")
    ):  # fmt: skip
        dc = path_dc(character, "strength")
        body = max(("strength", "dexterity"), key=lambda one: _save_of(foe, one))
        if foe_saves(scene, foe, body, dc):
            scene.tell(f"{foe.name} twists out of {actor.name}'s grip.")
        else:
            add_state(foe, "grappled")
            sheet = sheet_of(foe)
            sheet["grappled_by"], sheet["grapple_dc"] = actor.name, dc
            write(foe, sheet)
            scene.tell(f"{actor.name} punches, and grabs hold of {foe.name} (Punch and Grab).")
    if (
        _has(actor, "crusher") and foe.lane == "front" and not too_big(foe)
        and _blunt(character) and picks(character, "crushing") == ["drive_back"]
        and first(actor, "crushed")
    ):  # fmt: skip
        foe.lane = "back"
        scene.tell(f"The blow drives {foe.name} to the back lane (Crusher).")


def _save_of(foe: Combatant, ability: str) -> int:
    from dndllm26.game.bosses import foe_save_bonus

    return foe_save_bonus(foe, ability)


def _blunt(character: Character) -> bool:
    from dndllm26.game.damage_types import weapon_type

    return weapon_type(main_weapon(character)[0]) == "bludgeoning"


# --- Foes' turns ----------------------------------------------------------------------------------


def _strikes(item: Combatant) -> bool:
    from dndllm26.game.combat import strikes_up_close

    return strikes_up_close(item)


def meets_the_charge(scene: Scene, foe: Combatant, target: Combatant, *, melee: bool) -> None:
    """Polearm Master: a foe that comes within reach runs onto the point first."""
    if not melee or target.lane != "front" or not _has(target, "polearm_master") or not up(target):
        return
    reached = list(held_by(target).get(REACHED, []))
    character = scene.sheet(target)
    if character is None or foe.id in reached:
        return
    note(target, **{REACHED: [*reached, foe.id]})
    if main_weapon(character)[0] not in POLES or not _ready(scene, target):
        return
    _react(scene, target)
    scene.swing(target, foe, "meets the foe with the point (Reactive Strike)")


def guardian(scene: Scene, foe: Combatant, victim: Combatant) -> None:
    """Sentinel: a foe in the front line that hits somebody else turns its back on you."""
    if foe.defeated or foe.lane != "front" or victim.side != "party":
        return
    for item in scene.party():
        if item is victim or item.lane != "front" or not _has(item, "sentinel"):
            continue
        if _ready(scene, item) and _strikes(item):
            _react(scene, item)
            scene.swing(item, foe, "makes it pay for looking away (Sentinel)")
            return


def interposes(item: Combatant, events: list[str]) -> bool:
    """Shield Master: a made Dexterity save, and the shield takes the other half."""
    if not held_by(item).get("interposes") or marked(item, "reacted"):
        return False
    if {"paralyzed", "sleeping", "stunned"} & conditions_of(item):
        return False
    note_turn(item, "reacted")
    events.append(f"{item.name} ducks behind the shield and takes none of it (Interpose Shield).")
    return True


def answers_foul_shot(
    item: Combatant, foes: Sequence[Combatant], element: str | None, events: list[str],
    roll: Roller = roll_formula,
) -> bool:  # fmt: skip
    """Energy Redirection: damage of a kind the boon knows is thrown on at a foe."""
    sheet = held_by(item)
    if (
        not element or not _has(item, "boon_energy_resistance") or marked(item, "reacted")
        or element not in sheet.get("path_resist", []) or not up(item)
    ):  # fmt: skip
        return False
    standing = [foe for foe in foes if up(foe)]
    if not standing:
        return False
    note_turn(item, "reacted")
    foe = min(standing, key=lambda one: one.current_hp)
    lift = int(sheet.get("con_mod", 0))
    dc = 8 + lift + proficiency_bonus(int(sheet.get("hero_level", 1)))
    from dndllm26.game.bosses import _foe_save_roll

    if _foe_save_roll(foe, None, "dexterity") >= dc:
        events.append(f"{item.name} throws the {element} on, and {foe.name} jumps clear of it.")
        return True
    hurt, _verdict = temper(key_of(foe), max(1, roll("2d12").total + lift), (element,))
    strike(foe, hurt)
    events.append(
        f"{item.name} throws the {element} on at {foe.name} for {hurt} (Energy Redirection)"
        + (", and it falls." if foe.defeated else ".")
    )
    return True


def shadowy(item: Combatant) -> bool:
    """Shadowy Form: in the dark, everything but psychic and radiant damage does half."""
    return _has(item, "boon_night_spirit") and _dark(item)


def _dark(item: Combatant) -> bool:
    return bool(held_by(item).get("dark")) or bool({"shadowed", "unseen"} & conditions_of(item))


def parting_shots(scene: Scene, runners: Sequence[Combatant]) -> list[str]:
    """Foes that break and run turn their backs: whoever stands beside them in the front line gets a
    swing, and a War Caster sends a cantrip after them. Returns the names of those who are stopped by
    it, by a Sentinel or a paladin sworn to vengeance."""
    from dndllm26.game.subclasses import subclass_of

    stopped = []
    for item in scene.party():
        running = [foe for foe in runners if up(foe) and foe.lane == "front"]
        if not running or scene.encounter.status != "active":
            break
        if item.lane != "front" or not _ready(scene, item):
            continue
        character = scene.sheet(item)
        prey, before = min(running, key=lambda foe: foe.current_hp), 0
        before = prey.current_hp
        if _strikes(item):
            _react(scene, item)
            scene.swing(item, prey, "strikes as it turns to run")
        elif character is not None and _has(item, "war_caster") and _cantrip(scene, item, prey):
            _react(scene, item)
        else:
            continue
        oath = character is not None and character.level >= 7 and (
            subclass_of(item.resources_json) == "vengeance"
        )  # fmt: skip
        if up(prey) and prey.current_hp < before and (oath or _has(item, "sentinel")):
            stopped.append(prey.name)
    return stopped


def _cantrip(scene: Scene, caster: Combatant, foe: Combatant) -> bool:
    """War Caster's Reactive Spell: the best cantrip that hurts."""
    from dndllm26.game.casting import casting_by
    from dndllm26.game.spell_effects import cast
    from dndllm26.game.spell_lists import spells_of
    from dndllm26.game.spells import SPELLS

    character = scene.sheet(caster)
    if character is None:
        return False
    key = next(
        (one for one in spells_of(character)
         if SPELLS[one].level == 0 and SPELLS[one].does in {"attack", "save"} and SPELLS[one].dice),
        None,
    )  # fmt: skip
    if key is None:
        return False
    scene.tell(f"{caster.name} sends {SPELLS[key].name} after it (Reactive Spell).")
    cast(casting_by(scene.session, scene.encounter, caster, character, scene.everyone, key,
                    scene.events, roll=scene.roll), foe)  # fmt: skip
    return True


# --- Fate, and what comes back --------------------------------------------------------------------


def fate_lifts(
    item: Combatant, short: int, events: list[str], roll: Roller = roll_formula, *, why: str = ""
) -> int:
    """Boon of Fate: 2d4 on a roll that falls `short` by a little. Returns what they add."""
    if short <= 0 or short > FATE_REACH or not _has(item, "boon_fate"):
        return 0
    sheet = sheet_of(item)
    used = sheet.setdefault("path_used", {})
    if int(used.get("fate", 0)):
        return 0
    used["fate"] = 1
    write(item, sheet)
    lift = roll("2d4").total
    events.append(
        f"Fate leans over {item.name}'s shoulder: {lift:+d}"
        + (f" {why}" if why else "")
        + (", and that's enough." if lift >= short else ", and that isn't enough.")
    )
    return lift


def fate_in_the_story(character: Character, short: int, roll: Roller = roll_formula) -> int:
    """The same on a check outside a fight. Returns what it adds."""
    sheet = json.loads(character.resources_json or "{}")
    if not 0 < short <= FATE_REACH or "boon_fate" not in sheet.get("feats", []):
        return 0
    if not left(sheet, character, "fate"):
        return 0
    spend(sheet, character, "fate")
    character.resources_json = json.dumps(sheet)
    return roll("2d4").total


def recalls(character: Character, slot: int, roll: Roller = roll_formula) -> bool:
    """Boon of Spell Recall: a d4 that shows the slot's own level, and it isn't spent."""
    return 1 <= slot <= 4 and has_feat(character, "boon_spell_recall") and roll("1d4").total == slot


def steady_hands(
    character: Character | None, dice: str, rolls: Sequence[int], roll: Roller = roll_formula
) -> int:
    """Healer: a 1 on a healing die is rolled again. Returns the difference that makes."""
    if character is None or not has_feat(character, "healer"):
        return 0
    return _again(dice, rolls, roll)


def _again(dice: str, rolls: Sequence[int], roll: Roller) -> int:
    sides: list[int] = []
    for count, faces in re.findall(r"(\d*)d(\d+)", dice):
        sides += [int(faces)] * int(count or 1)
    return sum(
        roll(f"1d{faces}").total - 1
        for shown, faces in zip(rolls, sides, strict=False) if shown == 1
    )  # fmt: skip


def adept_ones(item: Combatant, types: Sequence[str], rolls: Sequence[int]) -> int:
    """Elemental Adept: a 1 on the spell's dice counts as 2. Returns what that adds."""
    feats = feats_of(item.resources_json)
    if not types or not all(f"elemental_adept_{kind}" in feats for kind in types):
        return 0
    return sum(shown == 1 for shown in rolls)


def fortified(item: Combatant, character: Character | None) -> int:
    """Boon of Fortitude: once a turn whoever recovers hit points recovers a little more. Heals it,
    and returns how much."""
    if character is None or not _has(item, "boon_fortitude") or item.current_hp <= 0:
        return 0
    more = min(modifier(character, "constitution"), item.max_hp - item.current_hp)
    if more <= 0 or not first(item, "fortified"):
        return 0
    item.current_hp += more
    return more


# --- The moves ------------------------------------------------------------------------------------


def _carries_kit(character: Character) -> bool:
    from dndllm26.game.inventory import parse_entry

    return any(
        (parsed := parse_entry(str(entry))) and parsed[0].casefold() in KITS
        for entry in json.loads(character.inventory_json or "[]")
    )


def _hit_dice(item: Combatant) -> int:
    sheet = sheet_of(item)
    return int(sheet.get("hit_dice", sheet.get("hero_level", 1)) or 0)


def in_need(everyone: Sequence[Combatant]) -> list[Combatant]:
    """Friends a healer can patch up: hurt, or down, with a hit die left to spend."""
    return [
        item for item in everyone
        if item.side == "party" and item.character_id and not item.defeated
        and item.current_hp < item.max_hp and _hit_dice(item) > 0
    ]  # fmt: skip


def feat_offers(
    key: str, character: Character, hero: Combatant, everyone: Sequence[Combatant]
) -> bool:
    if key == "battle_medic":
        return _carries_kit(character) and bool(in_need(everyone))
    if key == "ill_luck":
        return luck_left(character) > 0 and int(sheet_of(hero).get(LUCK_USED, 0)) < _luck(character)
    if key == "escape_artist":
        return hero.lane == "front" or bool({"restrained", "grappled"} & conditions_of(hero))
    if key == "recover_vitality":
        return hero.current_hp < hero.max_hp
    if key == "merge_with_shadows":
        return _dark(hero)
    return True


def _luck(character: Character) -> int:
    used = int(json.loads(character.resources_json or "{}").get(LUCK_USED, 0))
    return luck_left(character) + used


def vitality_dice(character: Character, hero: Combatant) -> int:
    """As many d10s as the wounds call for."""
    lost = hero.max_hp - hero.current_hp
    return min(left(sheet_of(hero), character, "vitality"), max(1, -(-lost * 2 // 11)))


def feat_dice(key: str, character: Character, hero: Combatant) -> str:
    """What the player rolls for these moves, or '' when there's nothing to roll."""
    if key == "battle_medic":  # the patient's hit die: nearly always the hero's own
        return f"1d{int(CLASSES[character.character_class]['hit_die'])}"
    if key == "recover_vitality":
        return f"{vitality_dice(character, hero)}d10"
    return ""


def _medic(scene: Scene, hero: Combatant, character: Character, target, total: int) -> None:
    patient = target or hero
    other = scene.sheet(patient)
    if patient is not hero and other is not None:  # their own die, not the healer's
        total = scene.d(f"1d{int(CLASSES[other.character_class]['hit_die'])}")
    if total == 1:
        total = scene.d(f"1d{int(CLASSES[(other or character).character_class]['hit_die'])}")
    note(patient, hit_dice=max(0, _hit_dice(patient) - 1))
    healed = min(
        patient.max_hp - patient.current_hp, max(1, total) + proficiency_bonus(character.level)
    )
    patient.current_hp += healed
    patient.death_successes = patient.death_failures = 0
    healed += fortified(patient, other)
    who = "" if patient is hero else f" to {patient.name}"
    scene.tell(f"{hero.name} works fast with the healer's kit: {healed} HP{who} (Battle Medic).")


def _ill_luck(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    note(hero, **{LUCK_USED: int(sheet_of(hero).get(LUCK_USED, 0)) + 1})
    add_state(hero, "ill_luck")
    scene.tell(f"{hero.name} has a good feeling about the next blow: it's going to miss.")


def _shove(scene: Scene, hero: Combatant, character: Character, foe: Combatant, _total) -> None:
    dc = path_dc(character, max(MIND, key=lambda one: modifier(character, one)))
    if foe_saves(scene, foe, "strength", dc):
        scene.tell(f"{foe.name} braces against {hero.name}'s mind and stays where it is.")
        return
    foe.lane = "back" if foe.lane == "front" else "front"
    scene.tell(f"Something unseen throws {foe.name} to the {foe.lane} lane (Telekinetic Shove).")


def _blink(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    add_state(hero, "blink_ready")
    scene.tell(f"{hero.name} is already half somewhere else (Blink Steps).")


def blinks_away(hero: Combatant, events: list[str]) -> None:
    """The attack or the spell is done: on to the other lane."""
    if "blink_ready" not in conditions_of(hero) or hero.current_hp <= 0:
        return
    drop_state(hero, "blink_ready")
    drop_state(hero, "restrained")
    hero.lane = "back" if hero.lane == "front" else "front"
    events.append(f"{hero.name} blinks to the {hero.lane} lane (Boon of Dimensional Travel).")


def _escape(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    for state in ("restrained", "grappled"):
        drop_state(hero, state)
    hero.lane = "back"
    scene.tell(f"{hero.name} is out of there before anyone can blink, and in the back lane.")


def _vitality(scene: Scene, hero: Combatant, character: Character, _target, total: int) -> None:
    count = vitality_dice(character, hero)
    sheet = sheet_of(hero)
    spend(sheet, character, "vitality", count)
    write(hero, sheet)
    healed = min(hero.max_hp - hero.current_hp, max(1, total))
    hero.current_hp += healed
    healed += fortified(hero, character)
    scene.tell(f"{hero.name} finds new strength: {healed} HP ({count}d10, Recover Vitality).")


def _merge(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    add_state(hero, "invisible")
    scene.tell(f"{hero.name} steps into the shadows and is one of them (Merge with Shadows).")


FEAT_ACTS: dict[str, Any] = {
    "battle_medic": _medic, "ill_luck": _ill_luck, "telekinetic_shove": _shove,
    "blink_steps": _blink, "escape_artist": _escape, "recover_vitality": _vitality,
    "merge_with_shadows": _merge,
}  # fmt: skip

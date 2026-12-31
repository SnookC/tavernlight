"""The moves a path adds to the fight panel: when they're offered, what they roll, what they do.

The table of moves is in path_moves.py. Everything a path does by itself is in path_fights.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.allies import call_fey, is_creature
from dndllm26.game.caster_acts import CASTER_ACTS, caster_dice
from dndllm26.game.caster_paths import STARS
from dndllm26.game.class_acts import CLASS_ACTS, bends_free, class_dice, class_offers
from dndllm26.game.borrowed import SHAPE_ACTS, shape_dice, shape_offers
from dndllm26.game.feat_acts import FEAT_ACTS, feat_dice, feat_offers, in_need
from dndllm26.game.feats import feats_of
from dndllm26.game.folk import folk_of
from dndllm26.game.folk_fights import FOLK_ACTS, OF_GIANTS, folk_dice
from dndllm26.game.folk_fights import offers as folk_offers
from dndllm26.game.casting import spell_numbers
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of, roll_swing, swing_edges
from dndllm26.game.path_choices import picks
from dndllm26.game.path_fights import (
    ELEMENTS,
    SNEAKY,
    Scene,
    _wise_die,
    best_element,
    foe_saves,
    has_superiority,
    knock_down,
    marked,
    note_turn,
    on_rage,
    path_dc,
    pay_any,
    spend_superiority,
    superiority_die,
    too_big,
    up,
)
from dndllm26.game.path_moves import MOVES, STRIKES, moves_of
from dndllm26.game.path_pools import can_pay, left, spend
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import (
    add_state,
    away,
    defense,
    drop_state,
    hold,
    holds,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.subclasses import subclass_of
from dndllm26.game.weapons import martial_arts_die

MENDS = ("blinded", "deafened", "paralyzed", "poisoned", "stunned")
# A state that says the move is already at work.
WORKING = {
    "sacred_weapon": "sacred", "holy_nimbus": "nimbus", "avenging_angel": "avenger",
    "elder_champion": "elder", "living_legend": "legend", "elemental_attunement": "attuned",
    "shadow_arts": "shadowed", "cloak_of_shadows": "unseen", "psychic_veil": "invisible",
    "bulwark_of_force": "bulwark", "zealous_presence": "zealous", "rage_wolf": "raging",
    "evasive_footwork": "footwork", "mantle_of_majesty": "majestic",
    "unbreakable_majesty": "unbreakable", "corona_of_light": "corona",
    "invoke_duplicity": "duplicity", "natures_sanctuary": "bulwark",
    "wrath_of_the_sea": "seastorm", "turn_archer": "archer", "turn_chalice": "chalice",
    "turn_dragon": "dragonstar", "dragon_wings": "flying", "revelation": "flying",
    "tides_of_chaos": "poised", "trance_of_order": "trance", "hurl_through_hell": "hellbound",
    "overchannel": "overchannel", "divine_intervention": "intervening",
    "superior_defense": "proof", "natures_veil": "natures_veil", "quickened_spell": "quickened",
    "heightened_spell": "heightened", "twinned_spell": "twinned", "empowered_spell": "empowered",
    "sorcery_incarnate": "innate_sorcery", "one_with_shadows": "invisible",
    "large_form": "large_form", "draconic_flight": "flying", "heavenly_wings": "revealed",
    "inner_radiance": "revealed", "necrotic_shroud": "revealed",
    "blink_steps": "blink_ready", "ill_luck": "ill_luck", "merge_with_shadows": "invisible",
}  # fmt: skip
# Moves that go with a state: they need it to be there.
ONLY_WITH = {
    "majestic_command": {"majestic"}, "transposition": {"duplicity"}, "leave_shape": {"wild_shape"},
    "sea_wave": {"seastorm"}, "starry_arrow": {"archer"}, "take_wing": {"flying"},
    "turn_archer": set(STARS), "turn_chalice": set(STARS), "turn_dragon": set(STARS),
}  # fmt: skip
STARRY = frozenset({"starry_archer", "starry_chalice", "starry_dragon"})
TURNING = frozenset({"turn_archer", "turn_chalice", "turn_dragon"})


def known_moves(character: Character) -> list[str]:
    """The moves this hero's path has taught them, a Battle Master's as they chose them."""
    path = subclass_of(character.resources_json)
    found = moves_of(path, character.level, character.character_class, folk_of(character),
                     feats_of(character.resources_json))  # fmt: skip
    if path == "battle_master":
        chosen = picks(character, "maneuvers")
        found = [
            key for key in found
            if MOVES[key].path != path or MOVES[key].level > 3 or key in chosen
        ]  # fmt: skip
    return found


def _standing(everyone: Sequence[Combatant], side: str) -> list[Combatant]:
    return [
        item for item in everyone
        if item.side == side and not item.defeated and not away(item)
        and (side == "enemy" or item.current_hp > 0)
    ]  # fmt: skip


def _standing_or_down(everyone: Sequence[Combatant]) -> list[Combatant]:
    return [item for item in everyone if item.side == "party" and not item.defeated]


def fitting(key: str, hero: Combatant, everyone: Sequence[Combatant]) -> list[int] | None:
    """Who the move can be aimed at: ids, [] for nobody, None when it takes no picking."""
    move = MOVES[key]
    foes = _standing(everyone, "enemy")
    if move.target in {"enemy", "enemies"} and not foes:
        return []
    if key == "quivering_palm":
        return [foe.id or 0 for foe in foes if "quivering" in conditions_of(foe)]
    if key == "vow_of_enmity":
        return [] if any(
            (holds(foe).get("vowed") or {}).get("by") == hero.id for foe in foes
        ) else None  # fmt: skip
    if key == "know_your_enemy":
        return [foe.id or 0 for foe in foes if not sheet_of(foe).get("studied")]
    if key == "telekinetic_hold":
        return [
            foe.id or 0 for foe in foes
            if "restrained" not in conditions_of(foe) and not too_big(foe)
        ]  # fmt: skip
    if key == "natures_wrath":
        held = [foe for foe in foes
                if foe.lane == "front" and "restrained" not in conditions_of(foe)]  # fmt: skip
        return None if held else []
    if key == "sweeping_attack":
        return [
            foe.id or 0 for foe in foes
            if any(other is not foe and other.lane == foe.lane for other in foes)
        ]  # fmt: skip
    if key in {"hand_of_healing", "rally"}:
        party = _standing(everyone, "party")
        fit = [
            item.id or 0 for item in party
            if key == "rally" or item.current_hp < item.max_hp
            or set(MENDS) & conditions_of(item)
        ]  # fmt: skip
        return fit
    if key == "ultimate_mercy":
        return [
            item.id or 0 for item in everyone
            if item.side == "party" and item.current_hp <= 0 and not item.defeated
            and item.character_id
        ]  # fmt: skip
    if key in {"wrath_of_the_sea", "sea_wave"}:
        reach = foes if (sheet_of(hero).get("hero_level", 1)) >= 6 else in_reach(foes)
        return [foe.id or 0 for foe in reach]
    if key == "clairvoyant_combatant":
        return [] if any("read" in conditions_of(foe) for foe in foes) else None
    if key == "portent":
        return [foe.id or 0 for foe in foes if "foretold" not in conditions_of(foe)]
    if key == "implosion":
        return None if any(foe.lane == "front" for foe in foes) else []
    if key == "battle_medic":
        return [item.id or 0 for item in in_need(everyone)]
    if key == "telekinetic_shove":
        return [foe.id or 0 for foe in foes if not too_big(foe)]
    if key == "healing_light":
        return [
            item.id or 0 for item in everyone
            if item.side == "party" and not item.defeated and item.current_hp < item.max_hp
        ]  # fmt: skip
    if key == "blessing_of_the_shield":
        party = _standing(everyone, "party")
        return [item.id or 0 for item in party if "aegis" not in conditions_of(item)]
    if key == "command_beast":
        beast = beast_of(hero, everyone)
        if beast is None:
            return []
        reach = foes if sheet_of(beast).get("creature") == "hawk" else in_reach(foes)
        return [foe.id or 0 for foe in reach]
    return None


def in_reach(foes: Sequence[Combatant]) -> list[Combatant]:
    """Whoever a fighter in the front line can get at: the front line, or all once it's gone."""
    return [foe for foe in foes if foe.lane == "front"] or list(foes)


def beast_of(hero: Combatant, everyone: Sequence[Combatant]) -> Combatant | None:
    return next(
        (item for item in everyone
         if is_creature(item) and sheet_of(item).get("of") == hero.id
         and sheet_of(item).get("beast") and up(item)),
        None,
    )  # fmt: skip


def offered(
    key: str, character: Character, hero: Combatant, everyone: Sequence[Combatant]
) -> bool:  # fmt: skip
    """Whether the move makes sense right now, and can be paid for."""
    move, sheet, states = MOVES[key], sheet_of(hero), conditions_of(hero)
    if key in SHAPE_ACTS:
        return shape_offers(key, hero) and fitting(key, hero, everyone) != []
    if WORKING.get(key) in states or fitting(key, hero, everyone) == []:
        return False
    if (key in STRIKES or key == "war_priest") and "wild_shape" in states:
        return False
    if key in ONLY_WITH and not ONLY_WITH[key] & states:
        return False
    if move.path == "battle_master" and move.level == 3:
        if not has_superiority(hero, character):
            return False
    elif bends_free(key, hero):
        pass
    elif move.cost and not (
        can_pay(sheet, character, move.cost)
        or (move.or_else and can_pay(sheet, character, move.or_else))
    ):
        return False
    if (fits := class_offers(key, character, hero, everyone)) is not None:
        return fits
    if key in FEAT_ACTS:
        return feat_offers(key, character, hero, everyone)
    if key in OF_GIANTS:
        return bool(folk_offers(key, character)) and left(sheet, character, "giant") > 0
    if key == "orcish_charge":
        return bool(marked(hero, "rushed")) and "restrained" not in states
    if key == "healing_hands":
        return any(one.current_hp < one.max_hp for one in _standing_or_down(everyone))
    if key == "tree_step":
        return "raging" in states and "restrained" not in states
    if key in {"warrior_of_the_gods", "wholeness_of_body"}:
        return hero.current_hp < hero.max_hp
    if key == "commanders_strike":
        return _friend(hero, everyone) is not None
    if key == "feinting_attack":
        return not marked(hero, "feint")
    if key == "arcane_charge":
        return bool(marked(hero, "surged"))
    if key == "shadow_step":
        dark = bool(sheet.get("dark")) or bool({"shadowed", "unseen"} & states)
        return dark or (character.level >= 11 and left(sheet, character, "focus") >= 1)
    if key == "cunning_stealth":
        return bool({"hidden", "invisible"} & states)
    if key in STARRY:
        return not set(STARS) & states
    if key in TURNING:
        return not marked(hero, "turned")
    if key == "take_wing":
        return not marked(hero, "soared") and "restrained" not in states
    if key == "preserve_life":
        return any(
            item.side == "party" and not item.defeated and item.current_hp * 2 < item.max_hp
            for item in everyone
        )
    if key == "cavalcade":
        return any(
            item.side == "party" and not item.defeated and item.current_hp * 2 < item.max_hp
            for item in everyone
        )
    if key == "blessing_of_the_blade":
        return "spiritual_weapon" not in sheet.get("standing", {})
    if key == "portent":
        return bool(sheet.get("portents")) and not marked(hero, "portent")
    if key == "shadow_arts":
        return "unseen" not in states
    return True


def _friend(hero: Combatant, everyone: Sequence[Combatant]) -> Combatant | None:
    return next(
        (item for item in _standing(everyone, "party")
         if item is not hero and item.id != hero.id and item.character_id),
        None,
    )  # fmt: skip


def resource_line(key: str, character: Character, hero: Combatant) -> str | None:
    """'3 of 5 superiority dice left', under the button."""
    from dndllm26.game.path_pools import OWN_NAMES, POOLS, most

    move, sheet = MOVES[key], sheet_of(hero)
    if bends_free(key, hero):
        return "Free this turn (Arcane Apotheosis)"
    for cost in (move.cost, move.or_else):
        if not cost or not can_pay(sheet, character, cost):
            continue
        pool, count = cost[0]
        have = left(sheet, character, pool)
        name = OWN_NAMES.get(pool) or POOLS[pool].name
        if most(character, pool) == 1 and count == 1:
            quick = pool in POOLS and POOLS[pool].short
            return "Once, until a short rest" if quick else "Once a day"
        if pool == "sorcery":
            price = f"{count} sorcery point{'s' if count > 1 else ''}"
        else:
            price = f"{count} {name}" if pool in {"rage", "focus"} else name
        return f"{price} · {have} left"
    if key == "portent":
        return f"You foresaw {' and '.join(map(str, sheet.get('portents', [])))}"
    if key == "overchannel":
        burn = int(sheet.get("overchanneled", 0)) + 1
        return "Free the first time each day" if burn == 1 else f"{burn}d12 a slot level to you"
    if move.path == "battle_master" and move.level == 3:
        return "Relentless: a free d8 this turn"
    return None


def move_dice(
    key: str, character: Character, hero: Combatant, everyone: Sequence[Combatant] = ()
) -> str:  # fmt: skip
    """What the player rolls for the move, or '' when there's nothing to roll."""
    level = character.level
    if key in CASTER_ACTS:
        return caster_dice(key, character, hero, everyone)
    if key in CLASS_ACTS:
        return class_dice(key, character)
    if key in FOLK_ACTS:
        return folk_dice(key, character)
    if key in FEAT_ACTS:
        return feat_dice(key, character, hero)
    if key in SHAPE_ACTS:
        return shape_dice(key, hero)
    if key == "warrior_of_the_gods":
        lost = hero.max_hp - hero.current_hp
        count = min(left(sheet_of(hero), character, "gods_dice"), max(1, -(-lost * 2 // 13)))
        return f"{count}d12"
    if key in {"wholeness_of_body", "hand_of_healing"}:
        return _wise_die(character)
    if key == "ultimate_mercy":
        return f"4d10{modifier(character, 'wisdom'):+d}"
    if key == "elemental_burst":
        return f"3{martial_arts_die(level)[1:]}"
    if key == "quivering_palm":
        return "10d12"
    if key == "rally":
        half = level // 2
        die = (
            superiority_die(character) if left(sheet_of(hero), character, "superiority") else "1d8"
        )
        return f"{die}+{half}"
    return ""


# --- What they do -----------------------------------------------------------------------------


def act(
    scene: Scene,
    hero: Combatant,
    character: Character,
    key: str,
    target: Combatant | None,
    total: int,
) -> None:
    """Carry out the move. `total` is what the player rolled, where there was anything to roll."""
    if key == "warrior_of_the_gods":
        sheet = sheet_of(hero)
        spend(sheet, character, "gods_dice", int(move_dice(key, character, hero).split("d")[0]))
        write(hero, sheet)
    elif bends_free(key, hero):
        note_turn(hero, "bent_free")
    elif key not in {"bastion_of_law", "healing_light", "recover_vitality"} and not pay_any(
        hero, character, key
    ):
        scene.tell(f"{hero.name} has nothing left to spend on that.")
        return
    if key in TURNING:
        note_turn(hero, "turned")
    ACTS[key](scene, hero, character, target, total)
    for item in scene.everyone:
        scene.session.add(item)


def _heal(scene: Scene, hero: Combatant, patient: Combatant, amount: int, label: str) -> None:
    healed = min(patient.max_hp - patient.current_hp, max(1, amount))
    patient.current_hp += healed
    patient.death_successes = patient.death_failures = 0
    who = "" if patient is hero else f" to {patient.name}"
    scene.tell(f"{hero.name} restores {healed} HP{who} ({label}).")


def _self_heal(scene, hero, character, target, total) -> None:
    label = "Warrior of the Gods" if subclass_of(hero.resources_json) == "zealot" else (
        "Wholeness of Body"
    )  # fmt: skip
    _heal(scene, hero, hero, total, label)


def _state(state: str, line: str):
    """A move that only lays a state on the hero."""

    def lay(scene: Scene, hero: Combatant, character: Character, _target, _total) -> None:
        add_state(hero, state)
        scene.tell(line.format(hero=hero.name))

    return lay


def _rage_wolf(scene, hero, character, _target, _total) -> None:
    add_state(hero, "raging")
    on_rage(scene, hero, character, wolf=True)


def _presence(scene, hero, character, _target, _total) -> None:
    dc = path_dc(character, "strength")
    shaken = []
    for foe in scene.foes():
        if not foe_saves(scene, foe, "wisdom", dc):
            hold(foe, "frightened", lasts="save", dc=dc, ability="wisdom",
                 label="Intimidating Presence")  # fmt: skip
            shaken.append(foe.name)
    scene.tell(
        f"{hero.name} roars (Wisdom save, DC {dc}): "
        + (f"{_listed(shaken)} frightened." if shaken else "nobody flinches.")
    )


def _listed(names: Sequence[str]) -> str:
    if len(names) == 1:
        return f"{names[0]} is"
    return f"{', '.join(names[:-1])} and {names[-1]} are"


def _change_lane(scene: Scene, hero: Combatant, how: str) -> None:
    hero.lane = "back" if hero.lane == "front" else "front"
    drop_state(hero, "restrained")
    scene.tell(f"{hero.name} {how} the {hero.lane} lane.")


def _step(how: str):
    def move(scene, hero, _character, _target, _total) -> None:
        _change_lane(scene, hero, how)

    return move


def _zeal(scene, hero, _character, _target, _total) -> None:
    for item in scene.party():
        add_state(item, "zealous")
    scene.tell(f"{hero.name}'s battle cry fills the party with zeal: advantage on attacks and "
               "saves until your next turn.")  # fmt: skip


def _commander(scene, hero, character, target, _total) -> None:
    friend = _friend(hero, scene.everyone)
    die = spend_superiority(hero, character)
    if friend is not None and target is not None and die:
        scene.swing(friend, target, f"strikes at {hero.name}'s word (Commander's Strike)", more=die)
    from dndllm26.game.combat import extra_swings

    for _swing in range(extra_swings(character.character_class, character.level)):
        if not scene.foes():
            break
        scene.swing(hero, target or scene.foes()[0], "swings again (Extra Attack)")


def _feint(scene, hero, character, target, _total) -> None:
    note_turn(hero, "feint", [target.id, spend_superiority(hero, character)])
    scene.tell(f"{hero.name} feints at {target.name}: the next blow comes from nowhere.")


def _footwork(scene, hero, character, _target, _total) -> None:
    lift = scene.d(spend_superiority(hero, character))
    hold(hero, "footwork", amount=lift, label="Evasive Footwork")
    scene.tell(f"{hero.name} dances on: +{lift} AC until the next turn.")


def _rally(scene, hero, character, target, total) -> None:
    spend_superiority(hero, character)
    friend = target or hero
    pool = give_vigor(friend, total)
    scene.tell(f"{hero.name} rallies {friend.name}: {pool} temporary HP."
               if friend is not hero else f"{hero.name} takes heart: {pool} temporary HP.")  # fmt: skip


def _know(scene, hero, _character, target, _total) -> None:
    from dndllm26.game.combat import enemy_key, foe_notes

    for kin in scene.everyone:
        if kin.side == "enemy" and enemy_key(kin) == enemy_key(target):
            sheet = sheet_of(kin)
            sheet["studied"] = True
            write(kin, sheet)
    scene.tell(f"{hero.name} sizes {target.name} up: {foe_notes(target)}")


def _bulwark(scene, hero, _character, _target, _total) -> None:
    for item in scene.party():
        add_state(item, "bulwark")
    scene.tell(f"{hero.name} raises a wall of force around the party: +2 AC.")


def _telekinetic(scene, hero, character, target, _total) -> None:
    dc = path_dc(character, "intelligence")
    if foe_saves(scene, target, "strength", dc):
        scene.tell(f"{target.name} wrenches itself out of {hero.name}'s grip.")
        return
    hold(target, "restrained", lasts="save", dc=dc, ability="strength", label="Telekinetic Hold")
    scene.tell(f"{target.name} hangs in the air, held fast by {hero.name}'s mind.")


def _palm(scene, hero, character, target, total) -> None:
    drop_state(target, "quivering")
    made = foe_saves(scene, target, "constitution", path_dc(character, "wisdom"))
    hurt, _verdict = temper(key_of(target), total // 2 if made else total, ("force",))
    strike(target, hurt)
    scene.tell(
        f"{hero.name} closes a fist, and the vibrations in {target.name} break loose for {hurt}"
        + (" (half)" if made else "")
        + (". It drops where it stands." if target.defeated else ".")
    )


def _shadows(scene, hero, _character, _target, _total) -> None:
    from dndllm26.game.combat import _end_concentration, begin_concentration

    _end_concentration(
        hero, scene.everyone, scene.events, "{spell} ends as {name} turns to a new spell."
    )
    add_state(hero, "shadowed")
    begin_concentration(hero, "Darkness", "shadowed", [hero], scene.everyone, scene.events)
    scene.tell(f"Darkness pours out around {hero.name}, and only they can see through it.")


def _shadow_step(scene, hero, character, _target, _total) -> None:
    dark = bool(sheet_of(hero).get("dark")) or bool({"shadowed", "unseen"} & conditions_of(hero))
    paid = False
    if character.level >= 11 and left(sheet_of(hero), character, "focus") >= 1:
        sheet = sheet_of(hero)
        spend(sheet, character, "focus")
        write(hero, sheet)
        paid = True
    if not dark and not paid:
        return
    _change_lane(scene, hero, "steps out of a shadow in")
    add_state(hero, "steady")  # advantage on the next attack
    if paid and scene.foes():
        reach = in_reach(scene.foes())
        scene.swing(hero, min(reach, key=lambda foe: foe.current_hp),
                    "strikes out of the dark (Shadow Step)")  # fmt: skip


def _healing_hand(scene, hero, character, target, total) -> None:
    patient = target or hero
    _heal(scene, hero, patient, total, "Hand of Healing")
    if character.level >= 6:
        for state in MENDS:
            if state in conditions_of(patient):
                drop_state(patient, state)
                scene.tell(f"{patient.name} is no longer {state}.")
                break


def _mercy(scene, hero, _character, target, total) -> None:
    patient = target or hero
    patient.current_hp = min(patient.max_hp, max(1, total))
    patient.death_successes = patient.death_failures = 0
    for state in MENDS:
        drop_state(patient, state)
    scene.tell(f"{hero.name} calls {patient.name} back: {patient.current_hp} HP.")


def _burst(scene, hero, character, target, total) -> None:
    dc = path_dc(character, "wisdom")
    foes = [target, *(foe for foe in scene.foes() if foe is not target)][:4]
    foes = sorted(foes, key=lambda foe: (foe is not target, foe.lane != target.lane))
    parts = []
    kind = best_element(target, ELEMENTS)
    for foe in foes:
        made = foe_saves(scene, foe, "dexterity", dc)
        hurt, _verdict = temper(key_of(foe), total // 2 if made else total, kind)
        strike(foe, hurt)
        parts.append(f"{foe.name} for {hurt}{' (half)' if made else ''}"
                     + (" and drops it" if foe.defeated else ""))  # fmt: skip
    scene.tell(f"{hero.name}'s Elemental Burst hits {', '.join(parts)} ({kind[0]} damage).")


def _sacred(scene, hero, character, _target, _total) -> None:
    lift = max(1, modifier(character, "charisma"))
    hold(hero, "sacred", amount=lift, label="Sacred Weapon")
    scene.tell(f"{hero.name}'s weapon blazes with light: +{lift} to hit.")


def _vow(scene, hero, _character, target, _total) -> None:
    hold(target, "vowed", by=hero.id, label="Vow of Enmity")
    scene.tell(f"{hero.name} swears a vow against {target.name}: advantage on every attack.")


def _vines(scene, hero, character, _target, _total) -> None:
    dc = path_dc(character, "charisma")
    held = []
    for foe in scene.foes("front"):
        if "restrained" in conditions_of(foe) or foe_saves(scene, foe, "strength", dc):
            continue
        hold(foe, "restrained", lasts="save", dc=dc, ability="strength", label="Nature's Wrath")
        held.append(foe.name)
    scene.tell(
        f"Spectral vines burst from the ground (Strength save, DC {dc}): "
        + (f"{_listed(held)} held fast." if held else "nobody is caught.")
    )


def beast_strikes(
    scene: Scene, hero: Combatant, character: Character, target: Combatant
) -> None:  # fmt: skip
    """The beast at its master's command: one strike, two from level 11."""
    beast = beast_of(hero, scene.everyone)
    if beast is None:
        return
    drop_state(beast, "dodging")
    for _swing in range(2 if character.level >= 11 else 1):
        if target.defeated:
            rest = in_reach(scene.foes())
            if not rest:
                break
            target = rest[0]
        good, bad = swing_edges(beast, target, scene.everyone, melee=True)
        shot = roll_swing(beast.attack_bonus, good, bad, roll=scene.roll)
        natural = shot.rolls[0]
        if natural == 1 or (natural != 20 and shot.total < defense(target, target.armor_class)):
            scene.tell(f"{beast.name} misses {target.name}.")
            continue
        damage = scene.d(beast.damage_formula)
        if natural == 20:
            damage += scene.d(beast.damage_formula.partition("+")[0])
        kinds = ("force",) if character.level >= 7 else ("piercing",)
        sheet = sheet_of(beast)
        charge = not sheet.get("charged") and sheet.get("creature") == "wolf"
        if charge:
            damage += scene.d("1d6")
        sheet["charged"] = True
        write(beast, sheet)
        mark = (holds(target).get("marked") or {}).get("by") == hero.id
        if character.level >= 11 and "marked" in conditions_of(target) and mark:
            damage += scene.d("1d6")
        hurt, _verdict = temper(key_of(target), damage, kinds)
        strike(target, hurt)
        scene.tell(
            f"{beast.name} hits {target.name} for {hurt} damage"
            + (", and drops it." if target.defeated else ".")
        )
        if charge and not target.defeated and not too_big(target):
            if not foe_saves(scene, target, "strength", spell_numbers(character)[1]):
                knock_down(scene, target, f"The rush knocks {target.name} down.")


def _command(scene, hero, character, target, _total) -> None:
    beast_strikes(scene, hero, character, target)


def _fey(scene, hero, character, _target, _total) -> None:
    spirit = call_fey(scene.session, scene.encounter, character, hero)
    scene.everyone.append(spirit)
    scene.tell(f"{hero.name} calls, and a fey spirit steps out of the air to fight.")


def _veil(scene, hero, _character, _target, _total) -> None:
    add_state(hero, "invisible")
    scene.tell(f"{hero.name} fades from sight.")


ACTS: dict[str, Any] = {
    "rage_wolf": _rage_wolf,
    "intimidating_presence": _presence,
    "tree_step": _step("walks a branch to"),
    "warrior_of_the_gods": _self_heal,
    "zealous_presence": _zeal,
    "commanders_strike": _commander,
    "feinting_attack": _feint,
    "evasive_footwork": _footwork,
    "rally": _rally,
    "know_your_enemy": _know,
    "arcane_charge": _step("vanishes in a flash and stands in"),
    "bulwark_of_force": _bulwark,
    "telekinetic_hold": _telekinetic,
    "wholeness_of_body": _self_heal,
    "quivering_palm": _palm,
    "shadow_arts": _shadows,
    "shadow_step": _shadow_step,
    "cloak_of_shadows": _state("unseen", "{hero} wraps the shadows close and is gone."),
    "hand_of_healing": _healing_hand,
    "ultimate_mercy": _mercy,
    "elemental_attunement": _state(
        "attuned", "The elements answer {hero}: fists of fire, frost and stone."
    ),
    "elemental_burst": _burst,
    "sacred_weapon": _sacred,
    "holy_nimbus": _state("nimbus", "{hero} shines like the sun."),
    "vow_of_enmity": _vow,
    "avenging_angel": _state("avenger", "Spectral wings unfold from {hero}'s shoulders."),
    "natures_wrath": _vines,
    "elder_champion": _state("elder", "{hero} becomes something ancient and green."),
    "living_legend": _state("legend", "{hero} looks, for a moment, like the songs say."),
    "command_beast": _command,
    "fey_reinforcements": _fey,
    "misty_wanderer": _step("vanishes in silver mist and steps out in"),
    "mind_step": _step("throws a blade of thought and is suddenly in"),
    "psychic_veil": _veil,
    **CASTER_ACTS,
    **CLASS_ACTS,
    **FOLK_ACTS,
    **FEAT_ACTS,
    **SHAPE_ACTS,
}


def sneaks(action_id: str) -> bool:
    return action_id in SNEAKY

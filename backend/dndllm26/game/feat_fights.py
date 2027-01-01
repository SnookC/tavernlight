"""What feats do in a fight, apart from the damage dice themselves (weapon_damage.py).

Everything here works for the hero and for companions alike. Things that happen "once a turn" are
marked on the fighter and wiped when their next turn begins (TURN_FLAGS); things that happen "once
a day" are marked on the character sheet and come back with a long rest.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence

from dndllm26.db.models import Character, Combatant
from dndllm26.game.bosses import foe_save_bonus
from dndllm26.game.catalog import proficiency_bonus
from dndllm26.game.damage_types import temper, weapon_type
from dndllm26.game.dice import RandomSource, RollResult, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.feats import feats_of
from dndllm26.game.fighting_styles import knows_style
from dndllm26.game.scores import modifier, score
from dndllm26.game.weapon_damage import Grip
from dndllm26.game.weapons import FINESSE, RANGED, TWO_HANDED_NAMES, VERSATILE, main_weapon

HEAVY = frozenset({"greataxe", "greatsword", "maul", "glaive", "halberd", "pike", "lance",
                   "heavy crossbow", "longbow"})  # fmt: skip
POLES = frozenset({"quarterstaff", "spear", "glaive", "halberd", "pike", "lance"})
CROSSBOWS = frozenset({"hand crossbow", "light crossbow", "heavy crossbow"})
TURN_FLAGS = ("slammed", "sworn_hit", "cleave_ready", "struck")
CHARGING = "charging"
POISON_USES = "poison_used"
RECOVERY = "recovery_used"


def held_by(item: Combatant) -> dict:
    try:
        return dict(json.loads(item.resources_json or "{}"))
    except (TypeError, ValueError):
        return {}


def note(item: Combatant, **values: object) -> None:
    held = held_by(item)
    for key, value in values.items():
        if value is None:
            held.pop(key, None)
        else:
            held[key] = value
    item.resources_json = json.dumps(held)


def _add(item: Combatant, condition: str) -> None:
    states = json.loads(item.conditions_json or "[]")
    if condition not in states:
        item.conditions_json = json.dumps([*states, condition])


def grip_of(character: Character, *, beast: bool = False) -> Grip:
    """How the hero holds the weapon they fight with."""
    if beast:
        return Grip("piercing")
    name, dice = main_weapon(character)
    both = name in TWO_HANDED_NAMES or (name in VERSATILE and dice == VERSATILE[name])
    return Grip(weapon_type(name), two_handed=both, melee=name not in RANGED)


def aims_true(character: Character, *, spell: bool = False) -> bool:
    """A feat that keeps foes up close from spoiling this shot."""
    feats = feats_of(character.resources_json)
    if spell:
        return "spell_sniper" in feats
    return "sharpshooter" in feats or (
        "crossbow_expert" in feats and main_weapon(character)[0] in CROSSBOWS
    )


def fights_in_the_dark(character: Character) -> bool:
    """Skulkers, blind fighters and those with truesight don't need light to find a foe up close."""
    return bool(
        {"skulker", "boon_truesight"} & set(feats_of(character.resources_json))
    ) or knows_style(character.resources_json, "blind_fighting")


def extra_damage(
    actor: Combatant,
    character: Character,
    *,
    natural: int,
    weapon: bool = True,
    dice: RandomSource | None = None,
    roll: Callable[..., RollResult] = roll_formula,
) -> tuple[int, list[str]]:
    """Charger, Great Weapon Master and the Boon of Irresistible Offense: (damage, their names)."""
    feats = feats_of(actor.resources_json)
    total, names = 0, []
    if not weapon or "wild_shape" in conditions_of(actor):
        return 0, []
    if "charger" in feats and held_by(actor).get(CHARGING):
        total += roll("1d8", random_source=dice).total
        names.append("Charger")
        note(actor, **{CHARGING: None})
    if "great_weapon_master" in feats and main_weapon(character)[0] in HEAVY:
        total += proficiency_bonus(character.level)
        names.append("Great Weapon Master")
    if "boon_irresistible_offense" in feats and natural == 20:
        total += max(score(character, "strength"), score(character, "dexterity"))
        names.append("Irresistible Offense")
    return total, names


def after_hit(
    actor: Combatant,
    character: Character,
    target: Combatant,
    *,
    key: str,
    critical: bool,
    events: list[str],
    dice: RandomSource | None = None,
) -> int:
    """What a landed weapon blow sets off. Returns extra damage already past resistances."""
    feats = feats_of(actor.resources_json)
    if "wild_shape" in conditions_of(actor):
        return 0
    grip = grip_of(character)
    hurt = 0
    if "envenomed" in conditions_of(actor):
        actor.conditions_json = json.dumps(
            [state for state in json.loads(actor.conditions_json) if state != "envenomed"]
        )
        dc = 8 + proficiency_bonus(character.level) + modifier(character, "dexterity")
        save = roll_formula("1d20", random_source=dice).total + foe_save_bonus(
            target, "constitution"
        )
        through, verdict = temper(key, roll_formula("2d8", random_source=dice).total, ("poison",))
        if verdict == "immune":
            events.append(f"The poison does nothing to {target.name}.")
        elif save >= dc:
            events.append(f"{target.name} fights off the poison ({save} against DC {dc}).")
        else:
            hurt = through * 2 if verdict == "resists" else through
            _add(target, "poisoned")
            events.append(f"The poison burns {target.name} for {hurt} and leaves it poisoned.")
    if "coated" in conditions_of(actor) and grip.kind in {"piercing", "slashing"}:
        actor.conditions_json = json.dumps(
            [state for state in json.loads(actor.conditions_json) if state != "coated"]
        )
        from dndllm26.game.venoms import on_the_blade, takes_hold

        if venom := on_the_blade(actor):
            hurt += takes_hold(venom, target, events, dice)
        else:
            through, verdict = temper(
                key, roll_formula("1d4", random_source=dice).total, ("poison",)
            )
            hurt += through
            events.append(
                f"The poison does nothing to {target.name}." if verdict == "immune"
                else f"The poison on the blade does {through} more."
            )  # fmt: skip
    if target.current_hp - hurt <= 0:
        return hurt
    if "slasher" in feats and grip.kind == "slashing" or "sentinel" in feats:
        _add(target, "slowed")
    if critical and "slasher" in feats and grip.kind == "slashing":
        _add(target, "sapped")
        events.append(f"{target.name} is cut deep and can't aim its next blow (Slasher).")
    if critical and "crusher" in feats and grip.kind == "bludgeoning":
        _add(target, "opened")
        events.append(f"{target.name} is knocked open: attacks against it have advantage.")
    if (
        "shield_master" in feats
        and grip.melee
        and _has_shield(character)
        and not held_by(actor).get("slammed")
        and "prone" not in conditions_of(target)
    ):
        note(actor, slammed=True)
        dc = 8 + proficiency_bonus(character.level) + modifier(character, "strength")
        save = roll_formula("1d20", random_source=dice).total + foe_save_bonus(target, "strength")
        if save < dc:
            _add(target, "prone")
            events.append(f"{actor.name}'s shield slams {target.name} to the ground.")
    return hurt


def _has_shield(character: Character) -> bool:
    from dndllm26.game.armor import shield_in_use

    return bool(shield_in_use(character))


def turns_miss_to_hit(actor: Combatant) -> bool:
    """Boon of Combat Prowess: once a turn a miss lands after all."""
    if "boon_combat_prowess" not in feats_of(actor.resources_json) or held_by(actor).get(
        "sworn_hit"
    ):
        return False
    note(actor, sworn_hit=True)
    return True


def parries(
    character: Character,
    target: Combatant,
    *,
    attack_total: int,
    defense: int,
    natural: int,
    melee: bool,
    used: set[int],
) -> bool:
    """Defensive Duelist: a finesse weapon turns aside a melee hit that only just lands, and any
    other until the duelist's next turn."""
    key = target.id if target.id is not None else id(target)
    turn = held_by(target).get("path_turn", {})
    if (
        "defensive_duelist" not in feats_of(target.resources_json)
        or natural == 20
        or not melee
        or main_weapon(character)[0] not in FINESSE
        or attack_total >= defense + proficiency_bonus(character.level)
    ):
        return False
    if turn.get("dueling"):  # the guard is up until their next turn
        return True
    if key in used or turn.get("reacted"):
        return False
    used.add(key)
    note(target, path_turn={**turn, "dueling": True, "reacted": True})
    return True


def armor_soak(character: Character, damage: int) -> int:
    """Heavy Armor Master: what the plates take off a blow."""
    from dndllm26.game.armor import ARMOR, worn_armor

    if damage <= 0 or "heavy_armor_master" not in feats_of(character.resources_json):
        return 0
    worn = ARMOR.get(worn_armor(character))
    return min(damage, proficiency_bonus(character.level)) if worn and worn[0] == "heavy" else 0


def second_life(target: Combatant, character: Character, events: list[str]) -> None:
    """Boon of Recovery: once a day a felling blow leaves half your hit points."""
    if (
        target.current_hp > 0
        or target.defeated
        or "boon_recovery" not in feats_of(target.resources_json)
        or held_by(target).get(RECOVERY)
    ):
        return
    note(target, **{RECOVERY: True})
    sheet = json.loads(character.resources_json or "{}")
    sheet[RECOVERY] = True
    character.resources_json = json.dumps(sheet)
    target.current_hp = max(1, target.max_hp // 2)
    events.append(
        f"{target.name} will not fall: back up with {target.current_hp} HP (Boon of Recovery)."
    )


def guards_mind(item: Combatant) -> bool:
    """Mage Slayer: once between rests a failed save of the mind succeeds after all."""
    held = held_by(item)
    used = held.get("path_used", {})
    if "mage_slayer" not in held.get("feats", []) or used.get("guarded_mind"):
        return False
    note(item, path_used={**used, "guarded_mind": 1})
    return True


def protector(
    target: Combatant,
    everyone: Sequence[Combatant],
    character_of: Callable[[Combatant], Character | None],
    style: str,
    used: set[int],
) -> Combatant | None:
    """A friend beside the target with this fighting style and a reaction to spare."""
    for item in everyone:
        if (
            item is target
            or item.side != target.side
            or item.defeated
            or item.current_hp <= 0
            or item.lane != "front"
            or target.lane != "front"
            or (item.id or id(item)) in used
            or conditions_of(item) & {"paralyzed", "sleeping", "stunned", "entranced"}
            or not knows_style(item.resources_json, style)
        ):
            continue
        character = character_of(item)
        if character is None or (style == "protection" and not _has_shield(character)):
            continue
        used.add(item.id or id(item))
        return item
    return None


def new_turn(item: Combatant) -> None:
    """Once-a-turn things are ready again."""
    if any(flag in held_by(item) for flag in TURN_FLAGS):
        note(item, **dict.fromkeys(TURN_FLAGS))

"""Casting from the hero's side of the table: the numbers, the buttons, the slots, and how
companions choose what to cast. What a spell then does is in spell_effects.py."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.catalog import magic_of, normalise_resources, proficiency_bonus, slot_for
from dndllm26.game.dice import roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.feats import has_feat
from dndllm26.game.magic_items import mastery, spell_bonuses
from dndllm26.game.scores import modifier, score
from dndllm26.game.spell_effects import (
    Casting,
    Roller,
    again_target,
    cast,
    fits,
    spell_dice,
    spell_line,
    standing_foes,
    standing_spells,
)
from dndllm26.game.spell_lists import (
    ARCANUM_USED,
    arcana,
    arcana_left,
    magic_known,
    spells_of,
)
from dndllm26.game.spell_states import away, sheet_of, write
from dndllm26.game.spells import AGAIN_PREFIX, SPELLS, again_action, cantrip_steps, is_bonus

SPELL_ABILITY = {
    "Bard": "charisma", "Cleric": "wisdom", "Druid": "wisdom", "Paladin": "charisma",
    "Ranger": "wisdom", "Sorcerer": "charisma", "Warlock": "charisma", "Wizard": "intelligence",
    "Eldritch Knight": "intelligence", "Arcane Trickster": "intelligence",
}  # fmt: skip
SLOT_SPENT = "slot_spent"  # one spell slot a turn, by the 2024 rules
SELF_STATES = {"mage_armor", "blurry", "mirrored", "blinking", "fire_shield", "warded", "favored",
               "swift"}  # fmt: skip


def spell_ability(character: Character) -> str:
    own = SPELL_ABILITY.get(magic_of(character))
    # Folk who are born with a spell cast it with the best of these.
    return own or max(("intelligence", "wisdom", "charisma"), key=lambda one: score(character, one))


def spell_numbers(character: Character) -> tuple[int, int, int]:
    """(spell attack bonus, save DC, ability modifier)."""
    own = modifier(character, spell_ability(character))
    prowess = proficiency_bonus(character.level) + mastery(character) + own
    to_hit, dc = spell_bonuses(character)
    return prowess + to_hit, 8 + prowess + dc, own


def casting_by(
    session: Session,
    encounter: Encounter,
    caster: Combatant,
    character: Character | None,
    everyone: list[Combatant],
    key: str,
    events: list[str],
    *,
    extra: int = 0,
    dc: int | None = None,
    attack: int | None = None,
    roll: Roller = roll_formula,
    acted: set[int] | None = None,
) -> Casting:
    """A casting with the caster's own numbers, or a wand's when it has its own."""
    to_hit, own_dc, mod = spell_numbers(character) if character is not None else (5, 13, 3)
    if "innate_sorcery" in conditions_of(caster) and dc is None:
        own_dc += 1
    return Casting(
        session=session, encounter=encounter, caster=caster, character=character,
        everyone=everyone, key=key, events=events, extra=extra,
        dc=own_dc if dc is None else dc, attack=to_hit if attack is None else attack, mod=mod,
        level=character.level if character is not None else 5, roll=roll, acted=acted or set(),
        steady=character is not None and has_feat(character, "spell_sniper"),
    )  # fmt: skip


def standing_casting(
    session: Session,
    encounter: Encounter,
    caster: Combatant,
    key: str,
    everyone: list[Combatant],
    events: list[str],
    roll: Roller = roll_formula,
) -> Casting:
    """The casting that laid a standing spell, with the numbers it had then."""
    facts = standing_spells(caster).get(key, {})
    character = session.get(Character, caster.character_id) if caster.character_id else None
    c = casting_by(
        session, encounter, caster, character, everyone, key, events,
        extra=int(facts.get("extra", 0)), dc=facts.get("dc"), attack=facts.get("attack"),
        roll=roll,
    )  # fmt: skip
    c.mod = int(facts.get("mod", c.mod))
    c.own_dice = str(facts.get("dice") or "")
    return c


def answered_prayers(character: Character) -> list[str]:
    """What Divine Intervention can bring: any cleric spell of level 5 or lower that isn't a
    reaction, and at level 20 any at all."""
    from dndllm26.game.spell_lists import class_list

    most = 9 if character.level >= 20 else 5
    return [
        key for key in class_list("Cleric")
        if key in SPELLS and 0 < SPELLS[key].level <= most and not SPELLS[key].reaction
    ]  # fmt: skip


def free_casting(character: Character, hero: Combatant, key: str) -> tuple[str, int, str] | None:
    """How the hero can cast this without a slot just now: (pool, how much, what to call it)."""
    from dndllm26.game.borrowed import parent
    from dndllm26.game.path_magic import freely

    sheet, level, key = sheet_of(hero), SPELLS[key].level, parent(key)
    if "intervening" in conditions_of(hero) and key in answered_prayers(character):
        return "", 0, "Free (Divine Intervention)"
    slots = normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    has_slot = slot_for(slots, str(level)) is not None and not sheet.get(SLOT_SPENT)
    return freely(character, sheet, key, slot=has_slot)


# --- The hero's buttons -----------------------------------------------------------------------


def _slot_label(slot: str, slots: dict[str, int]) -> str:
    return f"Level {slot} slot · {slots.get(slot, 0)} remaining"


def _afflicted(party: Sequence[Combatant]) -> bool:
    return any(
        {"poisoned", "blinded", "paralyzed", "deafened"} & conditions_of(item) for item in party
    )


def _smite_ready(character: Character, key: str) -> bool:
    """Smites ride on a melee blow; a ranger's thorns and lightning on an arrow."""
    from dndllm26.game.weapons import is_ranged

    if key == "true_strike":  # with whatever is in hand, but not with bare fists
        from dndllm26.game.weapons import main_weapon

        return bool(main_weapon(character)[0])
    if key in {"hail_of_thorns", "lightning_arrow"}:
        return is_ranged(character)
    return key == "ensnaring_strike" or not is_ranged(character)


def _worth_offering(
    key: str, character: Character, hero: Combatant, combatants: Sequence[Combatant]
) -> bool:
    """Leaves out spells that would do nothing right now."""
    spell = SPELLS[key]
    party = [item for item in combatants if item.side == "party" and not item.defeated]
    if spell.reaction:
        return False
    from dndllm26.game.materials import affords

    if not affords([character], key):  # Stoneskin without diamond dust
        return False
    if spell.does == "smite":
        return _smite_ready(character, key)
    if key == "lesser_restoration":
        return _afflicted(party)
    if key == "dispel_magic":
        from dndllm26.game.spell_effects import FROM_A_SPELL

        return any(set(FROM_A_SPELL) & conditions_of(item) for item in party)
    if key == "spare_the_dying":
        return any(item.current_hp <= 0 and item.death_successes < 3 for item in party)
    if key == "shillelagh":
        from dndllm26.game.staff_magic import staff_ready

        return staff_ready(character) and "shillelagh" not in conditions_of(hero)
    if key == "darkness":  # without Devil's Sight nobody gains by it in a fight
        from dndllm26.game.path_choices import picked

        return picked(character, "devils_sight") and "unseen" not in conditions_of(hero)
    if key == "warding_bond":
        return any(item is not hero and "bonded" not in conditions_of(item) for item in party)
    if spell.does == "summon":
        from dndllm26.game.allies import sheet_of as facts_of

        return not any(facts_of(item).get("called_by") == key
                       or facts_of(item).get("servant") == key for item in party)  # fmt: skip
    if spell.does == "heal":
        patients = party if spell.who in {"ally", "party"} else [hero]
        return any(item.current_hp < item.max_hp for item in patients)
    if key == "mage_armor":
        from dndllm26.game.armor import worn_armor

        if worn_armor(character):
            return False
    if spell.does == "ward" and spell.who == "self":
        return spell.state not in conditions_of(hero)
    return True


def spell_options(
    character: Character,
    hero: Combatant,
    combatants: Sequence[Combatant],
    *,
    bonus_spent: bool,
) -> list[dict[str, Any]]:
    """The spells the hero can cast this turn, as buttons for the fight panel."""
    sheet = sheet_of(hero)
    resources = normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json or "{}")
    )
    slots = {key: int(left) for key, left in resources.get("spell_slots", {}).items()}
    _attack, _dc, mod = spell_numbers(character)
    high = arcana(character)
    ready = arcana_left(character) - set(sheet.get(ARCANUM_USED, []))
    options = []
    for key in standing_spells(hero):
        spell = SPELLS[key]
        action = f"{AGAIN_PREFIX}{key}"
        if not spell.again and key not in {"hex", "hunters_mark"}:
            continue
        bonus = is_bonus(action)
        only = again_target(hero, key, combatants)
        if (bonus and bonus_spent) or only == []:
            continue
        facts = standing_spells(hero)[key]
        options.append(
            _button(action, key, hero, combatants, only, spell_line(
                key, character.level, int(facts.get("extra", 0)), int(facts.get("mod", mod)),
                again=True) or spell.text, "No slot needed", bonus)
        )  # fmt: skip
    from dndllm26.game.borrowed import FROM_PARENT, TAUGHT_BY, keeps_magic, lent, parent
    from dndllm26.game.borrowed import buttons as shape_buttons
    from dndllm26.game.wild_shape import can_cast, shaped

    beast, states = shaped(hero), conditions_of(hero)
    if not keeps_magic(hero):  # a beast by somebody's Polymorph casts nothing
        return []
    ready_now = spells_of(character)
    if lent(hero) is None:
        known = magic_known(character)
        ready_now += [key for spell, key in FROM_PARENT.items() if spell in known]
    if "intervening" in states:
        ready_now = list(dict.fromkeys([*ready_now, *answered_prayers(character)]))
    for key in ready_now:
        spell = SPELLS[key]
        if not _worth_offering(key, character, hero, combatants):
            continue
        if beast and spell.does == "smite":
            continue
        if beast and lent(hero) is None and not can_cast(character, key):
            continue
        bonus = spell.bonus or (spell.does == "smite" and spell.level > 0) or "quickened" in states
        if bonus and bonus_spent:
            continue
        only = [foe.id or 0 for foe in standing_foes(combatants) if fits(key, foe)]
        if spell.does in {"save", "attack", "bolt", "smite"} or spell.who == "enemy":
            if not only:
                continue
        label, levels = "", []
        if parent(key) in high:
            if spell.level not in ready:
                continue
            label = "Mystic Arcanum · once a day"
        elif spell.level and (free := free_casting(character, hero, key)):
            label = free[2]
        elif spell.level:
            slot = slot_for(slots, str(spell.level))
            if slot is None or sheet.get(SLOT_SPENT):
                continue
            label = _slot_label(slot, slots)
            if spell.up or spell.more or key == "magic_weapon":
                levels = sorted(
                    int(one) for one, left in slots.items() if int(one) >= spell.level and left > 0
                )
                if int(slot) > spell.level:
                    label += f" · stronger at level {slot}"
        extra = max(0, (levels[0] if levels else spell.level) - spell.level)
        targeted = spell.does in {"save", "attack", "bolt", "smite"} or spell.who == "enemy"
        all_standing = len(only) == len(standing_foes(combatants))
        made = _button(key, key, hero, combatants, None if all_standing or not targeted else only,
                       spell_line(key, character.level, extra, mod), label or None, bonus, levels)  # fmt: skip
        if key in TAUGHT_BY:
            options.extend(shape_buttons(made, key, character, hero, combatants))
        else:
            options.append(made)
    return options


def _button(
    action: str,
    key: str,
    hero: Combatant,
    combatants: Sequence[Combatant],
    only: list[int] | None,
    text: str,
    resource: str | None,
    bonus: bool,
    levels: Sequence[int] = (),
) -> dict[str, Any]:
    from dndllm26.game.catalog import COMBAT_ACTIONS

    spell = SPELLS[key]
    entry = COMBAT_ACTIONS[action]
    target = str(entry["target"])
    if spell.does == "smite":
        if spell.level:
            text += " · with your weapon attack, and it takes your bonus action too"
    elif bonus:
        text += " · Bonus action: you still get your action"
    return {
        "id": action, "label": entry["label"], "target_type": target,
        "requires_target": target in {"enemy", "ally"}, "description": text,
        "resource": resource, "spell_level": spell.level, "group": "spells",
        **({"slot_levels": list(levels)} if len(levels) > 1 else {}),
        **({"bonus": True} if bonus and spell.does != "smite" else {}),
        **({"only_targets": only} if only else {}),
    }  # fmt: skip


# --- Paying for it ----------------------------------------------------------------------------


def pay(
    character: Character, resources: dict[str, Any], key: str, slot_level: int | None = None
) -> int:
    """Spend the slot (or the day's Mystic Arcanum). Returns the levels above the spell's own."""
    spell = SPELLS[key]
    if not spell.level:
        return 0
    from dndllm26.game.borrowed import parent

    if parent(key) in arcana(character):
        used = list(resources.get(ARCANUM_USED, []))
        if spell.level in used:
            raise ValidationError("That spell is spent until a long rest.")
        resources[ARCANUM_USED] = [*used, spell.level]
        return 0
    slots = resources.get("spell_slots", {})
    slot = slot_for(slots, str(spell.level))
    if slot_level:
        if slot_level < spell.level or int(slots.get(str(slot_level), 0)) <= 0:
            raise ValidationError("You have no free slot of that level for this spell.")
        slot = str(slot_level)
    if slot is None:
        raise ValidationError("No spell slot remains for that action.")
    slots[slot] = int(slots[slot]) - 1
    resources["spell_slots"] = slots
    return int(slot) - spell.level


def refund(sheet: dict[str, Any], key: str, extra: int) -> None:
    """A smite that never landed was never cast."""
    slot = str(SPELLS[key].level + extra)
    if slot in sheet.get("spell_slots", {}):
        sheet["spell_slots"][slot] = int(sheet["spell_slots"][slot]) + 1


def check_target(action_id: str, target: Combatant | None) -> None:
    key = again_action(action_id) or action_id
    if target is None:
        return
    if away(target):
        raise ValidationError(f"{target.name} isn't here to be hit.")
    if key in SPELLS and target.side == "enemy" and not fits(key, target):
        raise ValidationError(f"{SPELLS[key].name} doesn't work on {target.name}.")


def pending_formula(
    action_id: str,
    character: Character,
    hero: Combatant,
    *,
    extra: int = 0,
    attack: int | None = None,
) -> str:
    """What the player rolls: a d20 to hit, the spell's own dice, or a bare d20 when the foes'
    saves decide it all."""
    again = again_action(action_id)
    key = again or action_id
    spell = SPELLS[key]
    to_hit, _dc, mod = spell_numbers(character)
    if again:
        facts = standing_spells(hero).get(key, {})
        to_hit, mod = int(facts.get("attack", to_hit)), int(facts.get("mod", mod))
        extra = int(facts.get("extra", 0))
    if spell.does == "attack" and not (again and key == "witch_bolt"):
        return f"1d20{to_hit if attack is None else attack:+d}"
    if spell.does in {"save", "bolt", "heal"} or key in {"power_word_kill", "witch_bolt"}:
        return spell_dice(key, character.level, extra, mod, again=bool(again)) or "1d20"
    return "1d20"


# --- Companions -------------------------------------------------------------------------------

BIG_FOE_HP = 40
FRAIL_HP = 20  # a crowd this weak is better blown up than held
CONTROL = ("hypnotic_pattern", "slow", "web", "fear", "confusion", "entangle", "faerie_fire")
BLAST_USED, STRIKE_USED, CONTROL_USED = "area_spell_used", "strike_spell_used", "control_used"


def _average(dice: str) -> float:
    if dice.startswith("="):
        return float(dice[1:])
    total = 0.0
    for part in dice.replace("-", "+-").split("+"):
        if "d" in part:
            count, _d, sides = part.partition("d")
            total += int(count or 1) * (int(sides) + 1) / 2
        elif part:
            total += float(part)
    return total


def _worth(key: str, level: int, mod: int, foes: int) -> float:
    """Roughly how much damage a casting does: what companions choose by."""
    spell = SPELLS[key]
    if spell.does not in {"save", "attack", "bolt"} or not spell.dice:
        return 0.0
    rays = cantrip_steps(level) if key == "eldritch_blast" else spell.rays
    many = min(foes, spell.catches) if spell.does != "attack" else rays
    each = _average(spell_dice(key, level, 0, mod))
    odds = 0.8 if spell.does == "save" and spell.half else 1.0 if spell.does == "bolt" else 0.65
    twice = 1.5 if spell.field or spell.again else 1.0
    return each * many * odds * twice


def best_cantrip(character: Character) -> str | None:
    """The cantrip a companion reaches for when they aren't spending slots."""
    from dndllm26.game.spell_lists import cantrips

    _attack, _dc, mod = spell_numbers(character)
    known = [key for key in cantrips(character) if key in SPELLS and SPELLS[key].far]
    if not known:
        return None
    best = max(known, key=lambda key: _worth(key, character.level, mod, 1))
    return best if _worth(best, character.level, mod, 1) > 0 else None


def choose_spell(
    character: Character, actor: Combatant, everyone: Sequence[Combatant], round_number: int
) -> tuple[str, str] | None:
    """(spell, the flag that says it's been used) for a companion's turn, or None to fight on
    without a slot. One blast, one strike and one spell of control a fight."""
    sheet = sheet_of(actor)
    slots = normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    foes = standing_foes(everyone)
    party = [item for item in everyone if item.side == "party" and not item.defeated]
    if not foes:
        return None
    _attack, _dc, mod = spell_numbers(character)
    ready = [
        key for key in spells_of(character)
        if SPELLS[key].level and SPELLS[key].level <= 9 and not SPELLS[key].reaction
        and slot_for(slots, str(SPELLS[key].level)) and any(fits(key, foe) for foe in foes)
    ]  # fmt: skip
    holding = bool(sheet.get("concentrating"))
    if "bless" in ready and round_number <= 1 and len(party) >= 2 and not holding:
        return "bless", CONTROL_USED
    crowd = len(foes) >= 3
    frail = sum(foe.current_hp for foe in foes) / len(foes) <= FRAIL_HP
    if crowd and not frail and not holding and not sheet.get(CONTROL_USED):
        for key in CONTROL:
            if key in ready:
                return key, CONTROL_USED
    level = character.level
    harmful = [key for key in ready if not (SPELLS[key].focus and holding) and SPELLS[key].far]
    if crowd and not sheet.get(BLAST_USED):
        blasts = [key for key in harmful if SPELLS[key].catches > 1]
        if blasts:
            return max(blasts, key=lambda key: _worth(key, level, mod, len(foes))), BLAST_USED
    if any(foe.max_hp >= BIG_FOE_HP for foe in foes) and not sheet.get(STRIKE_USED):
        strikes = [key for key in harmful if _worth(key, level, mod, 1) > 0]
        if strikes:
            return max(strikes, key=lambda key: _worth(key, level, mod, 1)), STRIKE_USED
    return None


def copy_back(actor: Combatant, character: Character) -> None:
    """The sheet learns what the fighter spent, and keeps what only it knows (orders given in the
    middle of a fight)."""
    own = json.loads(character.resources_json or "{}")
    character.resources_json = json.dumps({**own, **sheet_of(actor)})


def companion_casts(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    character: Character,
    everyone: list[Combatant],
    events: list[str],
    *,
    roll: Roller = roll_formula,
    acted: set[int] | None = None,
) -> bool:
    """A companion spends a slot when the fight calls for it. True if that was their turn."""
    from dndllm26.game.companion_orders import holding_magic

    if holding_magic(character):
        return False
    chosen = choose_spell(character, actor, everyone, encounter.round_number)
    if chosen is None:
        return False
    key, flag = chosen
    sheet = sheet_of(actor)
    sheet["spell_slots"] = normalise_resources(character.character_class, character.level, sheet)[
        "spell_slots"
    ]
    extra = pay(character, sheet, key)
    sheet[flag] = True
    write(actor, sheet)
    foes = [foe for foe in standing_foes(everyone) if fits(key, foe)]
    big = max(foes, key=lambda foe: foe.current_hp, default=None)
    target = actor if SPELLS[key].does in {"ward", "heal"} else big
    c = casting_by(session, encounter, actor, character, everyone, key, events, extra=extra,
                   roll=roll, acted=acted)  # fmt: skip
    c.slot = 0 if key in arcana(character) else SPELLS[key].level + extra
    # A ward says so itself, and so does a save with nothing to roll: Hypnotic Pattern.
    if SPELLS[key].does != "ward" and (SPELLS[key].does != "save" or SPELLS[key].dice):
        events.append(f"{actor.name} casts {SPELLS[key].name}.")
    cast(c, target)
    copy_back(actor, character)
    session.add_all([actor, character])
    return True


def companion_cantrip(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    character: Character,
    everyone: list[Combatant],
    events: list[str],
    *,
    roll: Roller = roll_formula,
    acted: set[int] | None = None,
) -> bool:
    """A spellcasting companion's ordinary turn: their cantrip, at the foe nearest falling."""
    from dndllm26.game.spell_lists import CANTRIPS_KNOWN

    if character.character_class not in CANTRIPS_KNOWN:
        return False
    key = best_cantrip(character)
    foes = standing_foes(everyone)
    if key is None or not foes:
        return False
    c = casting_by(session, encounter, actor, character, everyone, key, events, roll=roll,
                   acted=acted)  # fmt: skip
    cast(c, min(foes, key=lambda foe: (conditions_of(foe) >= {"swayed"}, foe.current_hp)))
    return True

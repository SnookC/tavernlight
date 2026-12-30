"""Patching up between fights: potions, healing spells and Lay on Hands outside combat.

The same rules as in a fight: spells spend a slot, Lay on Hands spends its use, a potion is drunk.
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Campaign, Character, Turn, now_utc
from dndllm26.game.catalog import (
    CLASSES,
    COMBAT_ACTIONS,
    normalise_resources,
    proficiency_bonus,
    slot_for,
)
from dndllm26.game.combat import TOUCH_COST, active_encounter, potions_in_pack, touch_ends
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.elixirs import HEALING
from dndllm26.game.casting import spell_numbers
from dndllm26.game.feat_acts import steady_hands
from dndllm26.game.feats import has_feat
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import spell_dice
from dndllm26.game.spell_lists import spells_of
from dndllm26.game.spells import SPELLS
from dndllm26.game.treasury import carried
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.scrolls import can_read, scroll_action, scrolls_in_pack
from dndllm26.game.subclasses import heal_bonus, subclass_of

HEALING_SPELLS = ("cure_wounds", "healing_word", "heal", "regenerate")
SCROLL_METHODS = tuple(f"scroll_{spell}" for spell in ("cure_wounds", "healing_word"))
KIT = "healers_kit"
KIT_NAMES = frozenset({"healer's kit", "healers kit"})
METHODS = (
    "potion",
    "greater_potion",
    "superior_potion",
    "supreme_potion",
    *HEALING_SPELLS,
    "lay_on_hands",
    KIT,
    *SCROLL_METHODS,
)
POTIONS = {
    "potion": "healing potion",
    "greater_potion": "potion of greater healing",
    "superior_potion": "potion of superior healing",
    "supreme_potion": "potion of supreme healing",
}


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    )


def _resources(character: Character) -> dict:
    return normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json or "{}")
    )


def _own_ways(character: Character) -> list[str]:
    """Class features and spells this healer has."""
    return [
        *CLASSES.get(character.character_class, {}).get("actions", []), *spells_of(character)
    ]  # fmt: skip


def _can(character: Character, method: str) -> str | None:
    """What the method would cost this healer, or None if they can't use it now."""
    if character.current_hp <= 0:
        return None
    if method in POTIONS:
        count = potions_in_pack(character, kind=POTIONS[method])[1]
        return f"{count} in pack" if count else None
    if method == KIT:
        carries = any(name in KIT_NAMES for name, _count in carried(character))
        return "a healer's kit" if carries and has_feat(character, "healer") else None
    if spell := scroll_action(method):
        held = scrolls_in_pack(character).get(spell)
        return (
            f"{held[1]} scroll{'s' if held[1] != 1 else ''}"
            if held and can_read(character, spell)
            else None
        )
    if method not in _own_ways(character):
        return None
    definition = COMBAT_ACTIONS[method]
    if int(definition.get("min_level") or 1) > character.level:
        return None
    resources = _resources(character)
    if "spell_level" in definition:
        slot = slot_for(resources.get("spell_slots", {}), str(definition["spell_level"]))
        return f"level {slot} slot" if slot else None
    left = int(resources.get("class_uses", {}).get(method, 0))
    if method == "lay_on_hands":
        return f"{left} HP in the pool" if left > 0 else None
    return f"{left} use{'s' if left != 1 else ''} left" if left > 0 else None


def _touched_away(paladin: Character, patient: Character) -> list[str]:
    """What Lay on Hands would end for this patient."""
    held = json.loads(patient.conditions_json or "[]")
    return [ail for ail in touch_ends(paladin.level) if ail in held]


def heal_options(session: Session, campaign_id: int) -> list[dict]:
    """Every way the party can heal right now (nothing while a fight is on)."""
    if active_encounter(session, campaign_id):
        return []
    options = []
    for character in _party(session, campaign_id):
        for method in METHODS:
            cost = _can(character, method)
            if cost:
                options.append(
                    {
                        "healer_id": character.id,
                        "healer": character.name,
                        "method": method,
                        "label": str(COMBAT_ACTIONS[f"drink_{method}"]["label"])
                        if method in POTIONS
                        else "Healer's Kit (spends a hit die)"
                        if method == KIT
                        else f"Read Scroll of {COMBAT_ACTIONS[spell]['label']}"
                        if (spell := scroll_action(method))
                        else str(COMBAT_ACTIONS[method]["label"]),
                        "cost": cost,
                        "self_only": method in POTIONS,
                    }
                )
    return options


def field_heal(
    session: Session,
    campaign_id: int,
    healer_id: int,
    method: str,
    target_id: int,
    *,
    dice: RandomSource | None = None,
) -> str:
    """Heal one hero outside a fight, spend what it costs, and log it. Returns the message."""
    from dndllm26.game.progression import _require_idle

    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise NotFoundError("Campaign not found.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Use the fight panel while a fight is on.")
    _require_idle(session, campaign_id)
    party = {character.id: character for character in _party(session, campaign_id)}
    healer, target = party.get(healer_id), party.get(target_id)
    if healer is None or target is None:
        raise NotFoundError("That hero is not in this party.")
    if method not in METHODS:
        raise ValidationError("Unknown way to heal.")
    if method in POTIONS and target.id != healer.id:
        raise ValidationError("A potion is drunk by whoever carries it.")
    ails = _touched_away(healer, target) if method == "lay_on_hands" else []
    if target.current_hp >= target.max_hp and not ails:
        raise ValidationError(f"{target.name} is already at full health.")
    if _can(healer, method) is None:
        if method in POTIONS:
            raise ValidationError("There is no such potion in that pack.")
        if method in SPELLS and method in _own_ways(healer):
            raise ValidationError("No spell slot remains for that spell.")
        raise ValidationError(f"{healer.name} can't do that right now.")

    cured: list[str] = []
    if method in POTIONS:
        brew = POTIONS[method]
        name, _count = potions_in_pack(healer, kind=brew)
        healer.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(healer.inventory_json or "[]"), [], [name])
        )
        amount = roll_formula(HEALING[brew], random_source=dice).total
        label = f"drinks a {brew}"
    elif method == KIT:
        sheet = json.loads(target.resources_json or "{}")
        left = int(sheet.get("hit_dice", target.level) or 0)
        if left <= 0:
            raise ValidationError(f"{target.name} has no hit dice left to spend.")
        sheet["hit_dice"] = left - 1
        target.resources_json = json.dumps(sheet)
        die = int(CLASSES[target.character_class]["hit_die"])
        shown = roll_formula(f"1d{die}", random_source=dice).total
        if shown == 1:  # a Healer rolls a 1 again
            shown = roll_formula(f"1d{die}", random_source=dice).total
        amount = shown + proficiency_bonus(healer.level)
        label = "uses a healer's kit" + ("" if target.id == healer.id else f" on {target.name}")
    elif spell := scroll_action(method):
        definition = COMBAT_ACTIONS[spell]
        name, _count = scrolls_in_pack(healer)[spell]
        healer.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(healer.inventory_json or "[]"), [], [name])
        )
        amount = roll_formula(str(definition["effect"]), random_source=dice).total
        label = f"reads a Scroll of {definition['label']}" + (
            "" if target.id == healer.id else f" over {target.name}"
        )
    else:
        definition = COMBAT_ACTIONS[method]
        resources = _resources(healer)
        extra = 0
        if "spell_level" in definition:
            slot = slot_for(resources["spell_slots"], str(definition["spell_level"]))
            resources["spell_slots"][str(slot)] -= 1
            extra = int(slot or 0) - int(definition["spell_level"])
        elif method != "lay_on_hands":
            resources["class_uses"][method] -= 1
        effect = (
            spell_dice(method, healer.level, extra, spell_numbers(healer)[2])
            if method in SPELLS
            else str(definition["effect"])
        )
        shown = roll_formula(effect, random_source=dice)
        amount = shown.total
        if method in SPELLS:
            amount += steady_hands(
                healer, effect, shown.rolls, lambda die: roll_formula(die, random_source=dice)
            )
        amount += heal_bonus(
            subclass_of(healer.resources_json), method, int(slot or 0) if method in SPELLS else 0
        )
        if method == "lay_on_hands":
            pool = int(resources["class_uses"].get(method, 0))
            amount = min(pool, target.max_hp - target.current_hp)
            cured = ails[: (pool - amount) // TOUCH_COST]
            resources["class_uses"][method] = pool - amount - TOUCH_COST * len(cured)
            still = [one for one in json.loads(target.conditions_json or "[]") if one not in cured]
            target.conditions_json = json.dumps(still)
        healer.resources_json = json.dumps(resources)
        label = f"uses {definition['label']}" + (
            "" if target.id == healer.id else f" on {target.name}"
        )
    if has_feat(target, "boon_fortitude"):
        amount += max(0, modifier(target, "constitution"))
    healed = min(target.max_hp - target.current_hp, max(1, amount))
    target.current_hp += healed
    message = f"{healer.name} {label}: +{healed} HP ({target.current_hp}/{target.max_hp})."
    if cured:
        message = message[:-1] + f", and {target.name} is no longer {' or '.join(cured)}."
    session.add(healer)
    session.add(target)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=message))
    campaign.updated_at = now_utc()
    session.add(campaign)
    session.commit()
    return message

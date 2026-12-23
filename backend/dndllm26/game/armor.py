"""Armour class from the armour a hero carries (2024 rules). Magic pluses (+1 chain mail, a
cloak of protection) are added on top in fights, as before."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import ability_modifier
from dndllm26.game.inventory import parse_entry

# name: (category, base AC)
ARMOR: dict[str, tuple[str, int]] = {
    "padded armor": ("light", 11), "padded": ("light", 11),
    "leather armor": ("light", 11), "leather": ("light", 11),
    "studded leather armor": ("light", 12), "studded leather": ("light", 12),
    "hide armor": ("medium", 12), "hide": ("medium", 12),
    "chain shirt": ("medium", 13), "scale mail": ("medium", 14),
    "breastplate": ("medium", 14), "half plate": ("medium", 15), "half plate armor": ("medium", 15),
    "ring mail": ("heavy", 14), "chain mail": ("heavy", 16),
    "splint": ("heavy", 17), "splint armor": ("heavy", 17),
    "plate": ("heavy", 18), "plate armor": ("heavy", 18),
}  # fmt: skip
_ALL = {"light", "medium", "heavy", "shield"}
_MIDDLE = {"light", "medium", "shield"}
TRAINING: dict[str, set[str]] = {
    "Fighter": _ALL, "Paladin": _ALL,
    "Cleric": _MIDDLE, "Ranger": _MIDDLE, "Barbarian": _MIDDLE, "Druid": _MIDDLE,
    "Rogue": {"light"}, "Bard": {"light"}, "Warlock": {"light"},
    "Monk": set(), "Sorcerer": set(), "Wizard": set(),
}  # fmt: skip
_PLUS = re.compile(r"^\+[1-3]\s+")
TWO_HANDED = frozenset(
    {"greataxe", "greatsword", "maul", "glaive", "halberd", "pike", "greatclub", "lance",
     "heavy crossbow", "light crossbow", "longbow", "shortbow"}
)  # fmt: skip


def _two_handed(character: Character) -> str:
    from dndllm26.game.weapons import main_weapon

    name = main_weapon(character)[0]
    return name if name in TWO_HANDED else ""


def _names(character: Character) -> list[str]:
    names = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed:
            names.append(_PLUS.sub("", parsed[0]).strip())
    return names


def armor_class_for(character: Character) -> int:
    training = TRAINING.get(character.character_class, set())
    dex = ability_modifier(int(character.dexterity))
    names = _names(character)
    shield = (
        "shield" in training
        and any("shield" in name for name in names)
        and not _two_handed(character)
    )
    unarmored = 10 + dex
    if character.character_class == "Barbarian":
        unarmored += ability_modifier(int(character.constitution))
    elif character.character_class == "Monk" and not any("shield" in name for name in names):
        unarmored += ability_modifier(int(character.wisdom))
    best = unarmored
    for name in names:
        kind = ARMOR.get(name)
        if kind is None or kind[0] not in training:
            continue
        category, base = kind
        worn = base + (dex if category == "light" else min(dex, 2) if category == "medium" else 0)
        best = max(best, worn)
    return best + (2 if shield else 0)


SAMPLE_FIX_EVENT = "sample_armor_restored"


def _restore_sample_armour(session: Session, campaign_id: int) -> bool:
    """The sample hero, Mira Voss, was shipped without the leather armour her AC 14 assumed.
    Give it back once, so the move to armour-based AC doesn't cost her for our mistake."""
    from dndllm26.db.models import GameEvent
    from dndllm26.game.campaigns import add_event

    if session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == SAMPLE_FIX_EVENT
        )
    ).first():
        return False
    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        names = _names(character)
        if (
            character.name == "Mira Voss"
            and character.character_class == "Rogue"
            and "hooded lantern" in names
            and not any(name in ARMOR for name in names)
        ):
            pack = json.loads(character.inventory_json or "[]")
            character.inventory_json = json.dumps([*pack[:1], "leather armor", *pack[1:]])
            session.add(character)
    add_event(session, campaign_id, SAMPLE_FIX_EVENT, {})
    return True


def sync_armor_class(session: Session, campaign_id: int, *, commit: bool = True) -> None:
    """Keep each hero's AC in step with what they carry (bought, found, given away)."""
    changed = _restore_sample_armour(session, campaign_id)
    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        ac = armor_class_for(character)
        if character.armor_class != ac and commit:
            from dndllm26.db.models import Turn

            session.add(
                Turn(
                    campaign_id=campaign_id,
                    speaker="System",
                    content=f"{character.name}: {worn_label(character)}, AC {character.armor_class}"
                    f" → {ac}.",
                )
            )
        if character.armor_class != ac:
            character.armor_class = ac
            session.add(character)
            changed = True
    if changed and commit:
        session.commit()


def worn_label(character: Character) -> str:
    """'Chain mail and shield', 'No armour', or why carried armour does nothing."""
    training = TRAINING.get(character.character_class, set())
    names = _names(character)
    best = worn_armor(character)
    carried = "shield" in training and any("shield" in name for name in names)
    both_hands = _two_handed(character)
    shield = carried and not both_hands
    untrained = [name for name in names if name in ARMOR and ARMOR[name][0] not in training]
    if best:
        label = best.capitalize()
    elif character.character_class in {"Barbarian", "Monk"}:
        label = "Unarmored Defense"
    else:
        label = "No armour"
    if shield:
        label = f"{label} and shield" if best else f"{label}, shield"
    if not best and untrained:
        label += f" (not trained for {untrained[0]})"
    if carried and both_hands:
        label += f" (shield unused: two-handed {both_hands})"
    return label


NOISY = frozenset(
    {"padded armor", "padded", "scale mail", "half plate", "half plate armor", "ring mail",
     "chain mail", "splint", "splint armor", "plate", "plate armor"}
)  # fmt: skip


def worn_armor(character: Character) -> str:
    """The armour that gives the hero's AC, or '' when none does."""
    training = TRAINING.get(character.character_class, set())
    dex = ability_modifier(int(character.dexterity))
    best, best_ac = "", 10 + dex
    for name in _names(character):
        kind = ARMOR.get(name)
        if kind is None or kind[0] not in training:
            continue
        ac = kind[1] + (dex if kind[0] == "light" else min(dex, 2) if kind[0] == "medium" else 0)
        if ac > best_ac:
            best, best_ac = name, ac
    return best


def stealth_hindrance(character: Character, skill: str | None) -> str | None:
    """Heavy and some medium armour clank: disadvantage on Stealth, as in the rules."""
    if (skill or "").casefold() != "stealth":
        return None
    worn = worn_armor(character)
    return f"{worn} is noisy" if worn in NOISY else None


def speed_for(character: Character) -> int:
    """Walking speed with Unarmored Movement (monk) and Fast Movement (barbarian 5)."""
    speed = int(character.speed)
    level = int(character.level)
    if character.character_class == "Monk" and level >= 2:
        names = _names(character)
        if not worn_armor(character) and not any("shield" in name for name in names):
            speed += 20 if level >= 10 else 15 if level >= 6 else 10
    if character.character_class == "Barbarian" and level >= 5:
        worn = ARMOR.get(worn_armor(character))
        if worn is None or worn[0] != "heavy":
            speed += 10
    return speed

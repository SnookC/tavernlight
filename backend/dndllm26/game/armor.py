"""Armour class from the armour a hero carries (2024 rules). Magic pluses (+1 chain mail, a
cloak of protection) are added on top in fights, as before."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.attunement import attuned, settle
from dndllm26.game.feats import has_feat, origin_news, settle_origins
from dndllm26.game.class_features import settle_grants
from dndllm26.game.path_choices import picked
from dndllm26.game.inventory import parse_entry
from dndllm26.game.scores import modifier, settle_hit_points
from dndllm26.game.treasury import active_items, base_name, carried, identify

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
    "Cleric": _MIDDLE, "Ranger": _MIDDLE, "Barbarian": _MIDDLE, "Druid": {"light", "shield"},
    "Rogue": {"light"}, "Bard": {"light"}, "Warlock": {"light"},
    "Monk": set(), "Sorcerer": set(), "Wizard": set(),
}  # fmt: skip


def training_of(character: Character) -> set[str]:
    """What this hero can wear well: their class's training, and what feats add."""
    from dndllm26.game.feats import feats_of

    from dndllm26.game.subclasses import subclass_of

    trained = set(TRAINING.get(character.character_class, set()))
    if subclass_of(character.resources_json) == "valor" or picked(character, "warden"):
        trained |= _MIDDLE
    if picked(character, "protector"):
        trained.add("heavy")
    feats = feats_of(character.resources_json)
    if "lightly_armored" in feats:
        trained |= {"light", "shield"}
    if "moderately_armored" in feats:
        trained.add("medium")
    if "heavily_armored" in feats:
        trained.add("heavy")
    return trained


def _two_handed(character: Character) -> str:
    from dndllm26.game.weapons import TWO_HANDED_NAMES, main_weapon

    name = main_weapon(character)[0]
    return name if name in TWO_HANDED_NAMES else ""


def _names(character: Character) -> list[str]:
    names = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed:
            names.append(base_name(parsed[0]))
    return names


def is_shield(name: str) -> bool:
    """A shield of any make, magic or not (but not a brooch of shielding)."""
    return base_name(name).split()[-1:] == ["shield"]


def _unarmored(character: Character) -> int:
    """AC without armour, a barbarian's and a monk's own way included, or an archmage's robe."""
    bare = 10 + modifier(character, "dexterity")
    robe = max((item.robe_ac for item in active_items(character)), default=0)
    if robe:
        bare = robe + modifier(character, "dexterity")
    if character.character_class == "Barbarian":
        bare = max(
            bare, 10 + modifier(character, "dexterity") + modifier(character, "constitution")
        )
    elif character.character_class == "Monk" and not any(map(is_shield, _names(character))):
        bare = max(bare, 10 + modifier(character, "dexterity") + modifier(character, "wisdom"))
    elif _graceful(character):
        bare = max(bare, 10 + modifier(character, "dexterity") + modifier(character, "charisma"))
    return bare


def _graceful(character: Character) -> bool:
    """A dancing bard without a shield, and a sorcerer with a dragon's hide."""
    from dndllm26.game.subclasses import subclass_of

    path = subclass_of(character.resources_json)
    return path == "draconic" or (
        path == "dance" and not any(map(is_shield, _names(character)))
    )  # fmt: skip


def _body(character: Character) -> tuple[str, str, int]:
    """The armour that protects this hero best, magic counted: (its name in the pack, the
    ordinary armour it is, the AC it gives before its magic). ('', '', AC) for none."""
    training = training_of(character)
    dex = modifier(character, "dexterity")
    most = 3 if has_feat(character, "medium_armor_master") else 2
    bound = set(attuned(character))
    best = ("", "", _unarmored(character))
    best_ac = best[2]
    for name, _count in carried(character):
        base = base_name(name)
        kind = ARMOR.get(base)
        if kind is None:
            continue
        magic = identify(name)
        if kind[0] not in training and not (magic and magic.trained):
            continue
        ac = kind[1] + (dex if kind[0] == "light" else min(dex, most) if kind[0] == "medium" else 0)
        plus = magic.plus if magic and (not magic.attune or name in bound) else 0
        if ac + plus > best_ac:
            best, best_ac = (name, base, ac), ac + plus
    return best


def worn_entry(character: Character) -> str:
    """The name in the pack of the armour being worn, magic and all, or ''."""
    return _body(character)[0]


def shield_in_use(character: Character) -> str:
    """The shield on the hero's arm (its name in the pack), or '' if they can't use one."""
    training = training_of(character)
    bound = set(attuned(character))
    best, best_plus = "", -1
    for name, _count in carried(character):
        if not is_shield(name):
            continue
        magic = identify(name)
        working = magic is not None and (not magic.attune or name in bound)
        if "shield" not in training and not (working and magic.trained):
            continue
        if _two_handed(character) and not (working and magic.free_hand):
            continue
        plus = magic.plus if working else 0
        if plus > best_plus:
            best, best_plus = name, plus
    return best


def armor_class_for(character: Character) -> int:
    """AC from armour, shield and agility. Magic pluses go on top (magic_items.worn_bonuses)."""
    return _body(character)[2] + (2 if shield_in_use(character) else 0)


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


def _settle_actions(character: Character) -> bool:
    """Older saves kept the class's old spell list among its actions. True if that changed."""
    from dndllm26.game.catalog import CLASSES

    sheet = json.loads(character.resources_json or "{}")
    features = list(CLASSES.get(character.character_class, {}).get("actions", []))
    if "class_actions" not in sheet or sheet["class_actions"] == features:
        return False
    sheet["class_actions"] = features
    character.resources_json = json.dumps(sheet)
    return True


def sync_armor_class(session: Session, campaign_id: int, *, commit: bool = True) -> None:
    """Keep each hero's AC in step with what they carry (bought, found, given away)."""
    from dndllm26.game.combat import active_encounter

    changed = _restore_sample_armour(session, campaign_id)
    quiet = active_encounter(session, campaign_id) is None
    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        fresh = quiet and settle_origins(character)
        fresh = (quiet and settle_grants(character)) or fresh
        if fresh | settle(character) | settle_hit_points(character) | _settle_actions(character):
            session.add(character)
            changed = True
            if commit and fresh and (news := origin_news(character)):
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=news))
        ac = armor_class_for(character)
        if character.armor_class != ac and commit:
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
    training = training_of(character)
    names = _names(character)
    best = worn_armor(character)
    both_hands = _two_handed(character)
    shield = bool(shield_in_use(character))
    idle = "shield" in training and any(map(is_shield, names)) and not shield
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
    if idle and both_hands:
        label += f" (shield unused: two-handed {both_hands})"
    return label


NOISY = frozenset(
    {"padded armor", "padded", "scale mail", "half plate", "half plate armor", "ring mail",
     "chain mail", "splint", "splint armor", "plate", "plate armor"}
)  # fmt: skip


def worn_armor(character: Character) -> str:
    """The armour that gives the hero's AC (the ordinary name of it), or '' when none does."""
    return _body(character)[1]


def stealth_hindrance(character: Character, skill: str | None) -> str | None:
    """Heavy and some medium armour clank: disadvantage on Stealth, as in the rules."""
    if (skill or "").casefold() != "stealth":
        return None
    name, worn, _ac = _body(character)
    magic = identify(name) if name else None
    return f"{worn} is noisy" if worn in NOISY and not (magic and magic.quiet) else None


def speed_for(character: Character) -> int:
    """Walking speed with Unarmored Movement (monk) and Fast Movement (barbarian 5)."""
    speed = int(character.speed)
    level = int(character.level)
    if character.character_class == "Monk" and level >= 2:
        if not worn_armor(character) and not any(map(is_shield, _names(character))):
            speed += 20 if level >= 10 else 15 if level >= 6 else 10
    if character.character_class == "Barbarian" and level >= 5:
        worn = ARMOR.get(worn_armor(character))
        if worn is None or worn[0] != "heavy":
            speed += 10
    if has_feat(character, "speedy"):
        speed += 10
    if level >= 7 and json.loads(character.resources_json or "{}").get("subclass") == "glory":
        speed += 10  # Aura of Alacrity
    if has_feat(character, "boon_speed"):
        speed += 30
    return max([speed, *(item.min_speed for item in active_items(character))])

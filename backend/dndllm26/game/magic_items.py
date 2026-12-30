"""What a hero's magic does to the numbers of a fight. The items themselves are in treasury.py."""

from __future__ import annotations

from dndllm26.db.models import Character
from dndllm26.game.treasury import describe, weapon_in_hand, worn_items

WEAPONS = (
    "sword", "longsword", "shortsword", "greatsword", "rapier", "scimitar", "dagger", "axe",
    "handaxe", "battleaxe", "greataxe", "mace", "warhammer", "hammer", "maul", "spear",
    "javelin", "trident", "glaive", "halberd", "pike", "flail", "morningstar", "club",
    "quarterstaff", "staff", "sickle", "whip", "bow", "longbow", "shortbow", "crossbow",
    "light crossbow", "heavy crossbow", "hand crossbow", "sling", "weapon",
)  # fmt: skip
BOWS = frozenset({"longbow", "shortbow"})


def describe_item(entry: str) -> str:
    """A short note for magic items (empty for ordinary gear)."""
    from dndllm26.game.inventory import parse_entry
    from dndllm26.game.scrolls import describe_scroll

    parsed = parse_entry(entry)
    if not parsed:
        return ""
    return describe_scroll(parsed[0]) or describe(parsed[0])


def worn_bonuses(character: Character) -> dict[str, int]:
    """Magic that counts for what the hero actually uses: the weapon in hand, the armour worn,
    the shield on their arm, and cloaks, rings and the like they are attuned to."""
    from dndllm26.game.armor import shield_in_use, worn_armor
    from dndllm26.game.treasury import drunk
    from dndllm26.game.weapons import main_weapon

    weapon = weapon_in_hand(character)
    attack = weapon.plus if weapon else 0
    if any(item.name == "oil of sharpness" for item in drunk(character)):
        attack = max(attack, 3)
    from dndllm26.game.ammunition import best_shot

    attack += best_shot(character)
    damage = attack
    armor = 0
    bare = not worn_armor(character) and not shield_in_use(character)
    for item in worn_items(character):
        if item.kind in {"armor", "shield"}:
            armor += item.plus
        armor += item.ac + (item.bare_ac if bare else 0)
        if item.bow_damage and main_weapon(character)[0] in BOWS:
            damage += item.bow_damage
    return {"attack": attack, "damage": damage, "armor": armor}


def save_bonus(character: Character) -> int:
    """What cloaks, rings and lucky stones add to every saving throw, and what the curse of Euryale or
    three days as the Fool take off."""
    from dndllm26.game.curios import fated, luck_today

    held = fated(character)
    curse = (2 if held.get("euryale") else 0) + (
        5 if held and luck_today(character) == "fool" else 0
    )
    return sum(item.saves for item in worn_items(character)) - curse


def mastery(character: Character) -> int:
    """An Ioun Stone of Mastery: 1 more wherever proficiency counts."""
    return max((item.mastery for item in worn_items(character)), default=0)


def check_bonus(character: Character) -> int:
    """What a stone of good luck adds to every ability check."""
    return sum(item.checks for item in worn_items(character))


def resisted(character: Character) -> set[str]:
    return {kind for item in worn_items(character) for kind in item.resist}


def immune(character: Character) -> set[str]:
    return {kind for item in worn_items(character) for kind in item.immune}


def save_edge(character: Character, against: str) -> str | None:
    """The item that rolls a save twice against this ('spells', 'poison'), named for the log."""
    return next(
        (
            item.name.capitalize()
            for item in worn_items(character)
            if against in item.save_advantage
        ),
        None,
    )


def wears(character: Character, trait: str) -> str | None:
    """The working item with this trait (crit_proof, blur, evade, steadies...), or None."""
    return next((item.name for item in worn_items(character) if getattr(item, trait)), None)


def spell_bonuses(character: Character) -> tuple[int, int]:
    """(to spell attacks, to the save DC): the best of each, as they don't add up."""
    items = worn_items(character)
    return (
        max((item.spell_attack for item in items), default=0),
        max((item.spell_dc for item in items), default=0),
    )

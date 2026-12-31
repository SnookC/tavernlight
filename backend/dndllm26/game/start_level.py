"""Beginning a campaign above level 1, by the 2024 table: the usual kit, more money, and a few
magic items for heroes who'd have found some by now.

    levels 2-4    1 common item
    levels 5-10   500 gp + 1d10 x 25 gp, 1 common and 1 uncommon item
    levels 11-16  5,000 gp + 1d10 x 250 gp, 2 common, 3 uncommon and 1 rare
    levels 17-20  20,000 gp + 1d10 x 250 gp, 2 common, 4 uncommon, 3 rare and 1 very rare
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Character, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.treasury import RARITIES, identify, may_attune
from dndllm26.game.weapons import main_weapon

# (from level, gold, what the d10 is worth, how many common, uncommon, rare, very rare)
_TIERS = (
    (17, 20_000, 250, (2, 4, 3, 1)),
    (11, 5_000, 250, (2, 3, 1, 0)),
    (5, 500, 25, (1, 1, 0, 0)),
    (2, 0, 0, (1, 0, 0, 0)),
)
_FIGHTERS = ("Fighter", "Barbarian", "Paladin", "Ranger", "Rogue", "Monk")
_MOST_ATTUNED = 3
_COMMON = ("healing potion", "potion of climbing", "antitoxin")


def _wishes(character: Character) -> dict[str, tuple[str, ...]]:
    """What suits this hero, best first. "+1", "+2" and "+3" stand for their own weapon."""
    if character.character_class in _FIGHTERS:
        strong = character.strength > character.dexterity
        return {
            "uncommon": ("+1", "cloak of protection", "bag of holding",
                         "gauntlets of ogre power" if strong else "boots of elvenkind",
                         "goggles of night", "potion of greater healing", "rope of climbing"),
            "rare": ("+2", "ring of protection",
                     "belt of hill giant strength" if strong else "boots of speed",
                     "potion of superior healing", "potion of heroism"),
            "very rare": ("+3", "potion of supreme healing"),
        }  # fmt: skip
    return {
        "uncommon": ("wand of the war mage", "cloak of protection", "bag of holding",
                     "pearl of power", "goggles of night", "potion of greater healing",
                     "rope of climbing"),
        "rare": ("staff of healing", "wand of fireballs", "ring of protection",
                 "potion of superior healing", "potion of heroism"),
        "very rare": ("staff of fire", "robe of stars", "potion of supreme healing"),
    }  # fmt: skip


def gear_for(character: Character, counts: tuple[int, int, int, int]) -> list[str]:
    """The magic items a hero of this level brings, no more than three of them to attune to."""
    weapon = main_weapon(character)[0]
    found: list[str] = []
    attuned = 0
    best = max((n for n, count in enumerate(counts) if n and count), default=0)
    for tier in (3, 2, 1):  # the finest first, while there's room to attune
        left, rarity = counts[tier], RARITIES[tier]
        for wish in _wishes(character)[rarity]:
            if not left:
                break
            if wish.startswith("+"):
                if not weapon or tier != best:
                    continue  # one good weapon, of the best kind on offer
                wish = f"{wish} {weapon}"
            item = identify(wish)
            if item is None or may_attune(character, item):
                continue
            if item.attune:
                if attuned == _MOST_ATTUNED:
                    continue
                attuned += 1
            found.append(wish)
            left -= 1
    return [*found, *_COMMON[: counts[0]]]


def outfit(character: Character, random_source: RandomSource | None = None) -> list[str]:
    """Money and magic for a hero who begins at this level. Returns what they were given."""
    tier = next((row for row in _TIERS if character.level >= row[0]), None)
    if tier is None:
        return []
    _level, gold, per_pip, counts = tier
    items = gear_for(character, counts)
    if gold:
        gold += per_pip * roll_formula("1d10", random_source=random_source).total
        items.append(f"{gold} gp")
    pack = json.loads(character.inventory_json or "[]")
    weapon = main_weapon(character)[0]
    swapped = [weapon] if weapon and any(one.startswith("+") for one in items) else []
    character.inventory_json = json.dumps(
        apply_inventory_changes(pack, items, swapped), ensure_ascii=False
    )
    return items


def start_at(session: Session, campaign: Campaign, level: int) -> None:
    """The whole party begins at this level, rested and ready."""
    from dndllm26.game.armor import armor_class_for
    from dndllm26.game.progression import LEVEL_THRESHOLDS, apply_levels

    if level <= 1:
        return
    campaign.milestone_points = LEVEL_THRESHOLDS[level]
    session.add(campaign)
    session.flush()
    apply_levels(session, campaign)
    from dndllm26.game.veterans import veteran_of

    old_hands = []
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign.id)
    ).all():
        if of := veteran_of(character.resources_json):  # they bring what they've earned
            old_hands.append((character.name, of))
        else:
            outfit(character)
        character.current_hp = character.max_hp
        character.armor_class = armor_class_for(character)
        session.add(character)
    said = f"The party begins at level {level}, with money and magic to match."
    for name, of in old_hands:
        said = f"{name} comes from {of}, with everything they won there. The party begins at level {level}."
    session.add(Turn(campaign_id=campaign.id, speaker="System", content=said))

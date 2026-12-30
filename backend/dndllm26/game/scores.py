"""Ability scores as they stand right now, with magic counted: a belt of giant strength sets
Strength, an ioun stone adds to a score, a potion lasts an hour."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.catalog import ability_modifier

ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
HIT_POINTS = "item_hp"


def score(character: Character, ability: str) -> int:
    from dndllm26.game.treasury import active_items

    own = int(getattr(character, ability))
    if not (character.inventory_json or character.resources_json):
        return own
    items = active_items(character)
    best = own
    for item in items:
        for raised, amount in item.raises:
            if raised == ability and best < 20:
                best = min(20, best + amount)
    lift = GIANT_GRIP if ability == "strength" and _hammer(items) else 0
    for item in items:
        for set_ability, value in item.scores:
            if set_ability == ability:
                best = max(best, min(30, value + (lift if item.kind != "potion" else 0)))
    return best


GIANT_GRIP = 4


def _hammer(items: list) -> bool:
    """A Hammer of Thunderbolts, with a giant's belt or ogre's gauntlets to swing it."""
    return any(item.name == "hammer of thunderbolts" for item in items)


def hammer_of_giants(character: Character) -> bool:
    from dndllm26.game.treasury import active_items

    items = active_items(character)
    return _hammer(items) and any(
        ability == "strength"
        for item in items
        if item.kind != "potion"
        for ability, _score in item.scores
    )


def modifier(character: Character, ability: str) -> int:
    return ability_modifier(score(character, ability))


def boosted(character: Character) -> dict[str, int]:
    """Abilities that magic has changed, for the hero card."""
    return {
        ability: now
        for ability in ABILITIES
        if (now := score(character, ability)) != int(getattr(character, ability))
    }


def settle_hit_points(character: Character) -> bool:
    """Constitution from magic brings hit points with it, and takes them away when it goes. So does a
    berserker axe."""
    from dndllm26.game.treasury import active_items

    gained = (
        ability_modifier(score(character, "constitution"))
        - ability_modifier(int(character.constitution))
        + sum(item.more_hp for item in active_items(character))
    ) * int(character.level)
    resources = json.loads(character.resources_json or "{}")
    before = int(resources.get(HIT_POINTS, 0))
    if gained == before:
        return False
    character.max_hp = max(1, character.max_hp + gained - before)
    if character.current_hp > 0:
        character.current_hp = max(1, min(character.max_hp, character.current_hp + gained - before))
    resources[HIT_POINTS] = gained
    character.resources_json = json.dumps(resources)
    return True

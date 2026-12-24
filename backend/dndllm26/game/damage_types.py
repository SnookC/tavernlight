"""Damage types: what a weapon or spell deals, and what each foe makes of it.

By the book: an immune foe takes nothing, a resistant one half, a vulnerable one double. A blow
with two types (Ice Storm's hail and frost) splits evenly between them. Ordinary weapons that
glance off stone or spirit are handled separately (combat.stone_skin); magic weapons get past
that, but a skeleton is still weak to a magic mace.
"""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.monsters import immune_to, resists, weak_to
from dndllm26.game.weapons import main_weapon, offhand_weapon

ACTION_TYPES: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(
        ("fire_bolt", "produce_flame", "burning_hands", "scorching_ray", "fireball", "fire_storm",
         "breath_weapon"),
        ("fire",),
    ),
    "meteor_swarm": ("fire", "bludgeoning"),
    "ice_storm": ("bludgeoning", "cold"),
    "cone_of_cold": ("cold",),
    **dict.fromkeys(
        ("lightning_bolt", "call_lightning", "lightning_arrow", "chain_lightning"), ("lightning",)
    ),
    **dict.fromkeys(("thunderwave", "shatter"), ("thunder",)),
    **dict.fromkeys(
        ("sacred_flame", "guiding_bolt", "sunbeam", "moonbeam", "spirit_guardians",
         "guardian_of_faith"),
        ("radiant",),
    ),
    **dict.fromkeys(("eldritch_blast", "magic_missile", "spiritual_weapon"), ("force",)),
    **dict.fromkeys(("vicious_mockery", "dissonant_whispers"), ("psychic",)),
    **dict.fromkeys(("hail_of_thorns", "spike_growth"), ("piercing",)),
    **dict.fromkeys(("circle_of_death", "finger_of_death"), ("necrotic",)),
    "flurry_of_blows": ("bludgeoning",),
    "throw_acid": ("acid",),
    "pole_strike": ("bludgeoning",),
    "throw_alchemists_fire": ("fire",),
    "throw_holy_water": ("radiant",),
}  # fmt: skip
_BLUNT = frozenset(
    {"club", "greatclub", "light hammer", "mace", "quarterstaff", "warhammer", "flail", "maul",
     "sling", ""}
)  # fmt: skip
_SHARP = frozenset(
    {"sickle", "handaxe", "scimitar", "longsword", "battleaxe", "glaive", "halberd", "greataxe",
     "greatsword", "whip"}
)  # fmt: skip


def weapon_type(name: str) -> str:
    """Bludgeoning, slashing or piercing; bare hands are bludgeoning."""
    return "bludgeoning" if name in _BLUNT else "slashing" if name in _SHARP else "piercing"


def blow_types(
    action_id: str, character: Character | None, *, beast: bool = False
) -> tuple[str, ...]:
    """What this action deals: the spell's types, or those of the weapon in hand."""
    if action_id in ACTION_TYPES:
        return ACTION_TYPES[action_id]
    if beast:
        return ("piercing",)
    if character is None:
        return ()
    if action_id == "offhand_attack":
        second = offhand_weapon(character)
        return (weapon_type(second[0]),) if second else ()
    return (weapon_type(main_weapon(character)[0]),)


def temper(key: str, damage: int, types: tuple[str, ...]) -> tuple[int, str]:
    """The damage that gets through, and one of '', 'immune', 'resists', 'vulnerable'."""
    if damage <= 0 or not types:
        return damage, ""
    immune, tough, weak = immune_to(key), resists(key), weak_to(key)
    through = 0
    for index, kind in enumerate(types):
        share = damage // len(types) + (index < damage % len(types))
        if kind in immune:
            continue
        if kind in tough:
            share //= 2
        if kind in weak:
            share *= 2
        through += share
    if through == damage:
        return damage, ""
    return through, "immune" if through == 0 else "vulnerable" if through > damage else "resists"


def temper_line(foe: str, types: tuple[str, ...], verdict: str) -> str:
    """How the table hears it."""
    what = " and ".join(types)
    if verdict == "immune":
        return f"{foe} is immune to {what}: no damage."
    if verdict == "vulnerable":
        return f"{foe} is vulnerable to {what}: double damage."
    return f"{foe} resists {what}: half damage."


def known_defences(resources_json: str | None) -> bool:
    """True once the party has studied this foe."""
    try:
        return bool(json.loads(resources_json or "{}").get("studied"))
    except (TypeError, ValueError):
        return False

"""What some spells use up: diamonds, ruby dust, incense (2024 rules). Whoever casts one pays for it from
the party's purses, and the game takes it that it was bought beforehand."""

from __future__ import annotations

from collections.abc import Sequence

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character

# spell -> what it costs in gold pieces, and what that buys.
MATERIALS: dict[str, tuple[int, str]] = {
    "find_familiar": (10, "incense"), "illusory_script": (10, "ink"),
    "protection_from_evil": (25, "holy water"), "arcane_lock": (25, "gold dust"),
    "continual_flame": (50, "ruby dust"), "magic_mouth": (10, "jade dust"),
    "glyph_of_warding": (200, "powdered diamond"), "magic_circle": (100, "powdered silver"),
    "nondetection": (25, "diamond dust"), "divination": (25, "incense"), "stoneskin": (100, "diamond dust"),
    "awaken": (1000, "an agate"), "greater_restoration": (100, "diamond dust"), "hallow": (1000, "incense"),
    "legend_lore": (250, "incense"), "planar_binding": (1000, "a jewel"), "raise_dead": (500, "a diamond"),
    "reincarnate": (1000, "rare oils"), "teleportation_circle": (50, "rare inks"),
    "heroes_feast": (1000, "a bowl set with gems"), "true_seeing": (25, "mushroom powder"),
    "create_undead": (450, "three black onyx stones"), "forcecage": (1500, "ruby dust"),
    "resurrection": (1000, "a diamond"), "sequester": (5000, "gem dust"),
    "simulacrum": (1500, "powdered ruby"), "symbol": (1000, "powdered diamond"), "clone": (1000, "a diamond"),
    "astral_projection": (1100, "a jacinth and a silver bar"), "true_resurrection": (25000, "diamonds"),
}  # fmt: skip


def _purse(party: Sequence[Character]) -> int:
    from dndllm26.game.temple import _purse as gold_of

    return sum(gold_of(member) for member in party)


def affords(party: Sequence[Character], key: str) -> bool:
    return key not in MATERIALS or _purse(party) >= MATERIALS[key][0]


def short_of(party: Sequence[Character], key: str) -> str:
    """Why it can't be cast for want of materials, or ""."""
    if affords(party, key):
        return ""
    gold, what = MATERIALS[key]
    return f"it uses up {what} worth {gold:,} gp"


def use_up(party: Sequence[Character], key: str, name: str) -> str:
    """Take the price of the materials. Returns "ruby dust worth 50 gp", or "" for a spell without any."""
    if key not in MATERIALS:
        return ""
    gold, what = MATERIALS[key]
    if not affords(party, key):
        raise ConflictError(
            f"{name} uses up {what} worth {gold:,} gp, and the party has {_purse(party):,} gp."
        )
    from dndllm26.game.temple import _take

    _take(list(party), gold)
    return f"{what} worth {gold:,} gp"

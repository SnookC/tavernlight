"""What paths run on: superiority dice, psionic dice, Channel Divinity and things that work so many
times a day.

The sheet keeps what has been *spent* ("path_used"), so a long rest only has to forget it and a
hero who gains a level has the new uses at once. A barbarian's Rage and a monk's Focus are the
class's own and stay where they were ("class_uses").
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from dndllm26.db.models import Character
from dndllm26.game.scores import modifier

USED = "path_used"
OWN_POOLS = {"rage": "rage", "focus": "flurry_of_blows"}  # kept with the class's own uses


def _steps(*steps: tuple[int, int]) -> Callable[[Character], int]:
    return lambda character: max(
        (count for level, count in steps if character.level >= level), default=0
    )


def _bonus(ability: str) -> Callable[[Character], int]:
    return lambda character: max(1, modifier(character, ability))


@dataclass(frozen=True)
class Pool:
    name: str
    paths: tuple[str, ...]  # the paths (or the class) that have it
    most: Callable[[Character], int]
    short: str = ""  # what a short rest gives back: "all", "one" or nothing


ONCE = _steps((3, 1))
PSI_DICE = _steps((3, 4), (5, 6), (9, 8), (13, 10), (17, 12))
POOLS: dict[str, Pool] = {
    "superiority": Pool("Superiority dice", ("battle_master",), _steps((3, 4), (7, 5), (15, 6)),
                        "all"),
    "insight": Pool("Know Your Enemy", ("battle_master",), _steps((7, 1))),
    "psi": Pool("Psionic dice", ("psi_warrior", "soulknife"), PSI_DICE, "one"),
    "bulwark": Pool("Bulwark of Force", ("psi_warrior",), _steps((15, 1))),
    "telekinesis": Pool("Telekinetic Hold", ("psi_warrior",), _steps((18, 1))),
    "presence": Pool("Intimidating Presence", ("berserker",), _steps((14, 1))),
    "gods_dice": Pool("Warrior of the Gods (d12)", ("zealot",),
                      _steps((3, 4), (6, 5), (12, 6), (17, 7))),
    "war_cry": Pool("Zealous Presence", ("zealot",), _steps((10, 1))),
    "wholeness": Pool("Wholeness of Body", ("open_hand",),
                      lambda c: _bonus("wisdom")(c) if c.level >= 6 else 0),
    "mercy": Pool("Free Hands of Healing and Harm", ("mercy",),
                  lambda c: _bonus("wisdom")(c) if c.level >= 11 else 0),
    "last_mercy": Pool("Hand of Ultimate Mercy", ("mercy",), _steps((17, 1))),
    "channel": Pool("Channel Divinity", ("Paladin",), _steps((3, 2), (11, 3)), "one"),
    "glory": Pool("Level 20 feature", ("devotion", "vengeance", "ancients", "glory"),
                  _steps((20, 1))),
    "undying": Pool("Undying Sentinel", ("ancients",), _steps((15, 1))),
    "defense": Pool("Glorious Defense", ("glory",),
                    lambda c: _bonus("charisma")(c) if c.level >= 15 else 0),
    "dread": Pool("Dread Ambusher", ("gloom_stalker",), _bonus("wisdom")),
    "fey_friend": Pool("Fey Reinforcements", ("fey_wanderer",), _steps((11, 1))),
    "misty": Pool("Misty Wanderer", ("fey_wanderer",),
                  lambda c: _bonus("wisdom")(c) if c.level >= 15 else 0),
    "veil": Pool("Psychic Veil", ("soulknife",), _steps((13, 1))),
    "rend": Pool("Rend Mind", ("soulknife",), _steps((17, 1))),
    "spell_thief": Pool("Spell Thief", ("arcane_trickster",), _steps((17, 1))),
}  # fmt: skip


def most(character: Character, pool: str) -> int:
    """How many this hero has when rested: 0 for a pool that isn't theirs."""
    from dndllm26.game.subclasses import subclass_of

    if pool in OWN_POOLS:
        from dndllm26.game.catalog import CLASSES, uses_at

        action = OWN_POOLS[pool]
        if action not in CLASSES.get(character.character_class, {}).get("actions", []):
            return 0
        return int(uses_at(action, character.level) or 0)
    found = POOLS[pool]
    if not {subclass_of(character.resources_json), character.character_class} & set(found.paths):
        return 0
    return found.most(character)


def left(sheet: dict[str, Any], character: Character, pool: str) -> int:
    full = most(character, pool)
    if pool in OWN_POOLS:
        return int(sheet.get("class_uses", {}).get(OWN_POOLS[pool], full)) if full else 0
    return max(0, full - int(sheet.get(USED, {}).get(pool, 0)))


def spend(sheet: dict[str, Any], character: Character, pool: str, count: int = 1) -> None:
    if pool in OWN_POOLS:
        uses = sheet.setdefault("class_uses", {})
        uses[OWN_POOLS[pool]] = max(0, left(sheet, character, pool) - count)
        return
    used = sheet.setdefault(USED, {})
    used[pool] = int(used.get(pool, 0)) + count


def can_pay(sheet: dict[str, Any], character: Character, cost: Iterable[tuple[str, int]]) -> bool:
    return all(left(sheet, character, pool) >= count for pool, count in cost)


def pay_from(
    sheet: dict[str, Any], character: Character, cost: Iterable[tuple[str, int]]
) -> None:  # fmt: skip
    for pool, count in cost:
        spend(sheet, character, pool, count)


def short_rest(sheet: dict[str, Any], character: Character) -> list[str]:
    """What an hour's rest gives back. Returns the names of the pools that filled up at all."""
    used = sheet.get(USED, {})
    back = []
    for pool, spent in list(used.items()):
        found = POOLS.get(pool)
        if found is None or not found.short or int(spent) <= 0:
            continue
        used[pool] = 0 if found.short == "all" else int(spent) - 1
        back.append(found.name)
    return back


def pools_of(character: Character, sheet: dict[str, Any]) -> list[dict[str, Any]]:
    """The hero's pools for the Party sheet: name, how many are left, and out of how many."""
    return [
        {"name": pool.name, "left": left(sheet, character, key), "most": most(character, key)}
        for key, pool in POOLS.items()
        if most(character, key)
    ]

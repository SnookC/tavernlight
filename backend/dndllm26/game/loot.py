"""What beaten foes were carrying. Coin for people, nothing for beasts and the mindless dead."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.hoard import pick_treasure
from dndllm26.game.monsters import MONSTERS, keys_where
from dndllm26.game.scrolls import SCROLL_CARRIERS, SCROLLS, scroll_name
from dndllm26.game.inventory import apply_inventory_changes, parse_entry

# enemy key -> (dice, coin, multiplier); None carries nothing worth taking.
LOOT: dict[str, tuple[str, str, int] | None] = {
    "bandit": ("3d6", "sp", 1),
    "bugbear": ("2d6", "gp", 1),
    "cultist": ("2d6", "sp", 1),
    "dire_wolf": None,
    "giant_rat": None,
    "giant_spider": None,
    "specter": None,
    "shadow": None,
    "brown_bear": None,
    "boar": None,
    "lizardfolk": ("2d6", "cp", 1),
    "hell_hound": None,
    "manticore": None,
    "wyvern": None,
    "gelatinous_cube": ("4d6", "gp", 1),  # coins left behind by its past meals
    "basilisk": None,
    "giant_scorpion": None,
    "goblin": ("2d6", "cp", 1),
    "guard": ("2d6", "sp", 1),
    "hill_giant": ("5d6", "gp", 1),
    "hobgoblin": ("2d6", "sp", 1),
    "kobold": ("2d6", "cp", 1),
    "ogre": ("3d6", "gp", 1),
    "orc": ("2d6", "sp", 1),
    "owlbear": None,
    "skeleton": None,
    "thug": ("2d6", "gp", 1),
    "troll": ("4d6", "gp", 1),
    "wight": ("2d6", "gp", 1),
    "wolf": None,
    "young_dragon": ("6d6", "gp", 10),
    "fire_giant": ("4d6", "gp", 10),
    "adult_dragon": ("12d6", "gp", 10),
    "zombie": None,
    "gnoll": ("2d6", "sp", 1),
    "ghoul": None,
    "harpy": None,
    "veteran": ("3d6", "gp", 1),
    "gargoyle": None,
    "mimic": ("3d6", "gp", 1),
    "minotaur": ("2d6", "gp", 1),
    "mage": ("2d6", "gp", 1),
    "priest": ("2d6", "sp", 1),
    "werewolf": ("2d6", "gp", 1),
    "vampire_spawn": ("3d6", "gp", 1),
    "bandit_captain": ("4d6", "gp", 1),
    "ettin": ("2d6", "gp", 1),
    "young_white_dragon": ("6d6", "gp", 10),
    "young_blue_dragon": ("6d6", "gp", 10),
    "young_green_dragon": ("6d6", "gp", 10),
    "young_black_dragon": ("6d6", "gp", 10),
    **{key: monster.loot for key, monster in MONSTERS.items()},
}
PEOPLE = keys_where("people") | frozenset(
    {
        "bandit",
        "bugbear",
        "cultist",
        "goblin",
        "guard",
        "hobgoblin",
        "kobold",
        "orc",
        "thug",
        "veteran",
        "mage",
        "priest",
        "bandit_captain",
    }
)
POTION = "healing potion"
GREATER_POTION = "potion of greater healing"
# Foes who may carry a magic item (1 in 6; a dragon's hoard always holds one).
GREAT_FOES = keys_where("great") | frozenset(
    {
        "troll",
        "hill_giant",
        "young_dragon",
        "adult_dragon",
        "fire_giant",
        "wight",
        "ogre",
        "minotaur",
        "mimic",
        "vampire_spawn",
        "ettin",
        "bandit_captain",
        "wyvern",
        "young_white_dragon",
        "young_blue_dragon",
        "young_green_dragon",
        "young_black_dragon",
    }
)
LOOT_EVENT = "loot_found"
_SMALL_TO_LARGE = ("cp", "sp", "ep", "gp", "pp")


def roll_loot(
    enemy_keys: Iterable[str],
    dice: RandomSource | None = None,
    *,
    party: Sequence[Character] = (),
) -> list[str]:
    keys = list(enemy_keys)
    coins = dict.fromkeys(_SMALL_TO_LARGE, 0)
    for key in keys:
        entry = LOOT.get(key)
        if entry is None:
            continue
        formula, coin, multiplier = entry
        coins[coin] += roll_formula(formula, random_source=dice).total * multiplier
    found = [f"{coins[coin]} {coin}" for coin in _SMALL_TO_LARGE if coins[coin] > 0]
    if any(key in PEOPLE for key in keys) and roll_formula("1d6", random_source=dice).total == 6:
        found.append(POTION)
    great = [key for key in keys if key in GREAT_FOES]
    hoard = any(key.endswith("_dragon") for key in great)
    if great and (hoard or roll_formula("1d6", random_source=dice).total == 6):
        found.append(pick_treasure(party, dice))
    if great and roll_formula("1d6", random_source=dice).total >= 5:
        found.append(GREATER_POTION)
    if (great or SCROLL_CARRIERS.intersection(keys)) and roll_formula(
        "1d6", random_source=dice
    ).total == 6:
        spell = SCROLLS[roll_formula(f"1d{len(SCROLLS)}", random_source=dice).total - 1]
        found.append(scroll_name(spell))
    return found


def collect_loot(
    session: Session, campaign_id: int, enemy_keys: list[str], events: list[str]
) -> list[str]:
    """Roll what the fallen carried and put it in the hero's pack (or the first companion's)."""
    party = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    found = roll_loot(enemy_keys, party=party)
    if not found:
        return []
    keeper = next((c for c in party if c.role == "protagonist"), party[0] if party else None)
    if keeper is None:
        return []
    keeper.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(keeper.inventory_json or "[]"), found, [])
    )
    session.add(keeper)
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, LOOT_EVENT, {"items": found, "claimed": False})
    events.append(f"You search the fallen and find {', '.join(found)}.")
    return found


def without_paid_loot(session: Session, campaign_id: int, gained: Iterable[str]) -> list[str]:
    """The next narration often retells the find: don't pay it twice. Each find is used once."""
    from dndllm26.db.models import GameEvent

    pending = session.exec(
        select(GameEvent).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == LOOT_EVENT
        )
    ).all()
    owed: list[tuple[str, int]] = []
    for event in pending:
        payload = json.loads(event.payload_json)
        if payload.get("claimed"):
            continue
        owed += [parsed for item in payload.get("items", []) if (parsed := parse_entry(item))]
        payload["claimed"] = True
        event.payload_json = json.dumps(payload)
        session.add(event)
    kept: list[str] = []
    for item in gained:
        parsed = parse_entry(item)
        if parsed is not None and parsed in owed:
            owed.remove(parsed)
            continue
        kept.append(item)
    return kept

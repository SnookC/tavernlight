"""Exhaustion levels (2024 rules). Each level takes 2 off every d20 test; a long rest takes one
away; the sixth kills. The level lives in the hero's resources; the plain "exhausted" condition
marks it on the sheet and in fights."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session

from dndllm26.game import style

MAX_LEVEL = 6
CONDITION = "exhausted"


def _parts(hero: Any) -> tuple[dict, list]:
    try:
        resources = json.loads(getattr(hero, "resources_json", None) or "{}")
    except (TypeError, ValueError):
        resources = {}
    try:
        conditions = json.loads(getattr(hero, "conditions_json", None) or "[]")
    except (TypeError, ValueError):
        conditions = []
    return resources if isinstance(resources, dict) else {}, list(conditions)


def level_from(resources: dict, conditions: list) -> int:
    if CONDITION not in conditions:
        return 0
    try:
        return max(1, min(MAX_LEVEL, int(resources.get("exhaustion") or 1)))
    except (TypeError, ValueError):
        return 1  # saves from before levels: the plain condition is level 1


def exhaustion_level(hero: Any) -> int:
    return level_from(*_parts(hero))


def exhaustion_penalty(hero: Any) -> int:
    """What exhaustion takes off a d20 test, and coming back from the dead."""
    from dndllm26.game.temple import raised_penalty

    return 2 * exhaustion_level(hero) + raised_penalty(hero)


def _store(hero: Any, resources: dict, conditions: list, level: int) -> None:
    conditions = [value for value in conditions if value != CONDITION]
    if level > 0:
        resources["exhaustion"] = level
        conditions.append(CONDITION)
    else:
        resources.pop("exhaustion", None)
    hero.resources_json = json.dumps(resources)
    hero.conditions_json = json.dumps(conditions)


def clear_exhaustion(hero: Any) -> None:
    resources, conditions = _parts(hero)
    _store(hero, resources, conditions, 0)


def add_exhaustion(session: Session, hero: Any, levels: int = 1, *, cause: str = "") -> int:
    """Add levels; the sixth kills a hero in the true style (the easy style stops at five).
    Returns the new level."""
    resources, conditions = _parts(hero)
    level = level_from(resources, conditions) + levels
    if level >= MAX_LEVEL and not style.is_true():
        level = MAX_LEVEL - 1
    level = max(0, min(MAX_LEVEL, level))
    _store(hero, resources, conditions, level)
    session.add(hero)
    if level >= MAX_LEVEL:
        from dndllm26.game.history import record_fallen

        session.flush()
        record_fallen(session, hero, f"Died of exhaustion{' after ' + cause if cause else ''}.")
    return level


def ease_after_long_rest(resources: dict, conditions: list) -> tuple[dict, list]:
    """A long rest takes one level away. Works on the parts so the rest code can rebuild them."""
    level = level_from(resources, conditions)
    if level <= 1:
        resources.pop("exhaustion", None)
        return resources, [value for value in conditions if value != CONDITION]
    resources["exhaustion"] = level - 1
    return resources, conditions

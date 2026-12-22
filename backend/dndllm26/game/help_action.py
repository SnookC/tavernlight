"""The Help action: a companion who lends a hand gives the hero advantage on the check."""

from __future__ import annotations

import re
from collections.abc import Iterable

from dndllm26.db.models import Character

_HELP = re.compile(
    r"\b(?:help|helps|helping|assist|assists|assisting|aid|aids|together|boost|boosts|"
    r"steady|steadies|hold the rope|give me a hand|lend a hand)\b",
    re.IGNORECASE,
)


def helper_in(action: str, companions: Iterable[Character]) -> str | None:
    """The conscious companion the player names as helping, if any."""
    if not _HELP.search(action):
        return None
    for companion in companions:
        if companion.role == "protagonist" or companion.current_hp <= 0:
            continue
        names = {companion.name, companion.name.split()[0]}
        if any(
            re.search(rf"\b{re.escape(name)}\b", action, re.IGNORECASE) for name in names if name
        ):
            return companion.name
    return None

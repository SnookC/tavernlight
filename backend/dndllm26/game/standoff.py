"""Twelve scenes long a bandit had his hand on his blade, glared and said “Leave while you still can”, and did nothing. Whoever
threatens for the third time names a price, and whoever threatens for the fifth time means it."""

from __future__ import annotations

from collections.abc import Sequence
import re

_WEAPON = r"(?:blade|hilt|sword|weapon|knife|knives|dagger|axe|bow|crossbow|spear|club|cudgel|mace|hammer|staff|whip)"
_THREAT = re.compile(
    rf"\b(?:hands?|grip|fingers|fists?)\b[^.!?]{{0,60}}\b{_WEAPON}s?\b|\b{_WEAPON}s?\b[^.!?]{{0,30}}\b(?:half-drawn|drawn|raised|glint\w*|at the ready)\b|"
    r"\b(?:growls?|snarls?|glares?|bar(?:s|ring) (?:your|the) way|block(?:s|ing) (?:your|the) (?:way|path)|hostil\w+|menac\w+|threaten\w*)\b",
    re.I,
)
_WARNS = re.compile(
    r"\b(?:last (?:warning|chance)|while you (?:still )?can|before (?:we|i) (?:change|decide|lose|teach|make)|teach you|back off|get out|turn back|leave (?:now|at once|this place)|"
    r"don't (?:come back|make me|push|test)|be quick about it|you'll regret|one more step|none of your business|mind your own|wast(?:e|ing) (?:your|my|our) time|move along|best (?:leave|be))\b",
    re.I,
)
_WHO = re.compile(
    r"\b([A-Z][a-z]{2,})(?:['’]s (?:\w+ )?(?:hands?|grip|eyes|glare|gaze|fingers|jaw|expression|voice|suspicion|patience|stance)|,? (?:\w+ly )?(?:growls?|snarls?|glares?|warns?|blocks|bars|steps))\b"
)
_NOT_WHO = frozenset(
    "The You Your His Her Its Their And But One With Then Now This That Nobody Somebody Everyone There Here Suddenly Another She They".split()
)
_GIVES_WAY = re.compile(
    r"\b(?:lowers?|sheath\w*|steps? aside|stands? down|backs? away|let you (?:pass|through|in)|relax\w*|nods? you through|falls?|flees?|runs?)\b",
    re.I,
)
_WALKS_OFF = re.compile(
    r"\b(?:leave|walk away|back (?:away|off|out)|go (?:back|home|away|somewhere)|head (?:back|for|to|somewhere)|retreat|flee|run|turn (?:around|back)|step back|make my way|somewhere (?:new|else))\b|^(?:i )?go to\b",
    re.I,
)
_LAST_STRAW = 5
_ENOUGH = 3


def _threatens(scene: str) -> bool:
    plain = scene.replace("’", "'")
    marks = len(_THREAT.findall(plain)) + len(_WARNS.findall(plain))
    return marks >= 2 and not _GIVES_WAY.search(re.sub(r"[\"“][^\"“”]*[\"”]", " ", plain))


def _who(scenes: Sequence[str]) -> str:
    """The one who does it most: "Jorik"."""
    count: dict[str, int] = {}
    for scene in scenes:
        for name in _WHO.findall(scene):
            if name not in _NOT_WHO:
                count[name] = count.get(name, 0) + 1
    return max(count, key=lambda one: count[one]) if count else ""


def standoff_line(action: str, scenes: Sequence[str], *, won: bool | None = None) -> str:
    """For the storyteller. `scenes` are the last ones, the newest first; `won` is how a check has gone."""
    run = 0
    for scene in scenes:
        if not _threatens(scene):
            break
        run += 1
    if run < _ENOUGH:
        return ""
    who = _who(scenes[:run]) or "whoever threatens the hero"
    nobody = "No more hands on hilts, glares or warnings from anybody: those scenes have been told."
    start = f"{who[0].upper()}{who[1:]} has been threatening for {run} scenes now, and in this scene that ends. "
    if won:
        return f"{start}The check has succeeded: {who} gives way, for good and in plain words, and the hero gets what they were after or is let through. {nobody}"
    if _WALKS_OFF.search(action):
        return f"{start}The hero leaves, and nobody follows or calls after them: the scene is the new place, and what happens there. {nobody}"
    if run >= _LAST_STRAW or won is False:
        return f"{start}{who[0].upper()}{who[1:]} has had enough and does it: draws and attacks the hero, in plain words. Stop before the blow lands. {nobody}"
    return (
        f"{start}Now {who} says what it would take: one definite thing, such as a sum in gold, a name, or a small service, and what the hero gets for it. Or somebody else settles "
        f"it here and now. {nobody}"
    )

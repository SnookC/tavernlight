"""A spell that isn't ready isn't cast. The storyteller is told so, and now and then casts it all the same:
the air shimmers, and the player thinks that they have the spell."""

from __future__ import annotations

import re
from collections.abc import Sequence

_REFUSED = re.compile(r"^(?P<who>.+?) doesn't have (?P<spell>[^.]+?) ready\. No magic comes\.$")
_CASTS = re.compile(
    r"\byou(?:r)?\b[^.!?]*\b(?:cast\w*|concentrat\w*|channel\w*|weav\w*|invok\w*|incantation|spell|magic\w*|conjur\w*|summon\w*|"
    r"chant\w*|whisper the words|speak the words)\b", re.I,
)  # fmt: skip
_AFTERWARDS = re.compile(
    r"^(?:the|your|a|an|as) (?:\w+ )?(?:spell|magic\w*|incantation|air|energy|energies|aura|glow|light|power|words?)\b",
    re.I,
)


def nothing_comes(scene: str, just_cast: Sequence[str]) -> str:
    """The scene with what really happened in place of the casting."""
    for line in just_cast:
        if not (refused := _REFUSED.match(line.strip())):
            continue
        spell = refused["spell"]
        if re.search(
            rf"\bnothing (?:comes|happens)|\b(?:don't|do not|doesn't) have {re.escape(spell)}",
            scene,
            re.I,
        ):
            continue
        sentences = re.split(r"(?<=[.!?])(?<![.!?][\"”])\s+", scene)
        instead = f"You reach for {spell}, and nothing comes: it isn't among the spells that you have ready."
        kept: list[str] = []
        said = False
        for sentence in sentences:
            spoken = re.search(r"[\"“”]", sentence)
            plain = sentence.replace("*", "")
            if not spoken and (
                spell.casefold() in plain.casefold() or (not said and _CASTS.search(plain))
            ):
                if not said:
                    kept.append(instead)
                    said = True
                continue
            if (
                said
                and len(kept)
                and kept[-1] == instead
                and not spoken
                and _AFTERWARDS.match(plain)
            ):
                continue  # "The air around you shimmers."
            kept.append(sentence)
        scene = " ".join(kept) if said else f"{instead} {scene}"
    return scene


_SAME_SHAPE = re.compile(r"The hero tries to change shape, and nothing happens: (?P<why>[^.]+)\.")
_CHANGED = re.compile(
    r"\byou(?:r)?\b[^.!?]*\b(?:transform\w*|turn(?:s|ed|ing)? into|becom\w*|shift\w*|morph\w*|shrink\w*|unfurl\w*|take (?:flight|wing|to the air|on the (?:shape|form))|"
    r"soar\w*|fly|flies|flying|flight|(?:bird|cat|wolf|beast|animal|rat|new|small|feline|avian) (?:form|shape|body|eyes)|"
    r"wings?|feathers?|beak|paws?|whiskers|claws|talons|snout|fur|tail)\b|\bfrom the air\b", re.I,
)  # fmt: skip


def nobody_changed(scene: str, just_played: str) -> str:
    """The same for a druid who wants to be a bird before there are wings in it."""
    refused = _SAME_SHAPE.search(just_played)
    if refused is None or re.search(
        r"\bnothing (?:comes|happens)|\byou (?:stay|remain)\b|\bunchanged\b", scene, re.I
    ):
        return scene
    sentences = re.split(r"(?<=[.!?])(?<![.!?][\"”])\s+", scene)
    told = [one for one in sentences if re.search(r"[\"“”]", one) or not _CHANGED.search(one)]
    if len(told) == len(sentences):
        return scene
    why = refused["why"].strip()
    return f"You reach for the shape, and nothing happens: {why}. {' '.join(told)}".strip()

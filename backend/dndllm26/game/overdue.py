"""A skeleton that has been climbing out of the same crack for eight scenes. A storyteller likes to stop right before
the danger, and then does it again, and again. What has been on its way for two scenes arrives in the third."""

from __future__ import annotations

from collections.abc import Sequence
import re

_THE_DEAD = re.compile(r"\b(?:skeletal|undead|long-dead|dead|bony) (?:hands?|fingers?|soldiers?|figures?|arms?|warriors?|guards?|garrison)\b", re.I)  # fmt: skip
_COMES = re.compile(
    r"\b(?:claw(?:s|ing)?|climb(?:s|ing)?|pull(?:s|ing)?|crawl(?:s|ing)?|emerg(?:es|ing)|ris(?:es|ing)|struggl(?:es|ing)|drag(?:s|ging)?|"
    r"push(?:es|ing)?|break(?:s|ing)?|lurch(?:es|ing)?|dig(?:s|ging)?|reach(?:es|ing)?|stir(?:s|ring)?|grip(?:s|ping)?|circl(?:es|ing)|"
    r"clos(?:es|ing) in|approach(?:es|ing)?|shuffl(?:es|ing)|loom(?:s|ing)?|hiss(?:es|ing)?|growl(?:s|ing)?|snarl(?:s|ing)?|advanc(?:es|ing)|rattl(?:es?|ing)|fix(?:es|ed)?|howl(?:s|ing)?|prowl(?:s|ing)?|stalk(?:s|ing)?|lurk(?:s|ing)?)\b",
    re.I,
)
_READY = re.compile(
    r"\b(?:confront|face (?:it|them|whatever|the)|stand (?:my|our) ground|ready (?:to|for)|brace|weapon|sword|axe|mace|bow|dagger|blade|hammer|spear|"
    r"staff|wand|fists?|shield)\b", re.I,
)  # fmt: skip
_KEEPS_AWAY = re.compile(
    r"\b(?:sneak\w*|hid(?:e|ing)|calm|sooth\w*|feed|leave|retreat|flee|run|walk away|back away|get away|away from|go (?:back|home|to)|head (?:to|for|back)|"
    r"peace\w*)\b", re.I,
)  # fmt: skip
_BUSY = re.compile(
    r"\b(?:talk|speak|ask|wait|watch|lower|sheath\w*|put (?:away|down)|help|kneel|bandag\w*)\b",
    re.I,
)


def _coming(scene: str) -> str:
    """What's on its way to the hero in this scene: "the skeleton", or ''."""
    from dndllm26.game.combat import _monster_target

    told = re.sub(r"[\"“][^\"“”]*[\"”]", " ", scene)
    for sentence in re.split(r"(?<=[.!?])\s+", told):
        if not _COMES.search(sentence):
            continue
        if _THE_DEAD.search(sentence):
            return "skeleton"
        name, _many = _monster_target(sentence)
        if name:
            return name.casefold()
    return ""


def overdue_line(action: str, scenes: Sequence[str]) -> str:
    """For the storyteller. `scenes` are the last ones, the newest first."""
    if not scenes or not (what := _coming(scenes[0])):
        return ""
    before = sum(_coming(one) == what for one in scenes[1:3])
    ready = bool(_READY.search(action)) and not _BUSY.search(action)
    if before < (1 if ready else 2) or _KEEPS_AWAY.search(action):
        return ""
    return (
        f"The {what} has been on its way for {before + 1} scenes now, and it's been promised long enough. In this scene it's here: it breaks "
        "through and attacks the hero, in plain words. No more climbing, reaching or looming, and nobody calls it off."
    )

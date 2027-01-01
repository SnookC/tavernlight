"""What a scene gets wrong, before the game puts it right. Every one of these is something that can be seen in the
words themselves, without asking another AI what it thinks."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re

from dndllm26.game.delves.told import true_to_the_room
from dndllm26.game.foes_at_large import lying_here  # noqa: F401 - what `dead` is made of, for whoever reads this
from dndllm26.game.narration import SHORTEST, _no_answer
from dndllm26.game.no_magic import nobody_changed, nothing_comes
from dndllm26.game.prompts import last_scenes, protagonist_identity_violations, protagonist_name
from dndllm26.game.spoken import addressed_rightly
from dndllm26.game.text import (
    called_rightly,
    in_its_time,
    leave_to_player,
    mostly_told_before,
    without_stock_endings,
)
from dndllm26.game.the_dead import names_of, stays_shut, up_and_about
from dndllm26.game.types import CampaignContext


@dataclass(frozen=True, slots=True)
class Scene:
    """Everything that a scene was written from, so that it can be written again, and judged again."""

    system: str
    prompt: str
    context: CampaignContext
    action: str
    style: str = "balanced"
    inside: str = ""  # what's in the chest that this move opens
    draft: str = ""
    slips: tuple[str, ...] = field(default=())


@dataclass(frozen=True, slots=True)
class Kind:
    key: str
    name: str  # for the player
    told: str  # for the storyteller, when it's asked for a lesson of its own
    lessons: tuple[str, ...]
    weight: int = 2  # how much it spoils: 3 breaks the story, 1 is a matter of style


KINDS = (
    Kind("plays_hero", "Speaks or decides for your hero", "it wrote what the hero says or decides, which is the player's to do", (
        "Stop as soon as it's the hero's turn to speak or decide. End on what somebody else says or does.",
        "Write no line of dialogue for the hero, and no decision. Only the world moves.",
        "Everybody in the scene may speak, except the hero. What the hero says stands in the player's action already.",
    ), 3),
    Kind("ending", "Ends on nothing", "the last sentence only said that the scene was over, such as “leaving you to ponder your next step”", (
        "The last sentence is something that somebody does or says, and never what it all means or what the hero is left with.",
        "Stop after the last thing that happens. Write nothing about thoughts, next steps, or what may come.",
    ), 1),
    Kind("dead_up", "Somebody dead gets up again", "somebody who was killed was up and about", (
        "Whoever has been slain stays where they fell. Nobody who's dead speaks, moves or looks at anybody.",
        "Before anybody acts in a scene, make sure that they're alive: the slain are named in the facts.",
    ), 3),
    Kind("third_person", "Calls your hero by name instead of “you”", "it told the hero's part as he, she or by name instead of as “you”", (
        "The hero is always “you”. Use the hero's name only inside what other people say.",
        "Write “you open the door”, and never the hero's name with a verb.",
    ), 2),
    Kind("again", "Tells the last scene over again", "most of the scene was the same as the scene before", (
        "Something happens in every scene that hasn't happened before, and it happens in the first two sentences.",
        "Don't describe a place or a person again that the last scene described. Go on from where it ended.",
    ), 3),
    Kind("no_answer", "Doesn't answer what was asked", "somebody was asked something, and the scene ended without an answer", (
        "Whoever is spoken to answers at once, in the first two sentences, with something that the hero didn't know.",
        "Never answer a question with a question. People say what they know, or say that they won't.",
    ), 3),
    Kind("broke_off", "Breaks off after a few words", "the scene broke off after a few words", (
        "Write the whole scene, three sentences at least, and finish the last one.",
    ), 2),
    Kind("shut", "Says that an open chest is locked", "a chest that the hero had opened was told as locked", (
        "When the facts say that something is open, it's open. The hero sees what's in it.",
    ), 3),
    Kind("wrong_hour", "Gets the hour wrong", "it was told as another time of day than it is", (
        "Look at the clock in the facts before you write of light or dark. Morning light needs a morning.",
    ), 1),
    Kind("wrong_room", "Tells of doors that aren't there", "it told of ways and doors that aren't in this room", (
        "In an old place, only the ways out that are listed exist. Don't add a door, a stair or a passage.",
    ), 2),
    Kind("false_magic", "Lets magic work that the hero hasn't got", "magic worked that the hero can't do", (
        "When the facts say that a spell or a change of shape didn't come, nothing at all is seen of it. Say so.",
    ), 3),
    Kind("wrong_name", "Calls your hero's people by the wrong name", "the hero was addressed as somebody of another people, or with the wrong sir or madam", (
        "People address the hero by what the facts say: the right people, and the right sir or madam, or by name.",
    ), 1),
    Kind("numbers", "Reads out the rules", "it wrote of dice, DCs, hit points or other numbers of the rules", (
        "Never write a number that belongs to the rules: no DC, no hit points, no dice. Tell what it looks like.",
    ), 2),
    Kind("menu", "Lists your options", "it ended by listing what the player could do, or by asking “what do you do?”", (
        "Never ask the player what they do, and never list what they could do. End on something that happens.",
    ), 1),
    Kind("stock", "Uses the same old phrases", "it used worn phrases such as “a chill runs down your spine” or “the air is thick with”", (
        "No worn phrases: no chill down the spine, no air thick with anything, no eyes that gleam. One plain detail is better.",
        "Use one detail that could only belong to this place, and leave the mood out.",
    ), 1),
)  # fmt: skip
KIND = {one.key: one for one in KINDS}

_NUMBERS = re.compile(
    r"\b\d*d(?:4|6|8|10|12|20|100)\b|\b(?:DC|AC)\s*\d+|\b\d+\s*(?:HP|hit points)\b|\b(?:skill|ability) check\b|\bsaving throw\b|\bspell slots?\b",
    re.I,
)
_MENU = re.compile(
    r"what (?:do|will|would) you (?:do|like to do)(?: next| now)?\s*\?\s*$|\byou (?:could|can|may) (?:either|choose to)\b|\bdo you [^?]{3,80}, or (?:do you )?[^?]{3,80}\?\s*$",
    re.I,
)
_STOCK = (
    r"(?:chill|shiver)s? (?:runs?|ran|down|up)[^.]{0,20}spine", r"air (?:is|hangs|grows|feels) (?:thick|heavy)", r"sense of (?:unease|foreboding|dread|urgency|purpose)",
    r"eyes (?:gleam|glint|narrow|sparkle|twinkle)", r"a mix(?:ture)? of", r"(?:send|sent|sending)s? (?:shivers|a shiver)", r"hangs? (?:heavy )?in the air",
    r"barely above a whisper", r"can't help but", r"weight of (?:the|your|his|her) (?:words|decision|moment)", r"testament to", r"dance(?:s|d)? (?:across|on) the walls",
    r"flicker(?:s|ing)? (?:in|across) (?:his|her|their) eyes", r"the (?:world|room) seems to (?:hold|pause)",
)  # fmt: skip
_STOCK_ALL = re.compile("|".join(_STOCK), re.I)
ENOUGH_STOCK = 2


def _cut(draft: str, kept: str) -> bool:
    return len(kept.split()) < len(draft.split())


def stock_phrases(text: str) -> list[str]:
    return [found.group(0) for found in _STOCK_ALL.finditer(text)]


def taken_out(key: str, scene: Scene) -> list[str]:
    """The words that the game doesn't let through, for whoever reads the report."""
    if key == "ending":
        mended = without_stock_endings(scene.draft)
    elif key == "plays_hero":
        mended = leave_to_player(without_stock_endings(scene.draft), scene.action)
    elif key == "stock":
        return stock_phrases(scene.draft)[:6]
    elif key == "dead_up":
        who = up_and_about(scene.draft, dead_of(scene.context), scene.action)
        return [f"{who} is dead"] if who else []
    else:
        return []
    was, now = scene.draft.split(), mended.split()
    return [
        " ".join(was[a:b])
        for what, a, b, _, _ in SequenceMatcher(None, was, now, autojunk=False).get_opcodes()
        if what in ("delete", "replace")
    ][:6]


def dead_of(context: CampaignContext) -> tuple[str, ...]:
    return names_of(context.world.fallen_foes, context.world.lying_here)


def slips_in(draft: str, scene: Scene) -> tuple[str, ...]:
    """The keys of everything that's wrong with this scene, each once."""
    world, action = scene.context.world, scene.action
    told = last_scenes(scene.context)
    hero = protagonist_name(scene.context)
    folk = {one.ancestry for one in scene.context.characters}
    spoken = next(
        (one.spoken_of for one in scene.context.characters if one.role == "protagonist"), ""
    )

    asked_less = _MENU.sub("", draft.strip()).strip()  # "What do you do?" is a mistake of its own
    bare = without_stock_endings(asked_less)  # and so is "leaving you to ponder your next step"

    def changed(mended: str) -> bool:
        return " ".join(mended.split()) != " ".join(draft.split())

    asked: Sequence[tuple[str, Callable[[], bool]]] = (
        ("broke_off", lambda: len(draft.split()) < SHORTEST),
        ("dead_up", lambda: bool(up_and_about(draft, dead_of(scene.context), action))),
        ("shut", lambda: bool(scene.inside) and stays_shut(draft)),
        ("no_answer", lambda: _no_answer(draft, action)),
        ("again", lambda: mostly_told_before(draft, told)),
        ("third_person", lambda: bool(hero) and bool(protagonist_identity_violations(draft, hero))),
        ("plays_hero", lambda: _cut(bare, leave_to_player(bare, action))),
        ("ending", lambda: _cut(asked_less, bare)),
        ("wrong_hour", lambda: changed(in_its_time(draft, action, world.clock))),
        ("wrong_room", lambda: changed(true_to_the_room(draft, world.delve_room))),
        ("false_magic", lambda: changed(nobody_changed(nothing_comes(draft, world.just_cast), world.just_played))),
        ("wrong_name", lambda: changed(addressed_rightly(called_rightly(draft, folk.pop() if len(folk) == 1 else ""), spoken))),
        ("numbers", lambda: bool(_NUMBERS.search(draft))),
        ("menu", lambda: bool(_MENU.search(draft.strip()))),
        ("stock", lambda: len(stock_phrases(draft)) >= ENOUGH_STOCK),
    )  # fmt: skip
    found = []
    for key, wrong in asked:
        try:
            if wrong():
                found.append(key)
        except Exception:  # a judge that stumbles has nothing to say
            continue
    return tuple(found)

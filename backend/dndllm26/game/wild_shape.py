"""Wild Shape by the 2024 rules: a druid keeps their own hit points and wits and takes on a beast's
armour and attacks, with temporary hit points on top.

A druid knows four shapes (six from level 4, eight from level 8), of beasts up to challenge 1/4, 1/2 and 1.
The Circle of the Moon reaches further (a third of their level) and is harder to hit and to hurt.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, Combatant, Turn
from dndllm26.game.beasts import BEASTS, Beast, shape_named
from dndllm26.game.edges import conditions_of
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import add_state, drop_state, sheet_of, write
from dndllm26.game.subclasses import subclass_of

SHAPE = "wild_shape"  # the state on the fighter
FORM, FORM_AC = "wild_form", "wild_ac"  # on the fighter's sheet
RUN_UP = "run_up"  # nobody has felt the charge yet
STORY = "beast"  # on the hero's sheet: the shape they have on in the story, and for how long
FLIES_FROM = 8
SPEAKS_FROM = 18  # Beast Spells


Form = Beast
FORMS = BEASTS
# What a young druid knows, before the player says otherwise (the four the rules recommend).
FIRST_SHAPES = ("wolf", "rat", "spider", "riding_horse")
THEN = {4: ("black_bear", "cat"), 8: ("brown_bear", "hawk")}


def is_moon(character: Character) -> bool:
    return subclass_of(character.resources_json) == "moon" and character.level >= 3


def reach(character: Character) -> float:
    """The highest challenge this druid can become."""
    level = character.level
    usual = 1 if level >= 8 else 0.5 if level >= 4 else 0.25
    return max(usual, level // 3) if is_moon(character) else usual


def shapes_known(level: int) -> int:
    return 8 if level >= 8 else 6 if level >= 4 else 4


def forms_for(character: Character) -> dict[str, tuple[str, str]]:
    """The beasts to choose from: {key: (name, what it's like)}. First what a druid of this level
    usually knows, and then the fiercest first."""
    if character.character_class != "Druid" or character.level < 2:
        return {}
    most = reach(character)
    can = {
        key: form for key, form in FORMS.items()
        if form.challenge <= most and (not form.flies or character.level >= FLIES_FROM)
    }  # fmt: skip
    ordered = sorted(can, key=lambda key: (-can[key].challenge, -can[key].might, can[key].name))
    strongest = [key for key in ordered if can[key].fights][:2] if is_moon(character) else []
    usual = [
        *FIRST_SHAPES,
        *(key for at, keys in THEN.items() if character.level >= at for key in keys),
    ]
    first = [key for key in dict.fromkeys([*strongest, *usual]) if key in can]
    if character.level >= FLIES_FROM and not is_moon(character):
        first.sort(key=lambda key: -can[key].challenge)  # the bear before the wolf
    return {key: (can[key].name, _about(can[key])) for key in dict.fromkeys([*first, *ordered])}


def _about(form: Beast) -> str:
    rate = {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}.get(form.challenge, f"{form.challenge:g}")
    return (
        f"Challenge {rate}. {form.moves}. In a fight: {form.text if form.fights else 'better not'}"
    )


def known_shapes(character: Character) -> list[str]:
    from dndllm26.game.path_choices import picks

    return picks(character, "wild_form")


def fighting_shapes(character: Character, most: int = 4) -> list[str]:
    """The known shapes worth taking into a fight: the favourite (the first chosen) and then the fiercest."""
    fit = [key for key in known_shapes(character) if FORMS[key].fights]
    return [*fit[:1], *sorted(fit[1:], key=lambda key: -FORMS[key].might)][:most]


def vigor_of(character: Character) -> int:
    return character.level * (3 if is_moon(character) else 1)


def shaped(item: Combatant) -> bool:
    return SHAPE in conditions_of(item)


def form_of(item: Combatant) -> Form | None:
    """The beast this fighter is right now, or None. Saves from before 1.7 only say 'wolf'."""
    if not shaped(item):
        return None
    return shape_named(str(sheet_of(item).get(FORM)))


def take_shape(hero: Combatant, character: Character, key: str, events: list[str]) -> None:
    form = FORMS[key]
    sheet = sheet_of(hero)
    sheet[FORM] = key
    sheet[FORM_AC] = max(form.ac, 13 + modifier(character, "wisdom") if is_moon(character) else 0)
    sheet[RUN_UP] = True
    write(hero, sheet)
    pool = give_vigor(hero, vigor_of(character))
    add_state(hero, SHAPE)
    article = "an" if form.name[0] in "AEIOU" else "a"
    events.append(
        f"{hero.name} becomes {article} {form.name.lower()} (AC {sheet[FORM_AC]}, "
        f"{pool} temporary HP)."
    )


def leave_shape(hero: Combatant, events: list[str]) -> None:
    from dndllm26.game.borrowed import lent, take_off

    if lent(hero):
        take_off(hero, events)
        return
    form = form_of(hero)
    if form is None:
        return
    drop_state(hero, SHAPE)
    sheet = sheet_of(hero)
    for flag in (FORM, FORM_AC, RUN_UP, STORY):
        sheet.pop(flag, None)
    write(hero, sheet)
    events.append(f"{hero.name} is back in their own shape.")


def can_cast(character: Character, spell: str) -> bool:
    """Whether a druid in beast form can cast this: the Moon's own spells, or all from level 18."""
    from dndllm26.game.spell_lists import always_ready
    from dndllm26.game.story_shapes import worn

    if held := worn(json.loads(character.resources_json or "{}")):
        return held.get("spell") == "shapechange"
    if character.level >= SPEAKS_FROM:
        return True
    return is_moon(character) and spell in always_ready(character)


# --- In the story ---------------------------------------------------------------------------------


def story_shape(character: Character | None) -> Beast | None:
    """The beast this hero is between fights, or None."""
    if character is None or f'"{STORY}"' not in (character.resources_json or ""):
        return None
    held = json.loads(character.resources_json).get(STORY)
    return shape_named(str(held.get("form"))) if isinstance(held, dict) else None


def hours(character: Character) -> int:
    return character.level // 2


def can_become(character: Character, sheet: dict[str, Any]) -> list[str]:
    from dndllm26.game.path_pools import left

    if character.character_class != "Druid" or character.level < 2 or character.current_hp <= 0:
        return []
    if sheet.get(STORY) or left(sheet, character, "shape") <= 0:
        return []
    return known_shapes(character)


def become(character: Character, sheet: dict[str, Any], key: str) -> str:
    """Wild Shape outside a fight: a use of it, and half the druid's level in hours."""
    from dndllm26.game.path_pools import left, spend

    if key not in can_become(character, sheet):
        raise ConflictError(f"{character.name} can't take that shape right now.")
    spend(sheet, character, "shape")
    many = hours(character)
    # A time of day is some four hours long.
    sheet[STORY] = {"form": key, "spans": max(1, (many + 2) // 4)}
    form = FORMS[key]
    article = "an" if form.name[0] in "AEIOU" else "a"
    uses = left(sheet, character, "shape")
    return (
        f"{character.name} becomes {article} {form.name.lower()} (Wild Shape, for up to {many} "
        f"hour{'s' if many != 1 else ''}; {uses} use{'s' if uses != 1 else ''} left)."
    )


def unshape(character: Character, sheet: dict[str, Any]) -> str:
    from dndllm26.game.story_shapes import slips_off, worn

    held = worn(sheet)
    if not sheet.pop(STORY, None):
        raise ConflictError(f"{character.name} is in their own shape already.")
    if held:
        slips_off(character, sheet, held)
    return f"{character.name} is back in their own shape."


def time_passes(session: Session, campaign_id: int) -> None:
    """Another time of day: a shape lasts half the druid's level in hours. No commit."""
    for druid in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all():
        if story_shape(druid) is None:
            continue
        sheet = json.loads(druid.resources_json)
        sheet[STORY]["spans"] = int(sheet[STORY].get("spans", 1)) - 1
        if sheet[STORY]["spans"] <= 0:
            if sheet.pop(STORY).get("by"):
                sheet.pop("temp_hp", None)
            session.add(Turn(campaign_id=campaign_id, speaker="System",
                             content=f"The hours are up: {druid.name} is back in their own shape."))  # fmt: skip
        druid.resources_json = json.dumps(sheet)
        session.add(druid)


def fights_as(fighters: Sequence[Combatant], find: Callable[[int], Character | None]) -> list[str]:
    """Whoever was a beast already when the fight began still is."""
    said: list[str] = []
    for item in fighters:
        druid = find(item.character_id) if item.character_id and item.side == "party" else None
        held = sheet_of(item).get(STORY)
        if druid is None or not isinstance(held, dict) or shaped(item):
            continue
        if held.get("by"):
            from dndllm26.game.borrowed import FROM_PARENT, put_on

            caster = next((one for one in fighters if one.character_id == held["by"]), item)
            put_on(item, str(held["form"]), FROM_PARENT[str(held["spell"])], caster)
            form = shape_named(str(held["form"]))
            said.append(
                f"{item.name} is {'an' if form.name[0] in 'AEIOU' else 'a'} {form.name.lower()}."
            )
            continue
        if held.get("form") not in FORMS:
            continue
        take_shape(item, druid, str(held["form"]), said)
        said[-1] = said[-1].replace(" becomes ", " is ", 1)
    return said


def shape_line(character: Character) -> str:
    """For the GM: what the hero is just now, and what that means."""
    from dndllm26.game.story_shapes import lent_line, worn

    form = story_shape(character)
    if form is None:
        return ""
    if held := worn(json.loads(character.resources_json)):
        return lent_line(character, held)
    hands = (
        ""
        if form.name in {"Ape", "Giant Ape", "Baboon"}
        else " It has no hands: no weapons, no tools, no writing."
    )
    water = " Out of the water it can hardly move." if form.wet else ""
    return (
        f"{character.name} IS {'AN' if form.name[0] in 'AEIOU' else 'A'} {form.name.upper()} right now (Wild Shape), and "
        f"looks it to everybody. {form.moves}.{hands}{water} What such an animal does by nature (climb, fly, squeeze "
        "through, go unnoticed among its kind) simply works. Its mind and voice are the hero's own: it can speak, and "
        "people are startled when it does. It can't cast spells. Clothes and gear are part of the shape."
    )


_BECOMES = re.compile(
    r"\b(?:i|we)\b(?:'ll| will)? (?:\w+ ){0,4}?(?:turn|change|shift|shape-?shift|transform|morph|melt|wild ?shape)(?: myself| back)?(?: again)? "
    r"(?:into|to(?= an? )) (?:an? |the (?:shape|form) of (?:an? )?|my )?(?P<what>[a-z][a-z' -]{1,40})|"
    r"\b(?:i|we)\b(?:'ll| will)? (?:\w+ ){0,3}?(?:become(?= an? )|take (?:on )?the (?:shape|form) of|assume the (?:shape|form) of|wild ?shape:?) (?:an? )?"
    r"(?P<other>[a-z][a-z' -]{1,40})|\b(?:use )?wild ?shape:? (?:to become |into |as )?(?:an? )?(?P<third>[a-z][a-z' -]{1,40})", re.I,
)  # fmt: skip
_BY_A_SPELL = re.compile(r"\b(?:poly-?morph|shape-?change|animal shapes)", re.I)
_BACK = re.compile(
    r"\b(?:turn|change|shift|transform|morph|melt)\w* back\b|\b(?:in|to|into|take|resume) my own (?:shape|form|body|self|skin)\b|"
    r"\bbecome myself\b|\b(?:drop|leave|shed|end) (?:the|my|this) (?:shape|form|wild ?shape|fur|feathers|beast)\b", re.I,
)  # fmt: skip
# What people say, and which beast they mean.
_ALSO_CALLED = {
    "mouse": "rat", "squirrel": "weasel", "ferret": "weasel", "stoat": "weasel", "otter": "weasel", "horse": "riding_horse",
    "stallion": "riding_horse", "mare": "riding_horse", "bird": "raven", "crow": "raven", "magpie": "raven", "sparrow": "raven",
    "pigeon": "raven", "falcon": "hawk", "kitten": "cat", "dog": "mastiff", "hound": "mastiff", "bear": "brown_bear",
    "grizzly": "brown_bear", "snake": "venomous_snake", "viper": "venomous_snake", "toad": "frog", "monkey": "baboon",
    "gorilla": "ape", "leopard": "panther", "jaguar": "panther", "big cat": "panther", "stag": "elk", "doe": "deer",
    "donkey": "mule", "shark": "reef_shark", "fish": "piranha", "orca": "killer_whale", "whale": "killer_whale",
    "octopus": "giant_octopus", "turtle": "archelon", "sea turtle": "archelon", "rhino": "rhinoceros", "hippo": "hippopotamus",
    "t rex": "tyrannosaurus_rex", "t-rex": "tyrannosaurus_rex", "tyrannosaurus": "tyrannosaurus_rex", "tarantula": "giant_wolf_spider",
    "gecko": "lizard", "bug": "spider", "insect": "spider", "wasp": "giant_wasp", "boa": "constrictor_snake",
    "python": "constrictor_snake", "sabre-toothed tiger": "sabre_tooth", "saber-toothed tiger": "sabre_tooth", "pig": "boar",
}  # fmt: skip


# Animals by name, and something else by the 2024 rules: no spell or druid makes one of anybody.
NO_BEASTS = {
    "giant eagle": "a celestial", "giant owl": "a celestial", "giant elk": "a celestial", "giant vulture": "a monstrosity",
    "winter wolf": "a monstrosity", "worg": "a fey", "blink dog": "a fey", "pegasus": "a celestial",
    "unicorn": "a celestial", "griffon": "a monstrosity", "hippogriff": "a monstrosity", "owlbear": "a monstrosity",
    "dragon": "", "wyvern": "a dragon",
}  # fmt: skip


def no_beast(words: str) -> str:
    """ "a giant eagle is a celestial, and no beast", when that is what somebody wants to be."""
    said = " ".join(re.findall(r"[a-z'-]+", words.casefold()))[:40]
    for name, kind in NO_BEASTS.items():
        if re.match(rf"(?:(?:an?|the|my|huge|great|big|mighty|small|young|old) )*{name}\b", said):
            what = f"{'an' if name[0] in 'aeiou' else 'a'} {name} is"
            return f"{what} {kind}, and no beast" if kind else f"{what} no beast"
    return ""


def _which(words: str) -> str:
    """The beast that some words begin with: "a small grey rat and slip under the door"."""
    said = " ".join(re.findall(r"[a-z'-]+", words.casefold()))
    names = {form.name.casefold(): key for key, form in FORMS.items()} | _ALSO_CALLED
    found = [
        (at, -len(name), key) for name, key in names.items()
        if (hit := re.search(rf"\b{re.escape(name)}\b", said)) and (at := hit.start()) < 22
    ]  # fmt: skip
    return min(found)[2] if found else ""


# "I turn into a bird": not any beast of the book, and still it's plain what's meant.
_A_KIND = re.compile(
    r"^(?:(?:an?|the|some|little|small|big|tiny|huge|great|white|black) )*(?P<kind>birds?|fish|something (?:with wings|that (?:flies|can fly|swims)))\b",
    re.I,
)


def _some_such(druid: Character, words: str) -> tuple[str, str]:
    """(the shape that fits a mere "bird" or "fish", or why there's none)."""
    found = _A_KIND.match(words.strip())
    if found is None:
        return "", ""
    known = known_shapes(druid)
    names = ", ".join(FORMS[one].name.lower() for one in known)
    if re.search(r"bird|wings|fl(?:y|ies)", found["kind"], re.I):
        if druid.level < FLIES_FROM:
            return (
                "",
                f"beasts with wings come at level {FLIES_FROM}. The shapes they know: {names}.",
            )
        fits = next((one for one in known if FORMS[one].flies), "")
    else:
        fits = next((one for one in known if FORMS[one].swims), "")
    return (
        fits,
        ""
        if fits
        else f"they know no such shape. The shapes they know: {names} (changed on the Party sheet).",
    )


def _stays_as_they_are(session: Session, campaign_id: int, druid: Character, why: str) -> str:
    """For the player in so many words, and for the GM. No commit."""
    shown = why.replace("The shapes they know", "Known shapes").rstrip(".")
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{druid.name} stays in their own shape: {shown}.",
        )
    )
    session.flush()
    return f"The hero tries to change shape, and nothing happens: {why} Tell it as it is; they stay as they are."


def shape_in_words(session: Session, campaign_id: int, action: str) -> str:
    """ "I turn into a rat and slip under the door." Returns what the GM should know. No commit."""
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    druid = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if druid is None or "?" in said[-2:]:
        return ""
    sheet, line = json.loads(druid.resources_json or "{}"), ""
    if sheet.get(STORY) and _BACK.search(said):
        line = unshape(druid, sheet)
    changes = (
        druid.character_class == "Druid"
        and druid.level >= 2
        and not (sheet.get(STORY) or {}).get("by")
    )
    found = _BECOMES.search(said) if changes and not _BY_A_SPELL.search(said) else None
    if found and (why := no_beast(found["what"] or found["other"] or found["third"] or "")):
        return _stays_as_they_are(session, campaign_id, druid, f"{why}.")
    wants = (found["what"] or found["other"] or found["third"] or "") if found else ""
    key = _which(wants)
    if found and not key:
        key, why = _some_such(druid, wants)
        if why:
            return _stays_as_they_are(session, campaign_id, druid, why)
    if key:
        if sheet.get(STORY) and sheet[STORY]["form"] == key:
            return ""
        no = _why_not(druid, sheet, key)
        if no:
            return _stays_as_they_are(session, campaign_id, druid, no)
        if sheet.get(STORY):
            unshape(druid, sheet)
        line = become(druid, sheet, key)
    if not line:
        return ""
    druid.resources_json = json.dumps(sheet)
    session.add(druid)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    return f"{line} It has happened, with no test: one sentence for the change, and then what comes of it."


def _why_not(druid: Character, sheet: dict[str, Any], key: str) -> str:
    from dndllm26.game.path_pools import left

    form = FORMS[key]
    known = known_shapes(druid)
    if key not in known:
        names = ", ".join(FORMS[one].name.lower() for one in known)
        if key not in forms_for(druid):
            why = (
                "beasts with wings come at level 8"
                if form.flies and druid.level < FLIES_FROM
                else "that beast is too much for them yet"
            )
            return f"{why}. The shapes they know: {names}."
        return f"they haven't learned the shape of a {form.name.lower()}. The shapes they know: {names} (changed on the Party sheet)."
    if left(sheet, druid, "shape") <= 0:
        return "no use of Wild Shape is left until they rest."
    return ""


def body_bonus(character: Character, ability: str) -> int | None:
    """In a beast's shape its Strength, Dexterity and Constitution count, and not the druid's."""
    form = story_shape(character)
    at = {"strength": 0, "dexterity": 1, "constitution": 2}.get(ability)
    return None if form is None or at is None else (form.scores[at] - 10) // 2

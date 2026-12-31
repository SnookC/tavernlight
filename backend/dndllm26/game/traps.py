"""The traps of the 2024 book (Gameplay Toolbox): what sets them off, the save, and the damage, harder as
the party's level grows. The GM's story decides where one lies; here the book decides what it does."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula

SPRUNG = "needle_sprung"
ONE_CHEST_IN = 4  # one locked chest in four has a needle in its lock
TRAP_DICE: RandomSource | None = None  # tests swap in fixed dice


@dataclass(frozen=True)
class Trap:
    name: str
    words: str
    ability: str  # "" for a pit: there is no save, only the fall
    dcs: tuple[int, int, int, int]
    dice: tuple[tuple[tuple[str, str], ...], ...]  # for each band of levels: (dice, kind)
    half: bool = False  # a save made still means half
    states: tuple[str, ...] = ()
    find: int = 15  # the DC to notice it
    safe: str = ""  # "leaps clear of the darts"
    falls: bool = False


def _bands(kind: str, *dice: str) -> tuple[tuple[tuple[str, str], ...], ...]:
    return tuple(((one, kind),) for one in dice)


TRAPS = (
    Trap("poisoned needle", r"\b(?:poison\w*|hidden|trapped|tiny|sprung) needles?\b|\bneedle(?:[- ]trap| in the lock)\b",
         "constitution", (11, 13, 15, 17), _bands("poison", "1d10", "2d10", "4d10", "10d10"), half=True,
         states=("poisoned",)),
    Trap("poisoned darts", r"\bpoison(?:ed)?[- ]darts?\b|\bdart(?:s)?[- ]trap\b|\bdarts?\b[^.]{0,30}\b(?:wall|tubes?|plate|holes?)\b",
         "dexterity", (13, 13, 13, 13), _bands("poison", "1d6", "2d6", "4d6", "7d6"),
         safe="twists out of the darts' way"),
    Trap("spiked pit", r"\bspik\w*[- ](?:\w+ )?pit\b|\bpit\b[^.]{0,25}\b(?:spikes?|stakes?)\b", "", (0, 0, 0, 0),
         ((("1d6", "bludgeoning"), ("2d8", "piercing")), (("3d6", "bludgeoning"), ("3d8", "piercing")),
          (("6d6", "bludgeoning"), ("8d8", "piercing")), (("12d6", "bludgeoning"), ("13d8", "piercing"))), falls=True),
    Trap("hidden pit", r"\b(?:hidden|covered|concealed|trap\w*|open) pit\b|\bpit[- ]trap\b|\btrap ?door\b[^.]{0,25}\b(?:pit|opens?|gives?|swings?)\b",
         "", (0, 0, 0, 0), _bands("bludgeoning", "1d6", "3d6", "6d6", "12d6"), falls=True),
    Trap("collapsing roof",
         r"\b(?:collaps\w*|falling|fallen|crashing|caved?[- ]?in)\b[^.]{0,25}\b(?:roof|ceiling)\b|"
         r"\b(?:roof|ceiling)\b[^.]{0,25}\b(?:collaps\w*|falls?|fell|caves?|comes? down|gives? way)\b|\bcave-?in\b",
         "dexterity", (13, 15, 17, 19), _bands("bludgeoning", "2d10", "4d10", "10d10", "18d10"), half=True, find=11),
    Trap("fire-casting statue",
         r"\bstatue\b[^.]{0,30}\b(?:fire|flames?)\b|\b(?:fire|flames?|flame[- ]jet)\b[^.]{0,30}\b(?:statue|trap|gargoyle)\b|"
         r"\b(?:fire|flame)[- ](?:jet|trap|glyph)\b",
         "dexterity", (15, 15, 15, 15), _bands("fire", "2d10", "4d10", "10d10", "18d10"), half=True, find=10),
    # Written for levels 11 and up. Lower down the stone is a smaller one: the falling roof's dice.
    Trap("rolling stone", r"\brolling (?:stone|boulder|orb|rock|ball)\b|\bboulder\b[^.]{0,20}\broll\w*\b|\b(?:giant|huge|great) boulder\b",
         "dexterity", (15, 15, 15, 15), _bands("bludgeoning", "2d10", "4d10", "10d10", "10d10"), states=("prone",),
         safe="throws themselves out of the stone's path"),
    Trap("falling net", r"\b(?:falling|weighted|dropping|trap) net\b|\bnet[- ]trap\b|\bnet\b[^.]{0,20}\b(?:falls?|fell|drops?)\b",
         "dexterity", (10, 12, 14, 16), ((), (), (), ()), states=("restrained",), find=11,
         safe="rolls out from under the net"),
)  # fmt: skip
_SHOT = re.compile(
    r"\b(?:blowguns?|blowpipes?|shot by|thrown by|fishing|nets? a|in his net)\b", re.I
)


def band(level: int) -> int:
    return 0 if level < 5 else 1 if level < 11 else 2 if level < 17 else 3


def trap_in(cause: str) -> Trap | None:
    """The trap of the book that these words tell of."""
    if _SHOT.search(cause or ""):
        return None
    return next((one for one in TRAPS if re.search(one.words, cause or "", re.I)), None)


@dataclass(frozen=True)
class Sprung:
    amount: int
    detail: str
    states: tuple[str, ...] = ()
    dodged: str = ""


def _evades(character: Character) -> bool:
    from dndllm26.game.saves import EVASION_CLASSES, EVASION_LEVEL

    return character.character_class in EVASION_CLASSES and character.level >= EVASION_LEVEL


def spring(
    trap: Trap,
    character: Character,
    party: Sequence[Character],
    dice: RandomSource | None = None,
    *,
    made: bool | None = None,
) -> Sprung:
    """The trap goes off under this hero. `made`: the save that the player has rolled already."""
    from dndllm26.game.saves import story_save

    at = band(max((member.level for member in party), default=character.level))
    said = ""
    if trap.ability and made is None:
        total, said = story_save(character, party, trap.ability, trap.name, dice)
        made = total >= trap.dcs[at]
        said = f"{trap.ability.capitalize()} save {total} against DC {trap.dcs[at]}{said}"
    made = bool(made) and bool(trap.ability)
    evades = trap.ability == "dexterity" and trap.half and _evades(character)
    if made and (not trap.half or evades):
        how = trap.safe or ("slips through it unhurt" if evades else "is quick enough")
        return Sprung(0, "", (), f"{character.name} {how}{f' ({said})' if said else ''}.")
    total, parts = 0, []
    darts = roll_formula("1d3", random_source=dice).total if trap.name == "poisoned darts" else 1
    for formula, kind in trap.dice[at]:
        rolled = sum(roll_formula(formula, random_source=dice).total for _dart in range(darts))
        lost = _tempered(character, kind, rolled)
        total += lost
        shown = f"{darts} darts, {formula} each" if darts > 1 else formula
        parts.append(f"{shown} {kind}" + (", halved" if lost < rolled else ""))
    if made or evades:
        total //= 2
        parts.append("half with the save" if made else "half: Evasion")
    detail = "; ".join([*([said] if said else []), *([" + ".join(parts)] if parts else [])])
    return Sprung(total, f" ({detail})" if detail else "", () if made else trap.states)


def _tempered(character: Character, kind: str, amount: int) -> int:
    """Past what the hero was born with and what they wear."""
    from dndllm26.game.ancestry import resisted_element
    from dndllm26.game.magic_items import immune, resisted

    if kind in immune(character):
        return 0
    return (
        amount // 2 if kind in resisted(character) or resisted_element(character, kind) else amount
    )


# --- Finding one, and making it safe ---------------------------------------------------------------
_LOOKS = re.compile(
    r"\b(?:check|look|search|examin|inspect|feel|test|prob|scan|stud)\w*\b[^.!?]{0,60}"
    r"\b(?:traps?|needles?|(?:trip ?)?wires?|pressure plates?|glyphs?)\b", re.I,
)  # fmt: skip
_DISARMS = re.compile(
    r"\b(?:disarm|defus|disabl)\w*\b|\b(?:jam|wedge|plug|block|cut|snip|deface|scratch|unhook)\w*\b[^.!?]{0,40}"
    r"\b(?:traps?|needles?|wires?|plates?|glyphs?|holes?|mechanism|lid)\b", re.I,
)  # fmt: skip


def book_check(action: str, told: str) -> dict[str, object]:
    """What the book asks of somebody who looks for a trap, or who takes one apart: the skill and the DC."""
    trap = trap_in(action) or trap_in(told)
    if _DISARMS.search(action):
        return {"ability": "Dexterity", "skill": "Sleight of Hand", "dc": 15}
    if _LOOKS.search(action):
        pit = trap is not None and (trap.falls or trap.name == "rolling stone")
        return {
            "ability": "Intelligence" if pit else "Wisdom",
            "skill": "Investigation" if pit else "Perception",
            "dc": trap.find if trap else 15,
        }
    return {}


def book_save(told: str, level: int) -> dict[str, object]:
    """The save that a trap of the book asks for."""
    trap = trap_in(told)
    if trap is None or not trap.ability:
        return {}
    return {"ability": trap.ability.capitalize(), "dc": trap.dcs[band(level)]}


# --- The needle in the lock ------------------------------------------------------------------------
_LOCKED = re.compile(r"\b(?:chests?|coffers?|strong ?box\w*|lock ?box\w*|caskets?|trunks?)\b", re.I)
_LIFTS = re.compile(r"\b(?:open|unlock|pry|prise|force|smash|loot|empty)\w*\b", re.I)
_BY_MAGIC = re.compile(
    r"\b(?:knock|mage hand|from (?:a|afar|a distance)|with (?:the|its) (?:own |proper )?key)\b",
    re.I,
)


def in_the_lock(campaign_id: int, place: str, finds: int) -> bool:
    """Is there a needle in this chest's lock? The same answer every time it's asked."""
    return random.Random(f"{campaign_id}:{place}:{finds}:needle").randrange(ONE_CHEST_IN) == 0


def _checked(session: Session, campaign_id: int) -> bool:
    """Has the hero looked for traps here just now, and found what there was?"""
    turns = list(session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id).order_by(col(Turn.id).desc()).limit(14)
    ))[::-1]  # fmt: skip
    asked = False
    for turn in turns:
        if turn.speaker == "Player":
            asked = bool(_LOOKS.search(turn.content) or _DISARMS.search(turn.content))
        elif turn.speaker == "Roll" and asked and ": success" in turn.content:
            return True
    return False


def needle(session: Session, campaign_id: int, action: str, place: str, finds: int) -> str:
    """The chest is being opened: if there's a needle in the lock and nobody looked, it finds a hand.
    Returns the line for the story. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.harm import hurt

    if not _LOCKED.search(action) or not in_the_lock(campaign_id, place, finds):
        return ""
    if _LOOKS.search(action) or _DISARMS.search(action) or _BY_MAGIC.search(action):
        return ""
    where = f"{place}:{finds}"
    if any(
        json.loads(one).get("where") == where
        for one in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == SPRUNG
            )
        )
    ):
        return ""
    party = list(session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ))  # fmt: skip
    hero = next((one for one in party if one.role == "protagonist" and one.current_hp > 0), None)
    if hero is None:
        return ""
    add_event(session, campaign_id, SPRUNG, {"where": where})
    if _checked(session, campaign_id):
        return "The poisoned needle that was found in the lock springs out and hits nothing."
    return hurt(session, campaign_id, hero, party, TRAPS[0], TRAP_DICE)


def looks_for_one(action: str) -> bool:
    """The hero looks a chest over for traps, and doesn't open it yet."""
    return bool(_LOOKS.search(action) and _LOCKED.search(action) and not _LIFTS.search(action))


def lies_in_wait(campaign_id: int, place: str, finds: int) -> str:
    """For the GM, when the hero looks for traps on a chest: what there is to find."""
    if in_the_lock(campaign_id, place, finds):
        return (
            "The chest has one trap: a poisoned needle in the lock. If the check succeeds the hero finds it (and "
            "can pull it out and open the lid safely); if it fails, they find nothing and aren't told of it."
        )
    return "The chest has no trap at all: whatever the check, the hero finds none."

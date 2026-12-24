"""Anything else in a fight: sand in the eyes, a rope around the legs, a leg of mutton, a good word.

The referee model reads what the player writes and says what kind of thing it is, which skill it
takes, how hard it is and what it would do. The game rolls, and the game decides what comes of it.
Talking foes out of a fight is the 2024 Influence action: DC 15 or the foe's wits, and with
disadvantage, since they are hostile, unless they are offered something or the fight has turned.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError, ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import (
    ActionRequest,
    Campaign,
    Character,
    Combatant,
    Encounter,
    Turn,
    WorldState,
)
from dndllm26.game.bosses import legendary_resistance
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.monsters import kind_of
from dndllm26.game.schemas import StuntOutput
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.spell_states import (
    MINDLESS,
    add_state,
    hold,
    immune_to_state,
    key_of,
    sheet_of,
    write,
)

logger = logging.getLogger(__name__)

IMPROVISE = "improvise"
MAX_WORDS = 300
DIFFICULTY = {"easy": 10, "medium": 15, "hard": 20}
AGAIN = 5  # the same trick on the same foe is harder every time
TALKED = "heard_out"  # they've listened once; the rules give a day before the next try
# By the level of whoever thought of it: what a falling chandelier or a kicked brazier does.
HURTS = ((17, "10d10"), (11, "4d10"), (5, "2d10"), (1, "1d10"))
EFFECTS = (
    "hurt", "prone", "blinded", "restrained", "frightened", "busy", "opening", "cover", "none",
)  # fmt: skip
_SAVES = {"blinded": "constitution", "restrained": "strength", "frightened": "wisdom"}
# The dead that only follow: nobody is home to talk to.
_NOBODY_HOME = re.compile(
    r"zombie|skeleton|shadow|crawling|swarm|ooze|jelly|mimic|animated|golem", re.I
)
_SHARP = re.compile(
    r"lich|archmage|mind_flayer|devil|balor|solar|sphinx|rakshasa|oni|vampire", re.I
)
_CLEVER = re.compile(r"mage|dragon|demon|priest|hag|naga|spy|assassin|noble", re.I)
_TALK = re.compile(
    r"\b(?:tell|say|shout|yell|call|ask|beg|plead|persuade|convince|threaten|warn|bargain|offer|bribe|"
    r"lie|bluff|trick (?:him|her|it|them) into|calm|soothe|reason|negotiate|surrender|truce|peace|promise|feed)\b|[\"“]",
    re.I,
)  # fmt: skip
# What hurts, whatever the model calls it: it likes to see people fall over instead.
_HEAVY = re.compile(
    r"\b(?:chandelier|boil\w*|scald\w*|hot \w+|burn\w*|on fire|flames?|brazier|cauldron|smash\w*|boulders?|rocks? (?:down|on)|"
    r"collapse|cave-?in|anvil|spikes?|shove (?:him|her|it|them) into the fire|(?:drop|topple|tip|push|roll) (?:the|a|an) "
    r"[\w ]{2,30} (?:on|onto|over|down on))\b", re.I,
)  # fmt: skip
_GENTLY = re.compile(r"\b(?:scare|frighten|distract|blind|eyes|myself|cover|hide)\b", re.I)
_SUM = re.compile(r"\b(\d[\d,]*)\s*(gp|gold|sp|silver|cp|copper|pp|platinum)\b", re.I)


@dataclass(frozen=True)
class Stunt:
    """What the referee made of the player's words, ready for the dice."""

    words: str
    does: str  # talk, trick, attack, run
    skill: str
    ability: str
    dc: int
    effect: str = "none"
    target_id: int | None = None
    offers: bool = False
    gives: str = ""

    def as_context(self) -> dict[str, Any]:
        return asdict(self)


def _standing(session: Session, encounter_id: int) -> list[Combatant]:
    return [
        one
        for one in session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter_id, Combatant.side == "enemy"
            )
        ).all()
        if not one.defeated
    ]


def stunt_prompt(
    session: Session, campaign_id: int, encounter_id: int, words: str
) -> tuple[str, str]:
    campaign = session.get(Campaign, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    hero = _hero(session, campaign_id)
    scene = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
    ).first()
    foes = "; ".join(
        f"{one.name} ({_shape(one)}, {'up close' if one.lane == 'front' else 'at a distance'})"
        for one in _standing(session, encounter_id)
    )
    pack = ", ".join(str(one) for one in json.loads(hero.inventory_json or "[]"))[:500]
    system = (
        "You are the referee of a fight in a tabletop roleplaying game, and you judge what the "
        "player tries. Return only data matching the supplied JSON schema, on one line."
    )
    user = f"""
{hero.name}, a level {hero.level} {hero.ancestry} {hero.character_class}, fights: {foes}.
Where: {state.current_location if state else "somewhere"}. Tone: {campaign.tone if campaign else "plain"}.
The scene: {(scene or "")[-600:]}
{hero.name} carries: {pack or "nothing"}.

The player writes: "{words}"

does: "talk" when they speak to the foes, or offer them something, to change their minds; "attack" when it
is only a blow or a shot with their own weapon; "run" when they only want to get away; "impossible" when
nobody like {hero.name} could do it, they use a thing they don't have, or it decides the fight by itself
("I kill it with a look"); "trick" for everything else done with hands, feet, a thing they carry or
something in the place.
at: the name of the foe it is aimed at, or "all".
skill: the one skill it takes: {", ".join(SKILL_ABILITIES)}.
difficulty: for somebody trained: "easy", "medium" or "hard".
effect: what it does to that foe if it works. "hurt": something heavy, hot or sharp hits it, such as a
falling chandelier, a smashed lamp or burning webs. "prone": it is knocked off its feet. "blinded": it can't
see, with sand or a hood over its eyes. "restrained": it is caught, tangled or stuck. "frightened": it is
scared. "busy": it loses its next turn, shut out, falling into water or with its hands full. "cover":
{hero.name} is harder to hit. "opening": {hero.name} gets a better chance to hit it, when nothing else
here fits. For talk: "none".
offers: true when they offer something this foe would really want, such as food for a hungry beast or good
money for a hired blade.
gives: the thing or the sum they give away for it, or "".
""".strip()
    return system, user


def question(
    session: Session, campaign_id: int, encounter_id: int, key: str, words: str
) -> tuple[str, str] | None:
    """What to ask the referee, once it's clear that there is a fight and a turn to try it in."""
    from dndllm26.game.combat import encounter_detail

    if session.exec(
        select(ActionRequest.id).where(
            ActionRequest.campaign_id == campaign_id, ActionRequest.idempotency_key == key
        )
    ).first():
        return None
    if len(re.findall(r"[^\W\d_]{2,}", words)) < 1:
        raise ValidationError("Say what you try, in a few words.")
    detail = encounter_detail(session, campaign_id)
    if not detail or detail["id"] != encounter_id or detail["status"] != "active":
        raise NotFoundError("Active encounter not found.")
    if IMPROVISE not in {str(one["id"]) for one in detail["legal_actions"]}:
        raise ConflictError("There's no action left for that this turn.")
    return stunt_prompt(session, campaign_id, encounter_id, words)


def _shape(foe: Combatant) -> str:
    left = foe.current_hp / max(1, foe.max_hp)
    return "unhurt" if left >= 1 else "hurt" if left > 0.5 else "badly hurt"


def _hero(session: Session, campaign_id: int) -> Character:
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None:
        raise ConflictError("There is no hero in this fight.")
    return hero


def guess(words: str) -> StuntOutput:
    """When the model has nothing to say: talk is talk, and the rest gets the hero an opening."""
    if _TALK.search(words):
        return StuntOutput(does="talk", skill="Persuasion", offers=bool(_SUM.search(words)))
    return StuntOutput(does="trick", skill="Acrobatics", difficulty="medium", effect="opening")


async def judge(models: Any, system: str, user: str, words: str) -> StuntOutput:
    try:
        return await models.chat_structured(
            system, user, StuntOutput, model=models.utility_model, temperature=0.0, num_predict=140
        )
    except AppError as error:
        logger.info("The referee had no answer to a stunt: %s", error)
        return guess(words)


def _wits(foe: Combatant) -> int:
    key = key_of(foe)
    return 20 if _SHARP.search(key) else 17 if _CLEVER.search(key) else 15


def _deaf(foe: Combatant) -> bool:
    key = key_of(foe)
    return kind_of(key) in MINDLESS or bool(_NOBODY_HOME.search(key))


def rule(
    session: Session,
    campaign_id: int,
    encounter_id: int,
    words: str,
    found: StuntOutput,
    chosen: int | None = None,
) -> Stunt:
    """The referee's answer, held to the rules. Raises before anything is spent when it can't be."""

    hero, foes = _hero(session, campaign_id), _standing(session, encounter_id)
    if not foes:
        raise ConflictError("There's nobody left to try it on.")
    if found.does == "impossible":
        raise ValidationError(
            f"That's more than {hero.name} can do. Try something they could really pull off, with "
            "what they carry or what's in the place."
        )
    named = found.at.casefold().strip()
    foe = next((one for one in foes if one.name.casefold() == named), None) or next(
        (one for one in foes if named and named in one.name.casefold()),
        next((one for one in foes if one.id == chosen), None)
        or next((one for one in foes if one.lane == "front"), foes[0]),
    )
    if found.does in {"attack", "run"}:
        return Stunt(words, found.does, "", "", 1, target_id=foe.id)
    # Meat thrown to the wolves is an offer, whatever the hands did.
    if found.does == "talk" or (found.offers and found.gives.strip()):
        return _talk(hero, foes, words, found)
    skill = found.skill if found.skill in SKILL_ABILITIES else "Acrobatics"
    effect = found.effect if found.effect in EFFECTS and found.effect != "none" else "opening"
    if effect in {"prone", "restrained", "opening"} and _HEAVY.search(words):
        effect = effect if _GENTLY.search(words) else "hurt"
    if effect == "prone" and _too_big(foe):
        effect = "opening"
    if effect in {"frightened", "blinded"} and immune_to_state(foe, effect):
        raise ValidationError(f"{foe.name} has no mind to frighten. Try something else.")
    if effect in conditions_of(foe):
        raise ValidationError(f"{foe.name} is {effect} already. Try something else.")
    tried = int((sheet_of(foe).get("tricked") or {}).get(effect, 0))
    dc = min(30, DIFFICULTY.get(found.difficulty, 15) + AGAIN * tried)
    return Stunt(words, "trick", skill, SKILL_ABILITIES[skill], dc, effect, foe.id)


def _too_big(foe: Combatant) -> bool:
    from dndllm26.game.combat import shove_dc

    return shove_dc(foe) is None


def _talk(hero: Character, foes: Sequence[Combatant], words: str, found: StuntOutput) -> Stunt:
    who = foes[0].name if len(foes) == 1 else "They"
    if any(sheet_of(one).get(TALKED) for one in foes):
        raise ValidationError(f"{who} heard you out once and won't listen again today.")
    if all(_deaf(one) for one in foes):
        raise ValidationError(f"{who} can't be reasoned with. Try something else.")
    beasts = all(kind_of(key_of(one)) == "beast" for one in foes)
    skill = found.skill if found.skill in {
        "Persuasion", "Deception", "Intimidation", "Performance", "Animal Handling",
    } else "Persuasion"  # fmt: skip
    if beasts:
        skill = "Animal Handling"
    elif found.offers and skill == "Deception":
        skill = "Persuasion"  # an offer meant is no lie
    gives = " ".join(found.gives.split())[:80] if found.offers else ""
    if gives:
        gives = _in_pack(hero, gives, words)
    return Stunt(
        words, "talk", skill, SKILL_ABILITIES[skill], max(_wits(one) for one in foes),
        offers=found.offers, gives=gives,
    )  # fmt: skip


def _in_pack(hero: Character, gives: str, words: str) -> str:
    """What is given away, if it is the hero's to give: "50 gp", or a thing by its name in the pack."""
    from dndllm26.game.inventory import COIN_VALUES, parse_entry
    from dndllm26.game.market import purse_copper

    if paid := _SUM.search(gives) or _SUM.search(words):
        coin = {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}[paid[2][0].casefold()]
        amount = int(paid[1].replace(",", ""))
        if amount * COIN_VALUES.get(coin, 100) > purse_copper(hero):
            raise ValidationError(f"{hero.name} doesn't have {amount} {coin} to offer.")
        return f"{amount} {coin}"
    meant = set(re.findall(r"[a-z]{3,}", gives.casefold())) - {
        "the",
        "some",
        "leg",
        "piece",
        "your",
    }
    for entry in json.loads(hero.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        name = str(entry).split(" (")[0]
        if parsed and parsed[0] in COIN_VALUES:
            continue
        if meant & set(re.findall(r"[a-z]{3,}", name.casefold())):
            return name
    return ""


def edges(session: Session, encounter_id: int, stunt: Stunt) -> tuple[str, str]:
    """(what helps, what hinders) the roll. The table cancels them out when there are both."""
    if stunt.does != "talk":
        return "", ""
    foes = session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter_id, Combatant.side == "enemy")
    ).all()
    standing = [one for one in foes if not one.defeated]
    turned = len(standing) * 2 <= len(foes) if len(foes) > 1 else False
    turned = turned or all(one.current_hp * 2 <= one.max_hp for one in standing)
    helped = "The fight has turned" if turned else "A good offer" if stunt.offers else ""
    if turned and stunt.offers:
        return helped, ""
    return helped, "They're hostile"


def carry_out(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    stunt: dict[str, Any],
    won: bool,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """What comes of it. True when the foes have been talked out of the fight."""
    said = str(stunt["words"]).strip().strip('"“”')
    said += "" if said[-1:] in ".!?…" else "."
    if stunt["does"] == "talk":
        return _talked(session, encounter, actor, stunt, said, won, events)
    foe = session.get(Combatant, stunt.get("target_id") or 0)
    if foe is None or foe.defeated:
        foe = next(iter(_standing(session, encounter.id or 0)), None)
    if foe is None:
        return False
    effect = str(stunt["effect"])
    sheet = sheet_of(foe)
    tried = dict(sheet.get("tricked") or {})
    tried[effect] = int(tried.get(effect, 0)) + 1
    sheet["tricked"] = tried
    write(foe, sheet)
    session.add(foe)
    line = f"{actor.name} tries something: “{said}”"
    if not won:
        events.append(f"{line} It doesn't come off.")
        return False
    if effect in {*_SAVES, "busy"} and legendary_resistance(foe, events):
        events.append(f"{line} {foe.name} shrugs it off.")
        session.add(foe)
        return False
    events.append(f"{line} It works. {_lands(session, actor, foe, stunt, dice)}")
    session.add_all([actor, foe])
    return False


def _lands(
    session: Session, actor: Combatant, foe: Combatant, stunt: dict[str, Any],
    dice: RandomSource | None,
) -> str:  # fmt: skip
    effect, dc = str(stunt["effect"]), int(stunt["dc"])
    if effect == "hurt":
        hero = session.get(Character, actor.character_id) if actor.character_id else None
        level = hero.level if hero else 1
        formula = next(roll for least, roll in HURTS if level >= least)
        dealt, _verdict = temper(
            key_of(foe), roll_formula(formula, random_source=dice).total, ("bludgeoning",)
        )
        foe.current_hp = max(0, foe.current_hp - dealt)
        foe.defeated = foe.current_hp == 0
        return f"{foe.name} takes {dealt} damage" + (" and goes down." if foe.defeated else ".")
    if effect == "prone":
        add_state(foe, "prone")
        return f"{foe.name} is knocked off its feet."
    if effect == "busy":
        add_state(foe, "busy")
        return f"{foe.name} loses its next turn."
    if effect == "cover":
        add_state(actor, "dodging")
        return f"{actor.name} is harder to hit until the next turn."
    if effect in _SAVES:
        hold(foe, effect, dc=dc, ability=_SAVES[effect], label="it", lasts="save", by=actor.id)
        return {
            "blinded": f"{foe.name} can't see.",
            "restrained": f"{foe.name} is caught fast.",
            "frightened": f"{foe.name} is afraid of {actor.name}.",
        }[effect]
    friends = any(
        one.side == "party" and one.id != actor.id and one.current_hp > 0
        for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == actor.encounter_id)
        ).all()
    )
    if friends:
        add_state(foe, "distracted")
        return f"{foe.name} is wide open to the next attack."
    add_state(actor, "vexing")
    return f"{actor.name}'s next attack has advantage."


def _talked(
    session: Session, encounter: Encounter, actor: Combatant, stunt: dict[str, Any], said: str,
    won: bool, events: list[str],
) -> bool:  # fmt: skip
    foes = _standing(session, encounter.id or 0)
    names = sorted({one.name for one in foes})
    who = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    line = f"{actor.name} speaks to {who}: “{said}”"
    for one in foes:
        sheet = sheet_of(one)
        sheet[TALKED] = True
        if won:
            sheet["fled"] = sheet["talked_down"] = True
            one.defeated = True
        write(one, sheet)
        session.add(one)
    alone = len(names) == 1
    if not won:
        events.append(f"{line} {who} {'is' if alone else 'are'} having none of it.")
        return False
    events.append(f"{line} {who} {'stops' if alone else 'stop'} fighting.")
    if stunt.get("gives") and actor.character_id:
        from dndllm26.game.inventory import apply_inventory_changes

        hero = session.get(Character, actor.character_id)
        if hero is not None:
            pack = json.loads(hero.inventory_json or "[]")
            hero.inventory_json = json.dumps(apply_inventory_changes(pack, [], [stunt["gives"]]))
            session.add(hero)
            events.append(f"{actor.name} hands over {stunt['gives']}.")
    from dndllm26.game.campaigns import get_or_create_world_state
    from dndllm26.game.gm_memory import rule_fact

    where = get_or_create_world_state(session, encounter.campaign_id).current_location
    rule_fact(
        session, encounter.campaign_id,
        f"{who} stopped fighting because {actor.name} talked {'it' if alone else 'them'} out of it"
        f"{f' at {where}' if where else ''}; no longer hostile.",
    )  # fmt: skip
    return True

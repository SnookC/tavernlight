from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

from dndllm26.game.catalog import ENEMY_GUIDE
from dndllm26.game.dice import normalize_formula
from dndllm26.game.text import (
    clean_choice_list,
    clean_choice_value,
    clean_roll_text,
    harmless_strike,
)


# The monsters the referee may pick. The rest of the 2024 book is found by name: see menagerie.py.
EnemyKey = Literal[tuple(ENEMY_GUIDE)]


_ABILITY_CHOICES = ["none", "Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom",
                    "Charisma"]  # fmt: skip
_SKILL_CHOICES = [
    "none", "Saving Throw", "Acrobatics", "Animal Handling", "Arcana", "Athletics", "Deception",
    "History", "Insight", "Intimidation", "Investigation", "Medicine", "Nature", "Perception",
    "Performance", "Persuasion", "Religion", "Sleight of Hand", "Stealth", "Survival",
]  # fmt: skip


class QuestTruthOutput(BaseModel):
    """What is behind a quest: who, why, three clues, and how it can end."""

    model_config = ConfigDict(extra="forbid", strict=True)

    behind_it: str
    truth: str
    clues: list[str]
    where: str
    done: str


class StuntOutput(BaseModel):
    """What the player's own idea amounts to in a fight: a word, a trick, a blow, or too much."""

    model_config = ConfigDict(extra="forbid")

    does: Literal["talk", "trick", "attack", "run", "impossible"] = "trick"
    at: str = ""
    skill: Literal[tuple(_SKILL_CHOICES[2:])] = "Acrobatics"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    effect: Literal[
        "hurt", "prone", "blinded", "restrained", "frightened", "busy", "opening", "cover", "none"
    ] = "opening"
    offers: bool = False
    gives: str = ""

    @field_validator("skill", mode="before")
    @classmethod
    def one_skill(cls, value: object) -> str:
        said = str(value or "").split(",")[0].split("(")[0].strip().casefold()
        return next((one for one in _SKILL_CHOICES[2:] if one.casefold() == said), "Acrobatics")


class ComeTrueOutput(BaseModel):
    """A second look at whether a job is done: the words that show it, what's left, and only then
    yes or no."""

    model_config = ConfigDict(extra="forbid", strict=True)

    shown_by: str = ""
    still_to_do: str = ""
    true_now: StrictBool = False


class RollDecisionOutput(BaseModel):
    """The order counts: a small model decides better when it first says what's being tried, who
    says it's so, and what could go wrong."""

    model_config = ConfigDict(
        extra="forbid", strict=True,
        json_schema_extra={
            "x-only-when-true": {
                "requires_roll": ["ability", "skill", "dc", "reason", "repeat_of_failed",
                                  "narration", "formula"]
            }
        },
    )  # fmt: skip

    action_summary: str = ""
    claims_too_much: StrictBool = False
    at_stake: str = ""
    requires_roll: StrictBool
    ability: str = Field(default="Ability", json_schema_extra={"enum": _ABILITY_CHOICES})
    skill: str | None = Field(
        default=None, json_schema_extra={"type": "string", "enum": _SKILL_CHOICES, "anyOf": None}
    )
    dc: StrictInt = Field(default=10, ge=5, le=25)
    reason: str = ""
    encounter_enemies: list[EnemyKey] = Field(default_factory=list, max_length=6)
    encounter_names: list[str] = Field(default_factory=list, max_length=6)
    repeat_of_failed: StrictBool = False
    lore_query: str = ""
    narration: str = ""
    formula: str = "1d20"

    @field_validator("formula")
    @classmethod
    def valid_formula(cls, value: str) -> str:
        return normalize_formula(value)

    @field_validator("ability")
    @classmethod
    def valid_ability(cls, value: str) -> str:
        cleaned = clean_choice_value(value)[:80]
        return cleaned if cleaned and cleaned.casefold() != "none" else "Ability"

    @field_validator("skill")
    @classmethod
    def valid_skill(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = clean_choice_value(value)[:80]
        return cleaned if cleaned and cleaned.casefold() != "none" else None

    @field_validator("narration", "reason", "action_summary", "at_stake", "lore_query")
    @classmethod
    def bounded_text(cls, value: str) -> str:
        return value.strip()[:180]

    @field_validator("encounter_names")
    @classmethod
    def valid_encounter_names(cls, values: list[str]) -> list[str]:
        return [clean_choice_value(value)[:120] for value in values if clean_choice_value(value)][
            :6
        ]


class WorldUpdateOutput(BaseModel):
    """Each change is asked for right after what it's about, while the model still has it in mind,
    and what moves money comes before the small print."""

    model_config = ConfigDict(extra="forbid", strict=True)

    location: str
    location_changed: StrictBool = False
    objective: str
    objective_changed: StrictBool = False
    summary: str
    choices: list[str]
    hero_got: list[str] = Field(default_factory=list)
    hero_gave: list[str] = Field(default_factory=list)
    items_gained: list[str] = Field(default_factory=list)
    items_lost: list[str] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list, max_length=20)
    resolved_facts: list[str] = Field(default_factory=list, max_length=20)
    npcs: list[str] = Field(default_factory=list, max_length=20)
    npc_attitudes: list[str] = Field(default_factory=list)
    faction_standing: list[str] = Field(default_factory=list)
    adventure_part: str = ""
    on_plot: StrictBool = False
    quest_started: str = ""
    quest_objective: str = ""
    quest_completed: str = ""
    quest_failed: str = ""
    harm: list[str] = Field(default_factory=list)
    healing: list[str] = Field(default_factory=list)
    conditions_gained: list[str] = Field(default_factory=list)
    conditions_lost: list[str] = Field(default_factory=list)
    spells_cast: list[str] = Field(default_factory=list)
    inspiration_awarded: str = ""
    time_of_day: str = ""
    companion_joined: str = ""
    companion_left: str = ""

    @field_validator("location")
    @classmethod
    def location_text(cls, value: str) -> str:
        return value.strip()[:120]

    @field_validator("objective")
    @classmethod
    def objective_text(cls, value: str) -> str:
        return value.strip()[:180]

    @field_validator("summary")
    @classmethod
    def summary_text(cls, value: str) -> str:
        return value.strip()[:260]

    @field_validator("choices")
    @classmethod
    def valid_choices(cls, value: list[str]) -> list[str]:
        return clean_choice_list(value)

    @field_validator("facts", "npcs", "resolved_facts")
    @classmethod
    def bounded_memory(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            item = clean_choice_value(value)[:160]
            if item and item.casefold() not in {existing.casefold() for existing in cleaned}:
                cleaned.append(item)
        return cleaned[:20]

    @field_validator("items_gained", "items_lost", "hero_got", "hero_gave")
    @classmethod
    def bounded_items(cls, values: list[str]) -> list[str]:
        return [item for value in values if (item := clean_choice_value(value)[:80])][:6]


def concise_roll_reason(action: str, skill: str | None) -> str:
    label = skill or "Check"
    clean_action = clean_choice_value(action).rstrip(".")
    if len(clean_action) > 90:
        clean_action = clean_action[:90].rsplit(" ", 1)[0]
    return f"{label}: {clean_action}"[:180]


# Whole words only ("lie" is not in "believe"), most specific first.
_FALLBACK_CHECKS: tuple[tuple[re.Pattern[str], str, str, int], ...] = tuple(
    (re.compile(pattern), ability, skill, dc)
    for pattern, ability, skill, dc in (
        (r"\b(?:tell|sense|read|judge) (?:if|whether|what)\b|\binsight\b|\bmotives?\b",
         "Wisdom", "Insight", 12),
        (r"\b(?:lie|lies|lying|deceive|bluff|trick|fool)\b", "Charisma", "Deception", 12),
        (r"\b(?:threaten\w*|intimidat\w*|menac\w*|scare)\b", "Charisma", "Intimidation", 12),
        (r"\b(?:persuade|convince|negotiate|haggle|plead|rumou?rs?)\b", "Charisma", "Persuasion", 12),
        (r"\bpick (?:the |a |its )?locks?\b|\block ?pick\w*|\bdisarm\w*|\bpickpocket\w*",
         "Dexterity", "Sleight of Hand", 13),
        (r"\b(?:sneak\w*|hide|hiding|stealth\w*|creep\w*)\b", "Dexterity", "Stealth", 13),
        (r"\b(?:leap\w*|jump\w*|tumbl\w*|balanc\w*|vault)\b", "Dexterity", "Acrobatics", 12),
        (r"\b(?:climb\w*|force|break|lift|swim\w*)\b", "Strength", "Athletics", 13),
        (r"\b(?:track|tracks|tracking|forage|navigate|trail)\b", "Wisdom", "Survival", 12),
        (r"\b(?:bandage\w*|stabili[sz]e|wounds?|tend)\b", "Wisdom", "Medicine", 12),
        (r"\b(?:listen\w*|notice|watch|spot|scan)\b", "Wisdom", "Perception", 12),
        (r"\b(?:search\w*|inspect\w*|investigat\w*|study|examine)\b",
         "Intelligence", "Investigation", 12),
        (r"\b(?:recall|remember)\b|\bwhat i know\b", "Intelligence", "History", 12),
    )
)  # fmt: skip


_BLOWS = re.compile(
    r"\b(?:hit|whack|smack|bash|clobber|club|thump|beat(?: up)?|pummel|batter|smash|wallop|headbutt|bite|claw|cut down|run through|"
    r"swing (?:my |the |a )?(?:[\w'-]+ ){0,2}at|lunge at|charge(?: at)?|hack at|lash out at|knock (?:out|down)|"
    r"throw (?:my |the |a )?(?:[\w'-]+ )?(?:dagger|knife|axe|handaxe|hammer|spear|javelin|dart) at) "
    r"(?P<whom>(?:the |this |that |a |an |my |his |her |one of the )?[\w'’-]+(?: [\w'’-]+){0,2})", re.I,
)  # fmt: skip
_PEOPLE = frozenset(
    "man woman men women boy girl guy fellow guard guards soldier soldiers thug thugs thief thieves robber robbers captain "
    "priest sailor sailors smuggler smugglers stranger creature monster monsters beast thing enemy enemies foe foes leader".split()
)


def _somebody_in(words: set[str], known_npcs: tuple[str, ...]) -> bool:
    from dndllm26.game.catalog import ENEMIES

    creatures = {stats["name"].casefold().split()[-1] for stats in ENEMIES.values()}
    names = {
        part
        for npc in known_npcs
        for part in re.findall(r"[a-z]{3,}", npc.split(",", 1)[0].casefold())
    }
    return any(
        word in _PEOPLE | creatures | names or word.rstrip("s") in creatures for word in words
    )


_HURLS = re.compile(
    r"\b(?:summon|conjur|send|throw|hurl|launch|loos|unleash|blast|shoot|cast|call down|releas|fling|let fly)\w*\b[^.!?;]{0,40}"
    r"\b(?:bolts?|rays?|blasts?|lances?|fireballs?|lightning|flames?|fire(?!place|wood| ?side)|frost|acid|thunder|firebolts?|missiles?)\b",
    re.I,
)


def throws_magic(action: str, known_npcs: tuple[str, ...]) -> bool:
    """ "I approach the giant rat, raising my hand to summon a bolt of lightning": that's no study of the arcane."""
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.strip().strip('"').replace("’", "'"))
    for sentence in re.split(r"(?<=[.!?;])\s+", said):
        if not _HURLS.search(sentence) or re.search(
            r"\?\s*$|\b(?:if|could|should|would|might|pretend\w*|don't|not|never|almost|(?:rays?|beams?|balls?) of (?:light|hope|sun\w*|moon\w*|warmth)|into the air|in the air|at the (?:sky|ceiling)|message|torch|candle|lantern|illusion|harmless)\b",
            sentence, re.I,
        ):  # fmt: skip
            continue
        words = set(re.findall(r"[a-z]{3,}", sentence.casefold()))
        if words & {"him", "them"} or _somebody_in(words - {"fire", "ice"}, known_npcs):
            return True
    return False


def a_blow_at_somebody(action: str, known_npcs: tuple[str, ...]) -> bool:
    """ "I hit the cultist with my quarterstaff" is a fight, and "I hit the road" isn't."""

    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    if re.search(
        r"\?\s*$|\b(?:if|could|should|would|might|pretend|don't|not|never|almost)\b", said, re.I
    ):
        return False
    found = _BLOWS.search(said)
    if found is None:
        return False
    whom = re.split(
        r"\b(?:with|in|on|and|before|until|as|so|from|over)\b", found["whom"].casefold()
    )[0]
    words = set(re.findall(r"[a-z]{3,}", whom))
    if words & {"him", "them"} or whom.strip() == "her":
        return True
    return _somebody_in(words, known_npcs)


def fallback_roll_decision(action: str, known_npcs: tuple[str, ...] = ()) -> RollDecisionOutput:
    lower = action.casefold()
    combat_words = (
        "attack",
        "engage",
        "strike",
        "stab",
        "slash",
        "shoot",
        "fire at",
        "grapple",
        "tackle",
        "punch",
        "kick",
        "accept duel",
        "accept the duel",
    )
    preparatory = ("look for an opening", "wait for an opening", "prepare", "ready")
    if (
        (any(word in lower for word in combat_words) or a_blow_at_somebody(action, known_npcs))
        and not any(phrase in lower for phrase in preparatory)
        and not harmless_strike(action)
    ):
        target_names: list[str] = []
        for raw_npc in known_npcs:
            name = raw_npc.split(",", 1)[0].split(":", 1)[0].split("(", 1)[0].strip()
            if name and name.casefold().rstrip("s") in lower:
                target_names = [name]
                break
        return RollDecisionOutput(
            requires_roll=False,
            action_summary=clean_choice_value(action),
            lore_query=clean_choice_value(action),
            encounter_enemies=["bandit"],
            encounter_names=target_names,
        )
    checks = _FALLBACK_CHECKS
    for pattern, ability, skill, dc in checks:
        if pattern.search(lower):
            enemies = ["bandit"] if skill == "Attack" else []
            target_names: list[str] = []
            if enemies:
                for raw_npc in known_npcs:
                    name = raw_npc.split(",", 1)[0].split(":", 1)[0].strip()
                    if name and name.casefold() in lower:
                        target_names = [name]
                        break
            return RollDecisionOutput(
                requires_roll=True,
                narration=action[:140],
                formula="1d20+2",
                ability=ability,
                skill=skill,
                dc=dc,
                reason=concise_roll_reason(action, skill),
                encounter_enemies=enemies,
                encounter_names=target_names,
                action_summary=clean_choice_value(action),
                lore_query=clean_choice_value(action),
            )
    return RollDecisionOutput(
        requires_roll=False,
        narration="",
        formula="1d20",
        ability="Ability",
        skill=None,
        dc=10,
        reason="",
        action_summary=clean_choice_value(action),
        lore_query=clean_choice_value(action),
    )


_ABILITY_NAMES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")


def _real_ability(decision: RollDecisionOutput, fallback: RollDecisionOutput) -> dict[str, object]:
    """A check needs a real ability, or the hero rolls with no bonus at all. When the GM gave
    none ("Ability"), take it from the skill, else from what the player is doing."""
    from dndllm26.game.catalog import SKILL_ABILITIES

    first = (decision.ability.split() or [""])[0].casefold()
    if not decision.requires_roll:
        return {}
    skill = next(
        (
            known
            for known in SKILL_ABILITIES
            if known.casefold() == (decision.skill or "").casefold()
        ),
        None,
    )
    if first in _ABILITY_NAMES:
        # "Dexterity (Perception)" is a slip; "Strength (Intimidation)" is a real choice.
        slip = skill and skill != "Intimidation" and SKILL_ABILITIES[skill] != first
        return {"ability": SKILL_ABILITIES[skill].title()} if skill and slip else {}
    if skill:
        return {"ability": SKILL_ABILITIES[skill].title(), "skill": skill}
    if "sav" in (decision.skill or "").casefold():
        return {"ability": "Dexterity"}
    if fallback.requires_roll:
        return {"ability": fallback.ability, "skill": fallback.skill}
    return {"ability": "Wisdom"}


def normalise_roll_decision(
    decision: RollDecisionOutput,
    *,
    action: str,
) -> RollDecisionOutput:
    fallback = fallback_roll_decision(action)
    decision = decision.model_copy(update=_real_ability(decision, fallback))
    return decision.model_copy(
        update={
            "reason": clean_roll_text(
                decision.reason,
                concise_roll_reason(action, decision.skill or decision.ability),
            ),
            "narration": clean_roll_text(decision.narration, action[:140])
            if decision.requires_roll
            else "",
            "formula": decision.formula if decision.requires_roll else fallback.formula,
            "action_summary": decision.action_summary or clean_choice_value(action),
            "lore_query": decision.lore_query or clean_choice_value(action),
            "encounter_names": decision.encounter_names[: len(decision.encounter_enemies)],
        }
    )


class AdventureNotesOutput(BaseModel):
    """Private GM notes for one section of a published adventure."""

    model_config = ConfigDict(extra="ignore")

    summary: str = ""
    npcs: list[str] = Field(default_factory=list)
    places: list[str] = Field(default_factory=list)
    hooks: list[str] = Field(default_factory=list)
    secrets: list[str] = Field(default_factory=list)
    read_aloud: str = ""

    @field_validator("summary")
    @classmethod
    def short_summary(cls, value: str) -> str:
        return " ".join(value.split())[:900]

    @field_validator("read_aloud")
    @classmethod
    def short_read_aloud(cls, value: str) -> str:
        return " ".join(value.split())[:500]

    @field_validator("npcs", "places", "hooks", "secrets")
    @classmethod
    def short_lists(cls, values: list[str]) -> list[str]:
        return [" ".join(str(value).split())[:200] for value in values if str(value).strip()][:6]

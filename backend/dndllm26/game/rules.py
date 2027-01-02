from __future__ import annotations

import re

import logging

from dndllm26.core.errors import ModelResponseError, ModelUnavailableError
from dndllm26.game import style
from dndllm26.game.what_waits import goes_at_them
from dndllm26.game.honest import (
    asks_a_thing,
    asks_around,
    hands_it_over,
    honest_dc,
    is_talk,
    just_goes,
    looks_out_for_it,
    only_walks_up,
    wants_nothing,
    looks_right_there,
    means_nothing_by_it,
    goes_along,
    only_talks,
)
from dndllm26.game.downtime import long_move
from dndllm26.game.in_the_dark import nobody_there
from dndllm26.game.see_it_through import ends_it
from dndllm26.game.stories.doorsteps import is_the_step
from dndllm26.game.on_paper import only_reads
from dndllm26.game.jobs import meant
from dndllm26.game.paying import _sums, price_paid, short_of_money
from dndllm26.game.coins import is_tall_tale, says_they_get
from dndllm26.game.bargaining import bargain, reason
from dndllm26.game.checks import recent_failed_checks, record_failed_check
from dndllm26.game.prompts import SEARCHES, build_roll_decision_messages
from dndllm26.game.schemas import (
    RollDecisionOutput,
    fallback_roll_decision,
    normalise_roll_decision,
)
from dndllm26.game.their_word import asks_for_it
from dndllm26.game.traders import moves_on
from dndllm26.game.types import CampaignContext
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)

__all__ = [
    "REPEAT_FAILURE_EVENT",
    "decide_roll",
    "recent_failed_checks",
    "record_failed_check",
    "snap_dc",
]

DC_SCALE = (5, 10, 15, 20, 25)
REPEAT_FAILURE_EVENT = "Nothing has changed since the last attempt failed, so it fails again."


def snap_dc(dc: int) -> int:
    """Nearest step on the standard DC scale; ties round up."""
    return min(DC_SCALE, key=lambda step: (abs(step - dc), -step))


def _apply_true_gm(decision: RollDecisionOutput, context: CampaignContext) -> RollDecisionOutput:
    if decision.repeat_of_failed and decision.requires_roll and context.failed_checks:
        return decision.model_copy(update={"requires_roll": False, "narration": ""})
    update: dict[str, object] = {"repeat_of_failed": False}
    if decision.requires_roll:
        update["dc"] = snap_dc(decision.dc)
    return decision.model_copy(update=update)


_QUIETLY = re.compile(
    r"\b(?:sneak\w*|hid(?:e|es|ing)|quiet\w*|silent\w*|unseen|unnoticed|unheard|creep\w*|crept|slip\w*|"
    r"tiptoe\w*|shadows?|stealth\w*|past|softly|without (?:a sound|being)|noiseless\w*|crawl\w*|follow\w*|"
    r"tail\w*|shadowing|secret\w*|steal\w*|before (?:he|she|they|it|anyone) (?:see|hear|notice)\w*)\b",
    re.I,
)  # fmt: skip
_WATCHES = re.compile(
    r"\b(?:listen\w*|watch\w*|spot\w*|look (?:around|out|at|up|down)|peer\w*)\b", re.I
)


_TRACKING = re.compile(
    r"\b(?:follow|track|trace|read|look for|search for|pick up|find)\w*\b[^.!?]{0,40}"
    r"\b(?:(?:foot|hoof|paw|shoe|boot|claw)[ -]?(?:prints?|marks?)|footsteps?|tracks|trail|spoor)\b", re.I,
)  # fmt: skip


_LOOKS_AT = re.compile(
    r"\bi (?:\w+ ){0,3}?(?:look (?:closely )?(?:at|over)|inspect|examine|study|check|look (?:him|her|it|them) over)\b", re.I,
)  # fmt: skip
_HANDS_ON = re.compile(
    r"\b(?:pick|steal|lift|palm|slip|unlock|disarm|pocket|swap|switch|cut|climb|jump|balance|force|break|push|pull|"
    r"tak(?:e|ing)|grab|untie|open)\b", re.I,
)  # fmt: skip


_BEAST = (
    r"(?:dogs?|hounds?|horses?|pon(?:y|ies)|mules?|donkeys?|cats?|wol(?:f|ves)|bears?|birds?|ravens?|owls?|"
    r"goats?|cows?|bulls?|boars?|pigs?|geese|goose|animals?|beasts?|creatures?)"
)
# "I kneel by the goat and feed it": the beast may have been named a few words before.
_KIND_TO_IT = re.compile(
    r"\b(?:calm|soothe|pet|pat|stroke|feed|tame|coax|befriend)(?:s|ing)?\b[^.!?]{0,30}\b(?:it|him|her|them)\b",
    re.I,
)
_A_BEAST_HERE = re.compile(rf"\b{_BEAST}\b", re.I)
# Talking softly isn't sneaking.
_SOFT_WORDS = re.compile(
    r"\b(?:talk|speak|say|sing|hum|whisper|ask|tell|laugh|call)\w*\b[^.!?,;]{0,25}\b(?:softly|quietly|gently)\b|"
    r"\b(?:softly|quietly|silently),? (?:talk|speak|say|ask|tell|sing|hum|laugh|observ|watch|listen|wait|stand|sit|stud)\w*|"
    r"\b(?:peer|look|stare|gaze|aim|point|scan|search|glance)\w*\b[^.!?,;]{0,20}\bthe (?:\w+ )?shadows?\b|\bsilent(?:ly)? (?:nod|pray|offer|support|thank|promise)\w*", re.I,
)  # fmt: skip
# What the player says they do outranks the skill the referee thought of.
_WAYS_WITH_PEOPLE = (
    (re.compile(rf"\b(?:calm|soothe|pet|pat|feed|tame|whistle (?:to|for)|coax)\b[^.!?]{{0,30}}\b{_BEAST}\b", re.I),
     "Animal Handling"),
    (re.compile(r"\bi (?:\w+ ){0,3}?(?:lie|bluff|pretend|fake|deceive|make up a story|invent a)\b|\bi (?:\w+ )?tell "
                r"(?:him|her|them) a lie\b|\bpretending to be\b", re.I), "Deception"),
    (re.compile(r"\b(?:confront|storm (?:up|over))\b[^.!?]{0,40}\bdemand\w*\b|\bdemand(?:ing)? (?:an answer|answers|the truth|to know)\b", re.I), "Intimidation"),
    (re.compile(r"\bi (?:\w+ ){0,3}?(?:threaten|intimidate|scare|bully|menace)\b|\bor else\b", re.I), "Intimidation"),
    (re.compile(r"\bi (?:\w+ ){0,3}?(?:sing|dance|perform|juggle|recite|play (?:a|my|the) (?:\w+ )?(?:tune|song|lute|"
                r"flute|harp|drums?|fiddle|air))\b|\bi (?:\w+ ){0,3}?(?:(?:walk|step|go|climb|get) (?:out |up )?on(?:to)? (?:the )?stage|"
                r"take the stage)\b|\b(?:tell|recite|give|read)\b[^.!?]{0,40}\b(?:story|tale|poem|toast)\b[^.!?]{0,30}"
                r"\b(?:crowd|audience|whole (?:room|tavern|inn)|everyone|everybody)\b", re.I), "Performance"),
    # "I say the name and watch his face": reading somebody, not winning them over.
    (re.compile(r"\b(?:watch|study|read|search|look (?:closely )?(?:at|into))(?:ing)? (?:his|her|their|the \w+'s|\w+'s) "
                r"(?:face|eyes|expression|reaction|hands)\b|\b(?:see|tell) (?:if|whether) (?:he|she|they)(?:'s|'re| is| are)? "
                r"(?:lying|lies|lie|telling the truth|hiding)\b", re.I), "Insight"),
)  # fmt: skip


_THREATENS = re.compile(
    r"\b(?:threat\w*|or else|otherwise|unless|if you (?:don't|do not|won't|ever|try|move|scream)|last chance|warn\w*|"
    r"regret|scare\w*|frighten\w*|intimidat\w*|menac\w*|bully\w*|glare|growl|snarl|loom|shout|yell|roar|fists?|"
    r"knife|blade|sword|rapier|dagger|axe|throat|collar|grab|hurt|break|kill|cut|burn|hang|prison|jail|"
    r"(?:the|whole) (?:guild|town|world|city) (?:hears|will hear|knows)|demand|order (?:him|her|them)|i know what you did)\b",
    re.I,
)


_FOR_TRAPS = re.compile(
    r"\b(?:check|look|search|examin|inspect|feel|test|prob)\w*\b[^.!?]{0,40}\b(?:for|any) (?:\w+ )?(?:traps?|needles?|wires?)\b",
    re.I,
)
_WITH_THE_BODY = {"stealth", "athletics", "acrobatics", "sleight of hand", "survival"}


_SLIPS_A_COIN = re.compile(
    r"\b(?:slip|press|drop|put|hand|give|toss|leave|offer)\w*\b[^.!?\"“”]{0,30}\b(?:coins?|gold|silver|copper|tip|bread|food|flowers?|apple)\b[^.!?\"“”]{0,30}\b(?:hand|palm|him|her|them|cup|bowl|pocket|as a (?:gift|thank))\b|"
    r"\b(?:slip|press|hand|give|toss|offer)\w* (?:him|her|them|[A-Z][\w'’-]+) (?:a|some|two|three|a few|my) (?:\w+ )?(?:coins?|silver|copper|tip|bread|food|flowers?|apple)\b",
    re.I,
)
_A_WORD = re.compile(
    r"\b(?:ask|say|tell|talk|speak|spoke|convinc|persua|offer|plead|beg|request|urg|suggest|explain|argu|promis|assur|reassur|invit|propos|bargain|haggl|"
    r"negotiat|appeal|apolog|calm|sooth|comfort|beckon|signal|wav|flirt|wink|charm|smil|bow|whisper|call|shout|show|giv|hand|present|try|trying|attempt|seduc|"
    r"flatter|compliment|thank|greet|encourag|motivat|inspir|rally|order|command|lead|pray|sell|sway|win|coax|lur|vouch|introduc|help|support|befriend|gain|earn|"
    r"get|make|let|mediat|settl|defus|stop|read|toast|answer|repl|respond|insist|demand|point|mention|confess|admit|join|share|buy|pay|impress|entertain)\w*\b",
    re.I,
)


def _without_a_word(action: str) -> bool:
    """Something the hero only does: nobody is being won over by it."""
    bare = action.strip().strip('"“” ')
    deed = re.sub(r"(?<=\w )[A-Z][\w'’-]+", "", bare)  # Calla isn't "call"
    return (
        bool(re.match(r"(?:i|we)\b(?!['’])", deed, re.I))
        and not re.search(r"[\"“”]|(?<!\w)['‘]\w", deed)
        and not _A_WORD.search(deed)
    )


def what_was_tried(decision: RollDecisionOutput, action: str) -> dict[str, object]:
    """The check is for what the player does, not for what went wrong a moment ago: somebody who
    looks for a loose stone isn't sneaking, however noisy the climb was."""
    skill = (decision.skill or "").casefold()
    if skill in _WITH_THE_BODY and not re.sub(r"[\"“][^\"”]*[\"”]", "", action).strip(" .,!?-\n"):
        return {"requires_roll": False, "narration": ""}  # "Quiet, it can hear us!" is only said
    if (
        skill in _INFLUENCE | {"stealth", "nature", "survival", "medicine"}
        and skill != "animal handling"
        and _KIND_TO_IT.search(action)
        and _A_BEAST_HERE.search(action)
    ):
        return {"ability": "Wisdom", "skill": "Animal Handling"}
    # 2024: tracks and food are Survival, on the Search action too.
    if skill in {
        "stealth",
        "athletics",
        "acrobatics",
        "perception",
        "investigation",
        "persuasion",
    } and _TRACKING.search(action):
        return {"ability": "Wisdom", "skill": "Survival",
                "reason": "You follow a trail, one sign at a time."}  # fmt: skip
    if skill == "sleight of hand" and _FOR_TRAPS.search(action):
        return {"ability": "Intelligence", "skill": "Investigation",
                "reason": "You look for a wire, a needle, a spring."}  # fmt: skip
    if (
        skill in {"sleight of hand", "acrobatics", "athletics"}
        and (_LOOKS_AT.search(action) or SEARCHES.search(action))
        and not _HANDS_ON.search(action)
    ):
        return {"ability": "Intelligence", "skill": "Investigation",
                "reason": "You look it over for what doesn't fit."}  # fmt: skip
    if skill in _INFLUENCE - {"animal handling"}:
        for meant_by, right in _WAYS_WITH_PEOPLE:
            if skill != right.casefold() and meant_by.search(action):
                ability = "Wisdom" if right in {"Animal Handling", "Insight"} else "Charisma"
                return {"ability": ability, "skill": right}
        if skill in {"deception", "persuasion"} and _SLIPS_A_COIN.search(action) and not _IN_EXCHANGE.search(action):  # fmt: skip
            return {
                "requires_roll": False,
                "narration": "",
            }  # a present: nobody has to be talked into that
        if skill == "deception" and _I_WILL.search(action) and not _MAKES_IT_UP.search(action):
            return {"ability": "Charisma", "skill": "Persuasion"}  # a promise is no lie
        if skill == "intimidation" and not _THREATENS.search(action):
            return {"ability": "Charisma", "skill": "Persuasion"}  # hard news isn't a threat
        if skill == "persuasion" and _without_a_word(action):
            return {
                "requires_roll": False,
                "narration": "",
            }  # "I turn to Odile with a determined look."
        return {}
    if skill != "stealth" or _QUIETLY.search(_SOFT_WORDS.sub(" ", action)):
        return {}
    if SEARCHES.search(action):
        return {"ability": "Intelligence", "skill": "Investigation",
                "reason": "You look closely, in a place that keeps its secrets."}  # fmt: skip
    if _WATCHES.search(action):
        return {"ability": "Wisdom", "skill": "Perception",
                "reason": "You keep your eyes and ears open."}  # fmt: skip
    return {"requires_roll": False, "narration": ""}  # nobody was trying to hide


_I_WILL = re.compile(r"\b(?:i|we)(?:['’]ll| will| can| could| want to)\b|\blet (?:me|us)\b", re.I)
_MAKES_IT_UP = re.compile(
    r"\b(?:lies?|lying|pretend\w*|bluff\w*|claim\w*|trick\w*|feign\w*|disguis\w*|false\w*|fake\w*|invent\w*|make up|made up|deceiv\w*|"
    r"mislead\w*|innocen\w*|secretly|illusion\w*|con|fool\w*|story about|as if|cover story)\b", re.I,
)  # fmt: skip
_INFLUENCE = {"deception", "intimidation", "performance", "persuasion", "animal handling"}
_DYING = re.compile(
    r"\b(?:stabili[sz]\w*|bleed\w*|bandag\w*|wounds?|dying|tourniquet|staunch\w*|stem|keep (?:him|her|them) "
    r"alive|(?:doesn['’]t|won['’]t|not) die)\b", re.I,
)  # fmt: skip
_BONDS = re.compile(r"\b(?:manacles|shackles|irons|handcuffs|cuffs)\b", re.I)


_LOCKS_AND_ROPES = re.compile(r"\b(?:locks?|padlock|ropes?|tied|bonds|knots?)\b", re.I)


def book_dc(decision: RollDecisionOutput, action: str) -> int:
    """Some checks have their number in the 2024 rules, whatever the referee thinks of them:
    swaying somebody is 15, hiding is 15, stopping the dying from dying is 10, a lock or a rope 15, manacles 20."""
    skill = (decision.skill or "").casefold()
    if skill in _INFLUENCE or skill == "stealth":
        return 15
    if skill == "medicine" and _DYING.search(action):
        return 10
    if skill in {"sleight of hand", "acrobatics"} and _BONDS.search(action):
        return 20
    if skill in {"sleight of hand", "acrobatics"} and _LOCKS_AND_ROPES.search(action):
        return 15
    return decision.dc


def _last_told(context: CampaignContext) -> str:
    return next((one.content for one in reversed(context.turns) if one.speaker == "DM"), "")


def dc_here(decision: RollDecisionOutput, action: str, context: CampaignContext) -> int:
    """At the place of a dangerous job nothing is ordinary, except what the book has a number for."""
    dc = honest_dc(decision.skill or "", action, _last_told(context), book_dc(decision, action))
    if (decision.skill or "").casefold() in {"stealth", "medicine"}:
        return dc
    return max(dc, context.world.least_dc)


_ROLL_LINE = re.compile(
    r"^(?P<ability>[A-Za-z]+)(?: \((?P<skill>[^)]+)\))?:.*:\s*(?P<outcome>\w+)\s*$"
)


def _momentum(decision: RollDecisionOutput, context: CampaignContext) -> bool:
    """True when the previous action succeeded with this same check: a follow-up needs no new roll."""
    recent = context.turns[-3:]
    roll = next((turn for turn in reversed(recent) if turn.speaker == "Roll"), None)
    if roll is None:
        return False
    match = _ROLL_LINE.match(roll.content.strip())
    if not match or match["outcome"].casefold() != "success":
        return False
    same_ability = match["ability"].casefold() == decision.ability.casefold()
    same_skill = (match["skill"] or "").casefold() == (decision.skill or "").casefold()
    return same_ability and same_skill


_TRAPS = re.compile(
    r"\b(?:traps?|trip ?wires?|pressure plates?|darts?|mechanisms?|snares?|needles?|explosive\w*)\b",
    re.I,
)
_MADE_SAFE = re.compile(
    r"\b(?:disarm\w*|disabl\w*|jam\w*|block\w*|cut\w*|snip\w*|wedg\w*|unhook\w*|defus\w*|spring|set (?:it|them) off|prop\w*)\b",
    re.I,
)


def _made_safe(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """The hero has disarmed the traps here and only opens the chest now: they stay disarmed."""
    from dndllm26.game.finds import opens

    if (decision.skill or "").casefold() not in {
        "sleight of hand",
        "investigation",
        "perception",
        "",
    }:
        return False
    if (decision.ability or "").casefold() not in {
        "dexterity",
        "intelligence",
        "wisdom",
    } or not opens(action):
        return False
    turns = context.turns[-12:]
    for at, turn in enumerate(turns):
        if turn.speaker != "Player" or not (
            _TRAPS.search(turn.content) and _MADE_SAFE.search(turn.content)
        ):
            continue
        rolls = [one.content for one in turns[at + 1 :] if one.speaker == "Roll"]
        if rolls and ": success" in rolls[0] and not any(": failure" in one for one in rolls):
            return True
    return False


def _lid_is_up(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """The chest has been open before, and what is in it is known: nobody rolls to empty it."""
    from dndllm26.game.finds import opens

    if (decision.skill or "").casefold() not in {
        "sleight of hand",
        "investigation",
        "perception",
        "",
    }:
        return False
    just_taken = any(
        turn.speaker == "System" and re.search(r"\btakes [\d,]+ [gsc]p\b", turn.content)
        for turn in context.turns[-2:]
    )
    return opens(action) and (bool(context.world.find_here) or just_taken)


# What a town has, and where everybody knows to look for it.
_EVERYDAY = re.compile(
    r"\b(?:look(?:s|ing)?(?: around)?|ask(?:s|ing)?(?: around)?|search(?:es|ing)?) (?:[\w']+ ){0,3}?for "
    r"(?:an?|some|somebody with an?|someone with an?|the|my|our) (?:(?!secret|hidden|lost|stolen|missing|rare)[\w-]+ ){0,2}?"
    r"(?:boats?|ship|ferry(?:man)?|captain|sailor|fisher(?:man|men)|carriage|coach|cart|wagon|horses?|stables?|inns?|tavern|rooms?|beds?|"
    r"table|seat|bench|meal|food|breakfast|lunch|supper|drink|market|shops?|stall|smithy?|blacksmith|baker(?:y)?|tailor|healer|"
    r"temple|shrine|bank|guild ?hall|town hall|harbou?r ?master|innkeeper|guide|well|bath(?:house)?)\b", re.I,
)  # fmt: skip
_NOT_EVERYDAY = re.compile(
    r"\b(?:sneak\w*|hid(?:e|ing|den)|steal\w*|unseen|secretly|without being|clues?|tracks?|trap\w*|fast(?:est)?|chas\w*|"
    r"escap\w*|cheap\w*|free|trust\w*|honest|dark|storm)\b", re.I,
)  # fmt: skip


def _in_plain_sight(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """ "I walk to the docks and look for a boat": there are boats at the docks."""
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    return (
        (decision.skill or "").casefold() in {"investigation", "perception", "survival", "persuasion", ""}
        and bool(_EVERYDAY.search(said))
        and not _NOT_EVERYDAY.search(said)
        and not context.world.trouble
    )  # fmt: skip


_LOOKS_IN = re.compile(
    r"\b(?:(?:look|peek|peer|glance|reach|feel)\w* (?:in(?:to|side)?|through)|open|empty|unpack|untie|tip out|check|read|unfold|unroll|examine|inspect|look at|study)\b"
    r"(?: up| out)? (?:what's in(?:side)? )?(?:the|this|that|my|her|his|their|its|a) (?:[\w-]+ ){0,2}?"
    r"(?P<what>sack|bag|pouch|purse|satchel|basket|parcel|package|bundle|envelope|letter|note|journal|diary|book|page|paper|scroll|map|jar|bucket|barrel)\b",
    re.I,
)  # fmt: skip
_TAKES_MORE = re.compile(
    r"\b(?:lock\w*|seal\w*|trap\w*|needle|hidden|secret|false bottom|cipher|code[ds]?|decipher\w*|decod\w*|translat\w*|runes?|"
    r"strange (?:language|letters|script)|forg\w+|poison\w*|clues?|search\w*|sneak\w*|without (?:her|him|them|being|anyone|anybody)|unnoticed|quietly|secretly)\b",
    re.I,
)  # fmt: skip
_READS_THEM = re.compile(
    r"\b(?:l(?:ie|ies|ying|iar)|trust\w*|believ\w*|honest\w*|truth\w*|true|tell if|sense\w*|read (?:her|his|their|the)|stud(?:y|ies|ying)|hiding|hides?|"
    r"really|mean(?:s|ing)?|motives?|intentions?|intent|feel\w*|seem\w*|nervous\w*|suspicio\w*|fishy|genuine\w*|sincer\w*|reaction|"
    r"expression|face|eyes|body language|watch (?:her|him|them|his|their|for)|size (?:her|him|them) up|see (?:if|whether|through)|figure (?:her|him|them) out|"
    r"wonder\w*|insight|up to|bluff\w*|pretend\w*|know(?:s)? more|scared|afraid|what (?:she|he|they) (?:wants?|thinks?|knows?))\b", re.I,
)  # fmt: skip


def _no_call_for_it(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """A look into the sack in one's hands, and an Insight check for walking through a door."""
    skill = (decision.skill or "").casefold()
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    if skill == "insight":
        return not _READS_THEM.search(action.replace("’", "'"))
    if (
        skill == "stealth"
    ):  # there's nobody in the room to hear it, and a failed roll would bring somebody in
        return context.world.delve_room is not None and context.world.delve_room.alone
    if skill not in {"investigation", "perception", "sleight of hand", "arcana", "history", ""}:
        return False
    last = " ".join(one.content for one in context.turns[-3:] if one.speaker in {"DM", "GM"})
    return bool(_LOOKS_IN.search(said)) and not _TAKES_MORE.search(f"{said} {last}")


def _just_casting(decision: RollDecisionOutput, context: CampaignContext) -> bool:
    """A spell that's ready simply works: no Arcana check to cast it."""
    return bool(context.world.just_cast) and (decision.skill or "").casefold() in {
        "", "arcana", "nature", "religion", "spellcasting",
    }  # fmt: skip


_COULD_COME_TO_BLOWS = re.compile(
    r"\b(?:attack\w*|fight\w*|hit\w*|strik\w*|stab\w*|slash\w*|shoot\w*|shot|kill\w*|charg\w*|draw\w*|"
    r"sword|blade|dagger|knife|bow|arrow|axe|weapons?|rapier|mace|club|spear|staff|punch\w*|kick\w*|"
    r"ambush\w*|duel\w*|fire|throw\w*|push\w*|shov\w*|grab\w*|tackl\w*|wrestl\w*|jump\w*|leap\w*|cast\w*|"
    r"spell|rush\w*|threat\w*|slay\w*|murder\w*|assault\w*|battle|beat|cut|smash\w*|swing\w*|thrust\w*|"
    r"tak(?:e|ing) (?:him|her|them|it) (?:down|out)|finish (?:him|her|them)|defend\w*|stop (?:him|her|them)|"
    r"arrest\w*|catch\w*|burn\w*|hurt\w*|poison\w*|chok\w*|knock\w* (?:him|her|them|out))\b", re.I,
)  # fmt: skip


def _not_asked(context: CampaignContext, *, blows: bool = True) -> tuple[str, ...]:
    """What the referee needn't answer: every field costs the player a moment of waiting."""
    out = ["narration", "formula", "action_summary"]  # the game writes these itself
    if not blows:
        out += ["encounter_enemies", "encounter_names"]
    if not context.lore_documents:
        out.append("lore_query")
    if not context.failed_checks:
        out.append("repeat_of_failed")
    return tuple(out)


_WANTS_SOMETHING = re.compile(
    r"\b(?:convinc\w*|persuad\w*|haggl\w*|bargain\w*|discount|cheaper|better|lower|less|deal|let me|"
    r"(?:lies?|lying)(?! (?:there|here|down|on|in|at|under|behind|beside|around|still|awake|open))|bluff\w*|trick\w*|pretend\w*|threat\w*|demand\w*|beg|plead|flirt\w*|charm|"
    r"give me|lend|loan|free|favou?r|join|come with|help|secret|truth|trust|spare|promise|offer|"
    r"together|(?:if|whether) (?:i|we) (?:can|may|could|might)|talk (?:him|her|them|my way))\b", re.I,
)  # fmt: skip


# A lie told to somebody in the story is a bluff, not a claim about the world.
_SAID_TO_SOMEONE = re.compile(
    r"\b(?:say|tell|told|lie|lying|claim to|pretend|bluff|explain|swear|insist|announce|shout|warn|"
    r"threaten|convince|persuade)\b|[\"“]", re.I,
)  # fmt: skip


_ASKS_ABOUT = re.compile(
    r"\bask(?:s|ing)? (?:[\w']+ ){0,4}?(?:what|who|where|when|how|why|which|about|"
    r"(?:if|whether) (?:there|he|she|they|it|anyone|anybody|somebody|someone))\b", re.I,
)  # fmt: skip
_OF_WORDS = {"persuasion", "insight", "deception", "performance", "intimidation", "perception", ""}
_KIND_DEED = re.compile(
    r"^(?!.*\b(?:ask|sell|sold|shout)).*\b(?:thank\w*|gives?|gave|returns?|brings? (?:back|the|her|him|them)|"
    r"hands? (?:over|back)|honest|shares?|pays? back|apologi[sz]e|sorry|greets?|smiles?|waves?|bows?)\b",
    re.I | re.S,
)


_SMALL_FAVOUR = re.compile(
    r"\bask\w*\b[^.!?]{0,40}\bfor (?:directions|the way|(?:some )?advice|(?:the |any |some )?(?:latest )?(?:news|gossip|rumou?rs?|stories)|(?:a )?recommendations?|(?:a )?suggestions?|the time|(?:more |further |some )?(?:information|details)|more)\b|"
    r"\bask(?:s|ing)? (?:[\w']+ ){1,4}?to (?:show (?:me|us) (?:around|round|the way|how|the place|(?:his|her|their) \w+)|"
    r"explain|describe|introduce|sit|have a (?:drink|seat|bite)|join (?:me|us) for|say (?:it|that) again)\b", re.I,
)  # fmt: skip


_A_QUESTION = re.compile(
    r"\b(?:what|who|whose|where|when|why|how|which|is|are|do|does|did|have|has)\b[^.!?]*\?", re.I
)


# "Did you ever see a dragon, or hear of one that sits on gold?" What somebody has seen, they'll tell.
_ASKS_WHAT_THEY_KNOW = re.compile(
    r"\b(?:did you (?:ever )?(?:see|hear|meet|notice)|have you (?:ever )?(?:seen|heard|met|noticed)|"
    r"do you (?:know|remember) (?:of|about|where|who|what|which|if|whether|any\w*|some\w*|the|a|an)|what do you know (?:of|about)|"
    r"(?:is|are|was|were) there (?:an?|any|some|one)|who (?:is|was|lives|lived|owns|owned|built|buried|comes|came)|"
    r"where (?:is|are|was|does|do|did))\b[^.!?]*\?", re.I,
)  # fmt: skip


_LEADS_ON = re.compile(
    r"\b(?:follow me|come (?:with me|on|along|inside|in)|this way|after you|lead(?:s|ing)? (?:you|the way)|i(?:'ll| will) (?:lead|take|show|bring) you|"
    r"(?:beckon|gestur|motion|nod|wav)\w*\b[^.!?]{0,40}\b(?:you|toward|towards|to follow|inside))\b", re.I,
)  # fmt: skip
_GOES_ALONG = re.compile(
    r"\b(?:follow|go (?:with|along|after)|come (?:with|along)|walk (?:with|behind|beside))\b", re.I
)
_UNSEEN = re.compile(
    r"\b(?:sneak\w*|hid(?:e|ing|den)|quiet\w*|silent\w*|unseen|unnoticed|secret\w*|shadow\w*|tail\w*|stealth\w*|creep\w*|tiptoe\w*|"
    r"from a distance|at a distance|out of sight|without (?:\w+ ){0,3}(?:seeing|noticing|knowing|hearing|being))\b", re.I,
)  # fmt: skip
_ASKED_ALONG = re.compile(
    r"\b(?:are you in|will you (?:help|come|join|do it)|can you (?:help|do it)|would you (?:help|come|join)|do we have a deal|"
    r"what do you say|can (?:i|we) (?:count|rely) on you|are you (?:with us|willing|ready|up (?:for|to))|care to (?:join|help)|"
    r"(?:we|i) need (?:your help|someone like you|you to))\b", re.I,
)  # fmt: skip
_SAYS_YES = re.compile(
    r"\b(?:yes|yeah|yep|aye|sure|ok|okay|gladly|of course|deal|i'm in|count me in|i(?:'ll| will) (?:help|do it|come|join)|i agree|i accept)\b",
    re.I,
)


_TAKES_THEIR_OFFER = re.compile(
    r"\b(?:accept|agree to|say yes to|take (?:up|her up|him up|them up))\b[^.!?]{0,40}\b(?:offer|deal|terms|proposal|request|invitation|condition|price|help|gift|task|job)\b",
    re.I,
)


def _invited(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """ "Are you in?" Yes. "Follow me." I follow her. Nobody has to be won over to what they've asked for,
    and nobody sneaks after somebody who holds the door."""
    skill = (decision.skill or "").casefold()
    said = action.replace("’", "'")
    # "I'll help": that's what they wanted, and nothing that the hero wants.
    asks = re.sub(
        r"\b(?:i|we)(?:'ll| will)? (?:gladly |happily )?(?:help|join|come with)(?: (?:you|them|her|him))?\b",
        " ",
        said,
        flags=re.I,
    )
    last = next((one.content for one in reversed(context.turns) if one.speaker in {"DM", "GM"}), "")
    last = last.replace("’", "'")
    if skill in {"persuasion", ""} and _TAKES_THEIR_OFFER.search(said) and not (_sums(said) or _CHEATS.search(said) or _AGAINST_THEM.search(said)):  # fmt: skip
        return True
    if skill == "stealth":
        return bool(
            _GOES_ALONG.search(said) and _LEADS_ON.search(last) and not _UNSEEN.search(said)
        )
    if skill in {"persuasion", "insight", "performance", ""}:
        return bool(
            _SAYS_YES.search(said)
            and _ASKED_ALONG.search(last)
            and not _WANTS_SOMETHING.search(asks)
            and not _sums(said)
            and not _AGAINST_THEM.search(said)
            and not _CHEATS.search(said)
        )
    return False


# "Talk to the harbormaster", who has just asked for help. Nobody rolls for opening their mouth: what there is to win
# comes with what they say.
_JUST_TALKS = re.compile(
    r"^\W*(?:i |we |let'?s )?(?:(?:go|walk|head|step|turn|come) (?:\w+ ){0,2}?(?:to|and) |try to |want to |would like to |'d like to )?"
    r"(?:(?:talk|speak|chat|have a word|catch up)(?: (?:some more|once more|again|further|a (?:bit|little)(?: more)?))? (?:to|with)|greet|approach|visit|see(?! (?:if|whether|what|how|that|where)\b)|ask(?= (?!again)[^.!?]* about)|look in on|meet(?: with)?|call (?:on|out to)|introduce (?:myself|ourselves|yourself) to|"
    r"say (?:hello|hi|good \w+) to|knock (?:on|at))\b(?P<whom>[^.!?,;:\"“]{0,60})[.!]*\W*$",
    re.I,
)
# "Talk to Gorm about the dangers inside" is a talk. "Talk to Garret about letting me in" wants something of him.
_ABOUT_A_WANT = re.compile(
    r"\babout (?:(?:him|her|them|my|us|me|getting|his|their) )?(?:\w+ing\b|(?:a|the|my|our|more) (?:\w+ )?(?:price|pay|reward|loan|deal|raise|job|debt|key|permission|help|share))",
    re.I,
)
_MEANS_WELL = re.compile(
    r"\b(?:ask\w*|see\w*) (?:her |him |them )?(?:if|whether) (?:she|he|they|any(?:one|body)|some(?:one|body)|you) (?:needs?|wants?|would like|could use|(?:is|are) (?:all right|okay|ok|hurt|well))\b|"
    r"\boffer(?:s|ing)? (?:her |him |them |my |our |some |a |to )*(?:help|hand|assistance|company|food|water|drink|comfort|sip|seat|meal|blanket|cloak)\b|"
    r"\b(?:hands?|arms?)\b[^.!?]{0,30}\b(?:on|around|upon) (?:[\w.']+ ){1,4}?shoulders?\b|\boffer of (?:help|support|comfort|friendship)\b|"
    r"\bintroduc(?:e|ing) (?:myself|ourselves)\b", re.I,
)  # fmt: skip
_IN_EXCHANGE = re.compile(
    r"\b(?:in (?:exchange|return)|if (?:she|he|they|you)(?:'ll| will| pays?| tells?| gives?| lets?)\b|so (?:that )?(?:she|he|they)|to get|to win|hoping)\b",
    re.I,
)


def means_well(action: str) -> bool:
    """Whoever introduces themselves, or asks if somebody needs a hand, has nobody to win over."""
    said = re.sub(r"\bsilent(?:ly)?\b", "", action.replace("’", "'"))
    return bool(_MEANS_WELL.search(said)) and not (
        _CHEATS.search(said)
        or _AGAINST_THEM.search(said)
        or _IN_EXCHANGE.search(said)
        or _UNSEEN.search(said)
    )


_ANYBODY_IN = re.compile(
    r"\bknock\w*\b.*\b(?:any(?:one|body)|hello|who(?:'s| is)|home|there|in)\b", re.I | re.S
)


# "Talk some more with Gil" asks for no more money.
_ONCE_MORE = re.compile(r"\s(?:some|once|a (?:bit|little)|any|no) more\b", re.I)


def just_talks(action: str) -> bool:
    said = _ONCE_MORE.sub("", action.replace("’", "'")).strip()
    # "Go and see Wat Pickering about “The Highest Kite”": what the title says isn't what the hero does.
    if re.fullmatch(r"(?:ask|go and see|look for) [^.!?“\"]+ about “[^”]+”\.?", said.strip(), re.I):
        return True
    found = _JUST_TALKS.match(said)
    if found:
        return not (_WANTS_SOMETHING.search(said) or _AGAINST_THEM.search(said) or _UNSEEN.search(said) or _ABOUT_A_WANT.search(found["whom"]) or re.search(r"\b(?:into|out of|past|for|so that|to (?!the|a|an|my|his|her|their|our|that|this|[A-Z]))\b", found["whom"]))  # fmt: skip
    return bool(_ANYBODY_IN.search(said)) and not re.search(
        r"\b(?:break|force|kick|pick|sneak|pretend|lie|claim)\w*", said, re.I
    )


def _their_due(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """Money that was promised is asked for, and nobody has to be won over for it. Whether it's earned, the story knows."""
    return (
        (decision.skill or "").casefold() in _OF_WORDS
        and not _AGAINST_THEM.search(action)
        and asks_for_it(action, context.world.words_given)
    )


_ILL_DO_IT = re.compile(
    r"\b(?:i|we)(?:['’]ll| will) (?:speak|talk|have a word) (?:with|to)\b|\bsee what (?:i|we) can do\b|"
    r"\b(?:i|we)(?:['’]ll| will) (?:gladly |happily |certainly )?(?:help|handle (?:it|this|that)|look into (?:it|this|that)|take care of|find (?:him|her|them|it|out)|do it|see to (?:it|this|that)|go (?:there|and))\b",
    re.I,
)


def _takes_it_on(action: str) -> bool:
    """ "I'll speak with the bridge-warden and see what I can do": a yes, and nobody has to be talked into hearing it."""
    return bool(_ILL_DO_IT.search(action)) and not (
        _AGAINST_THEM.search(action) or _IN_EXCHANGE.search(action) or "?" in action
        or re.search(r"\b(?:convinc|persuad|but only|for a price|gold|coins?|pay)\w*", action, re.I)
    )  # fmt: skip


_ONLY_SAYS = re.compile(
    r"^(?:yes|aye|no|indeed|perhaps|maybe|well|oh|so|then|and|but|we (?:have to|must|should|can|need to|will|did|are)|we['’](?:ll|re|ve)|it(?:['’]s| is| was| won['’]t| will| isn['’]t| could)|"
    r"this(?: [\w-]+)? (?:is|was|could|might|will|must)|that(?:['’]s| is| was| must| could)|there(?:['’]s| is| are)|hold on|thank\w*|good\b|stay (?:strong|calm|with)|rest\b|don['’]t worry|"
    r"you(?:['’]re| are) (?:right|safe|not alone|welcome|a good)|i(?:['’]m| am) (?:sorry|glad|here|ready)|he|she|they|the|his|her|their|my|some|somebody|someone|nobody|everybody|everyone|something|nothing|all)\b",
    re.I,
)
_WANTS_THEM_TO = re.compile(
    r"\b(?:through|past|inside|enter|pass|speak|see (?:the|him|her|them|your|it)|let|give|need you|you (?:must|should|need|have to|can|could|will|owe)|price|gold|coins?|pay|"
    r"king|queen|sent (?:me|us)|orders?|help (?:me|us)|guards?|authority|please|believe)\b|\?",
    re.I,
)


_LENDS_A_HAND = re.compile(
    r"\W*(?:i |we |let'?s )?(?:help|assist|aid|protect|comfort|accompany|escort) (?!me\b|us\b|myself\b)[^?\"“”]*$",
    re.I,
)
_A_DEAL = re.compile(
    r"\b(?:seems?|sounds?|is|that['’]s) (?:fair|reasonable|good to me|a fair price)\b|\b(?:it['’]s|that['’]s) a deal\b|\bdeal[.!,]|\bagreed\b|\bi accept\b|"
    r"\bi['’]ll (?:take it|pay (?:it|that|you|him|her))\b|\bvery well\b",
    re.I,
)


def _only_says(action: str) -> bool:
    """ "We have to try, but it won't be easy", said to a friend: nobody has to be won over, and nothing is asked."""
    move = action.strip()
    if re.fullmatch(r'"\s*(?:I|We)\b[^"]*"', move):
        move = move.strip('"')  # the whole move in quotation marks, and what's said in single ones
    said = re.findall(
        r"[\"“]([^\"“”]+)[\"”]|(?<!\w)['‘]((?:[^'’]|(?<=\w)['’](?=\w))+)['’](?!\w)", move
    )
    words = " ".join(" ".join(one) for one in said).strip()
    if not words or any(
        unlike.search(text)
        for unlike, text in (
            (_WANTS_THEM_TO, words), (_WANTS_SOMETHING, action), (_AGAINST_THEM, action)
        )
    ):  # fmt: skip
        return False
    return all(
        _ONLY_SAYS.match(one.strip()) for one in re.split(r"(?<=[.!?])\s+", words) if one.strip()
    )


def _only_asks(decision: RollDecisionOutput, action: str) -> bool:
    """A plain question to somebody, or a kind or honest deed: no dice for those."""
    skill = (decision.skill or "").casefold()
    if skill in _OF_WORDS and (just_talks(action) or means_well(action)):
        return True
    if skill == "persuasion" and (
        _takes_it_on(action) or _only_says(action) or _LENDS_A_HAND.match(action)
        or _A_DEAL.search(action) and not re.search(r"\?|\bbut\b|\bif\b|\bunless\b", action)
    ):  # fmt: skip
        return True
    if skill == "persuasion" and _SMALL_FAVOUR.search(action) and not _AGAINST_THEM.search(action):
        return True  # nobody needs winning over to show a visitor around
    if _WANTS_SOMETHING.search(action):
        return False
    if (
        skill == "persuasion"
        and _ASKS_WHAT_THEY_KNOW.search(action)
        and not _CHEATS_THEM.search(action)
    ):
        return True
    if skill == "persuasion" and _A_QUESTION.search(action) and not _AGAINST_THEM.search(action):
        return True  # "What's wrong at the pie shop? Tell me while I eat."
    if skill == "deception" and _ONLY_A_QUESTION.search(action) and not _CHEATS_THEM.search(action):
        return True  # "Did you read this note before?" I ask, my tone neutral.
    asks = (action.rstrip("\"”’' ").endswith("?") or _ASKS_ABOUT.search(action)) and skill in {
        "persuasion",
        "insight",
        "history",
        "",
    }
    return bool(asks) or (skill == "persuasion" and bool(_KIND_DEED.search(action)))


# "What else is in that case, and what does it cost?", "Who in town sells magic things?"
_SHOPS = re.compile(
    r"\b(?:show me|let me see|let's see|tell me (?:more )?about (?:this|that|these|those|your|the) |(?:its|their|the|your) prices?\b|i(?:'d like| want|'ll| would like)(?: to)? (?:buy|see|look at|get)|"
    r"what (?:else )?(?:have you|do you|does (?:it|that|this|one)|do (?:they|these|those)|would (?:it|that))|"
    r"what(?:'s| is| are) (?:it|that|the best|the price|for sale|in (?:the|that|your))|what it costs?|"
    r"how much (?:is|are|for|does|do|would)|who (?:\w+ ){0,3}sells?|where (?:can|could|do) i (?:buy|find|get)|"
    r"i(?:'m| am) looking for|have you got|do you (?:have|sell))\b", re.I,
)  # fmt: skip
_BEATS_DOWN = re.compile(
    r"\b(?:cheaper|less|lower|discount|haggl\w*|bargain\w*|better price|too (?:much|dear|expensive)|for free|on credit|"
    r"half|lie|lies|bluff\w*|pretend\w*|secret\w*|persuad\w*|convinc\w*|or else|threat\w*|i(?:'ll| will) (?:give|pay) you)\b",
    re.I,
)


def _a_customer(decision: RollDecisionOutput, action: str) -> bool:
    """Somebody who wants to see the goods and hear the price needn't win anyone over: that's what
    the shop is there for. Beating the price down is another matter."""
    said = action.replace("’", "'")
    return (
        (decision.skill or "").casefold() in {"persuasion", ""}
        and bool(_SHOPS.search(said))
        and not _BEATS_DOWN.search(said)
    )


_ONLY_A_QUESTION = re.compile(
    r"^[^\"“]*[\"“](?![^\"”]*\b(?:i am|i['’]m|i was|we are|my name|sent (?:me|us)|i have|i['’]ve)\b)[^\"”.!]*\?[\"”][^\"“]*$", re.I
)  # fmt: skip
_CHEATS_THEM = re.compile(
    r"\b(?:pay|raise|advance|lie|lying|bluff\w*|trick\w*|pretend\w*|threat\w*|demand\w*|blackmail\w*|steal\w*)\b",
    re.I,
)
_AGAINST_THEM = re.compile(
    r"\b(?:pay|paid|gold|gp|coins?|money|raise|advance|more|extra|lie|lying|bluff\w*|trick\w*|"
    r"pretend\w*|threat\w*|demand\w*|blackmail\w*|steal\w*|keep)\b", re.I,
)  # fmt: skip


# "It's done, and here is what I was promised": whether it is, the story knows.
_REPORTS = re.compile(
    r"\b(?:report\w*|(?:is|are) (?:all )?(?:over|finished|done|back (?:with|in|where|home))|(?:it's|it is|that's|job's|job is|all|we're|i'm|i am) (?:all )?(?:done|finished|over|settled|sorted)|"
    r"taken care of|dealt with)\b", re.I,
)  # fmt: skip
_CHEATS = re.compile(
    r"\b(?:raise|advance|more|extra|lie|lying|bluff\w*|trick\w*|pretend\w*|threat\w*|demand\w*|"
    r"blackmail\w*|steal\w*|double)\b", re.I,
)  # fmt: skip


_DELIVERS = re.compile(
    r"\b(?:bring\w*|brought|hand\w* (?:him|her|them|it|over|\w+ over)|deliver\w*|collect\w*|claim\w*|turn\w* (?:him|her|them) in|"
    r"here(?:'s| is| are)|give (?:him|her|them))\b", re.I,
)  # fmt: skip


def _here_it_is(action: str, context: CampaignContext) -> bool:
    """ "I bring Doctor Frost to Tobias Grey and collect the 12,800 gp": what was promised, for what was
    asked. Half as much again is on the notice, for whoever comes in alive."""
    if not _DELIVERS.search(action):
        return False
    for job in context.world.jobs:
        who = job.partition(": ")[2].partition(",")[0].strip()
        pay = re.search(r"pays the hero (?:exactly )?(\d+) gp", job)
        if who and pay and re.search(rf"\b{re.escape(who)}\b", action, re.I):
            sum_ = int(pay[1]) * 100
            return set(_sums(action)) <= {sum_, sum_ + sum_ // 2}
    return False


_ONCE_ITS_DONE = re.compile(
    r"\b(?:when|once|if|as soon as|after) (?:you|it|that|the)\b|\b(?:reward|promise\w*|pay you|you'll (?:get|have))\b",
    re.I,
)


def _was_promised(action: str, context: CampaignContext) -> bool:
    """The same, where nobody wrote it down as a job: "You'll get twenty gold pieces when you bring the kite",
    said a few scenes ago, and here's the kite."""
    asked = set(_sums(action))
    if not asked or not _DELIVERS.search(action):
        return False
    for turn in context.turns[-12:]:
        if turn.speaker not in {"DM", "GM"}:
            continue
        for said in re.split(r"(?<=[.!?])[\"”]?\s+", turn.content.replace("’", "'")):
            if _ONCE_ITS_DONE.search(said) and asked <= set(_sums(said)):
                return True
    return False


_ON_TOP = re.compile(
    r"\b(?:additional|extra|on top|another \d+|\d+ (?:\w+ )?more|more than that|raise|double|bonus)\b",
    re.I,
)


def _with_the_employer(decision: RollDecisionOutput, action: str, context: CampaignContext) -> bool:
    """Talking over a job with whoever wants it done: they're on the hero's side in this, so there
    is nothing to win from them but better pay."""
    if (decision.skill or "").casefold() not in {"persuasion", "insight", "intimidation", ""}:
        return False
    action = _ONCE_MORE.sub("", action)
    if _CHEATS.search(action):
        return False
    if _was_promised(action, context):
        return True
    for _who, _title, line in meant(action, context.world.work_on_offer):
        if _ON_TOP.search(action):
            break  # "an additional 5 gp": that has to be won
        named, pay = set(_sums(action)), re.search(r"Pays ([\d,]+) gp", line)
        if pay and named <= {int(pay[1].replace(",", "")) * 100}:
            return True  # they want this done, at the pay they named: there's nobody to win over
    if (
        _AGAINST_THEM.search(action)
        and not _REPORTS.search(action)
        and not _here_it_is(action, context)
    ):
        return False
    employers = [job.partition(": ")[2].partition(",")[0].strip() for job in context.world.jobs]
    return any(
        re.search(rf"\b{re.escape(part)}\b", action, re.I)
        for who in employers
        if who
        for part in {who, who.split()[0]}
        if part[0].isupper()
    )


_RISKY = re.compile(
    r"\b(?:sneak\w*|hid(?:e|ing)|climb\w*|jump\w*|leap\w*|swim\w*|chas\w*|follow\w*|break\w*|forc\w*|"
    r"steal\w*|pick\w*|grab\w*|search\w*|look for|listen\w*|watch\w*|inspect\w*|examin\w*|check\w*|"
    r"disarm\w*|dodg\w*|escap\w*|flee\w*|run\w*|rush\w*|squeez\w*|crawl\w*|crep\w*|creep\w*|slip\w*|"
    r"past|across|over the|through|dark|trap\w*|cast\w*|spell\w*|ritual|kill\w*|fight\w*|attack\w*|"
    r"throw\w*|push\w*|pull\w*|open\w*|touch\w*|drink\w*|eat\w*|swear|swore|draw\w*|aim\w*)\b", re.I,
)  # fmt: skip
_GREETS = re.compile(
    r"\b(?:ask|say|tell|greet|hello|hi|hey|good (?:morning|evening|day)|talk|speak|chat)\b", re.I
)
LONGEST_PLAIN = 30  # words
_NO_ANSWER_THERE = re.compile(
    r"\b(?:dead|corpse|body|bones|skeleton|skull|ghost|spirit|statue|tree|animals?|beast)\b", re.I
)


_SAID_AFTER_COLON = re.compile(r"(?<=:) .*$", re.S)


def plainly_safe(action: str, context: CampaignContext) -> bool:
    """A move no referee would ask a roll for: a question to somebody, or a walk somewhere. Asking
    the model about it takes the player seconds to be told what's plain."""
    # "I ask Skree: What do you eat down here?" What is only said is no risky deed.
    done = _SAID_AFTER_COLON.sub("", re.sub(r"[\"“][^\"”]*[\"”]", " ", action))
    if (
        len(action.split()) > LONGEST_PLAIN
        or _RISKY.search(done)
        or _WANTS_SOMETHING.search(action)
    ):
        return False
    guess = fallback_roll_decision(action, context.world.npcs)
    if guess.requires_roll or guess.encounter_enemies or context.world.trouble:
        return False
    if any(one.conditions for one in context.characters):
        return False
    if just_talks(action) and _GREETS.search(action) and not _NO_ANSWER_THERE.search(action):
        return True
    question = action.rstrip().endswith("?") or _ASKS_ABOUT.search(action)
    return bool(question and _GREETS.search(action)) or moves_on(action)


_WHAT_I_TOOK = re.compile(
    r"\b(?:what|things?|papers?|keys?|badge|purse|pouch|everything|letters?|them|it|loot|book|ring) (?:that |which )?"
    r"i(?:'ve| have)? (?:just )?(?:took|taken|stole|stolen|pinched|lifted|snatched|got|picked|swiped|nicked)\b|"
    r"\bmy (?:loot|haul)\b|\bthe stolen \w+", re.I,
)  # fmt: skip


def not_taken_after_all(action: str, context: CampaignContext) -> bool:
    """ "I look at what I took from him", when the hand in his pocket was noticed: there is nothing."""
    if not _WHAT_I_TOOK.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))):
        return False
    rolls = [one.content for one in context.turns[-5:] if one.speaker == "Roll"]
    return bool(rolls) and "Sleight of Hand" in rolls[-1] and ": failure" in rolls[-1]


def _by_the_book_of_traps(
    decision: RollDecisionOutput, action: str, context: CampaignContext
) -> dict[str, object]:
    """A trap has its numbers in the 2024 book: the save against it, and what finds or disarms it."""
    from dndllm26.game.traps import book_check, book_save

    if "sav" in f"{decision.ability} {decision.skill or ''}".casefold():
        level = max((one.level for one in context.characters), default=1)
        return book_save(f"{decision.reason} {decision.narration}", level)
    last = next((one.content for one in reversed(context.turns) if one.speaker == "DM"), "")
    return book_check(action, last)


_AWAY = r"(?:run|bolt|flee|dash|sprint|leg it|make off|take off|get (?:out|away)|scarper|rush (?:off|out))"
_SOMEBODYS = r"(?:him|her|them|[A-Z]\w+|(?:his|her|their|[A-Z]\w+'s) (?:hands?|belt|pockets?|grip|grasp|arms?|fingers|pack|bag|neck|lap))"
_SNATCHES = re.compile(
    rf"\b(?i:grab|snatch|swipe|seize|yank|rip|steal|nick|pinch|tear) (?!(?i:him|her|them|it all)\b)(?P<what>[^.!?,;]{{2,40}}?) "
    rf"(?:(?i:from|out of|off|away from) {_SOMEBODYS}|(?i:and (?:i |then )?{_AWAY}))"
)


def _snatched(action: str, context: CampaignContext) -> str:
    """What the hero makes off with under somebody's nose: a quick hand settles that, and not the teller's
    good nature. "" when nobody's there to mind."""
    found = _SNATCHES.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'")))
    last = next((one.content for one in reversed(context.turns) if one.speaker in {"DM", "GM"}), "")
    if found is None or not re.search(r"[\"“]", last):
        return ""
    return re.sub(r"^(?:my|our)\b.*$", "", found["what"].strip(), flags=re.I)


async def decide_roll(
    models: ModelService,
    context: CampaignContext,
    action: str,
) -> RollDecisionOutput:
    fallback = fallback_roll_decision(action, context.world.npcs)
    from dndllm26.game.delves.checks import book_of_doors
    from dndllm26.game.evening.town import pastime_line

    if (door := book_of_doors(action, context)) is not None:
        return fallback.model_copy(update={
            "requires_roll": False, "narration": "", "encounter_enemies": [], "encounter_names": [], "action_summary": "",
            **door,
        })  # fmt: skip
    days_gone = context.world.time_passed and long_move(action)[1]  # the days had their own check
    if (
        days_gone
        or pastime_line(action, context.world.pastimes)  # those have dice of their own
        or plainly_safe(action, context)
        or price_paid(action, context)
        or short_of_money(action, context)
    ):
        return fallback.model_copy(update={"requires_roll": False})
    if context.world.milking:
        from dndllm26.game.venoms import HARVEST_DC

        return fallback.model_copy(
            update={
                "requires_roll": True, "ability": "Intelligence", "skill": "Nature", "dc": HARVEST_DC,
                "reason": "Taking the venom without spilling it, or getting it in a cut", "narration": "",
                "encounter_enemies": [], "encounter_names": [], "action_summary": "",
            }
        )  # fmt: skip
    if only_reads(context, action) or (
        context.adventure and is_the_step(action, context.adventure.doorstep)
    ):
        # The idea that leads into the next chapter: the hero goes there, and that's all. And whoever has a letter in hand can read it.
        return fallback.model_copy(
            update={
                "requires_roll": False, "claims_too_much": False, "narration": "", "encounter_enemies": [], "encounter_names": [],
            }
        )  # fmt: skip
    if what := _snatched(action, context):
        return fallback.model_copy(
            update={
                "requires_roll": True, "ability": "Dexterity", "skill": "Sleight of Hand",
                "dc": max(15, context.world.least_dc), "narration": "", "encounter_enemies": [], "encounter_names": [],
                "reason": f"Having {what} before anybody can close a hand on it", "action_summary": "",
            }
        )  # fmt: skip
    if deal := bargain(action, context):
        return fallback.model_copy(
            update={
                "requires_roll": True, "ability": "Charisma", "skill": "Persuasion", "dc": deal.dc,
                "reason": reason(deal), "narration": "", "encounter_enemies": [],
                "encounter_names": [], "action_summary": "",
            }
        )  # fmt: skip
    blows = bool(_COULD_COME_TO_BLOWS.search(action)) or context.world.trouble
    system, user = build_roll_decision_messages(context, action, blows=blows)
    try:
        decision = await models.chat_structured(
            system,
            user,
            RollDecisionOutput,
            model=models.utility_model,
            temperature=0.0,
            num_predict=260,
            leave_out=_not_asked(context, blows=blows),
        )
    except (ModelUnavailableError, ModelResponseError) as exc:
        logger.warning("Utility roll decision fell back to deterministic rules: %s", exc)
        decision = fallback
    normalised = normalise_roll_decision(decision, action=action)
    story = " ".join([context.world.scene_summary, *(turn.content for turn in context.turns[-4:])])
    claims = (
        normalised.claims_too_much and says_they_get(action) and not _SAID_TO_SOMEONE.search(action)
    )
    if claims or is_tall_tale(action, story) or asks_a_thing(action, _last_told(context)) or not_taken_after_all(action, context) or nobody_there(action, context):  # fmt: skip
        normalised = normalised.model_copy(
            update={"claims_too_much": True, "requires_roll": False, "narration": ""}
        )
    else:
        normalised = normalised.model_copy(update={"claims_too_much": False})
    if normalised.requires_roll and _momentum(normalised, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _made_safe(normalised, action, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and (
        _lid_is_up(normalised, action, context) or _in_plain_sight(normalised, action, context)
    ):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and goes_at_them(action, context.world.foes_wait[0]):
        normalised = normalised.model_copy(
            update={"requires_roll": False, "narration": ""}
        )  # they come, and then there are dice enough
    if normalised.requires_roll and looks_out_for_it(normalised.skill or "", action):
        normalised = normalised.model_copy(update={"ability": "Wisdom", "skill": "Perception"})
    if normalised.requires_roll and is_talk(normalised.skill or "", action):
        normalised = normalised.model_copy(update={"ability": "Charisma", "skill": "Persuasion"})
    if normalised.requires_roll and (
        just_goes(normalised.skill or "", action, _last_told(context))
        or hands_it_over(normalised.skill or "", action)
        or asks_around(normalised.skill or "", action)
        or wants_nothing(normalised.skill or "", action)
        or only_walks_up(normalised.skill or "", action)
        or looks_right_there(normalised.skill or "", action)
        or means_nothing_by_it(normalised.skill or "", action)
        or only_talks(normalised.skill or "", action)
        or goes_along(normalised.skill or "", action, _last_told(context))
        or ends_it(action, context.world.jobs)
    ):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _no_call_for_it(normalised, action, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _only_asks(normalised, action):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _their_due(normalised, action, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _invited(normalised, action, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _a_customer(normalised, action):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _with_the_employer(normalised, action, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if (
        normalised.requires_roll
        and context.world.just_sold
        and ((normalised.skill or "").casefold() in {"persuasion", "insight", ""})
    ):  # the buyer has what they wanted
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and context.world.just_played:
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and _just_casting(normalised, context):
        normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and (tried := what_was_tried(normalised, action)):
        normalised = normalised.model_copy(update=tried)
        # What the referee called Intimidation may turn out to be a plain question.
        if normalised.requires_roll and _only_asks(normalised, action):
            normalised = normalised.model_copy(update={"requires_roll": False, "narration": ""})
    if normalised.requires_roll and (trap := _by_the_book_of_traps(normalised, action, context)):
        normalised = normalised.model_copy(update=trap)
    if style.is_true():
        if normalised.requires_roll:
            dc = dc_here(normalised, action, context)
            normalised = normalised.model_copy(update={"dc": dc})
        normalised = _apply_true_gm(normalised, context)
    else:
        normalised = normalised.model_copy(update={"repeat_of_failed": False})
    if fallback.encounter_enemies and not normalised.encounter_enemies:
        return normalised.model_copy(
            update={
                "requires_roll": False,
                "encounter_enemies": fallback.encounter_enemies,
                "encounter_names": fallback.encounter_names,
            }
        )
    if normalised.encounter_enemies and not normalised.encounter_names:
        return normalised.model_copy(update={"encounter_names": fallback.encounter_names})
    return normalised

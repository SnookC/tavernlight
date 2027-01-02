"""“The draft from the door is warm, but you fail to notice it.” Then the player has noticed it, and knows the dice as well. What a hero
misses, nobody tells them about; and that a check has failed, they've seen on the table."""

from __future__ import annotations

import re

from dndllm26.game.text import _SENTENCE

_SEE = (
    r"(?:notice|see|spot|find|detect|discover|uncover|identify|reveal|recognize|perceive|make out)"
)
_FAILS = r"(?:fail(?:s|ed)? to|(?:do|does|did)(?: not|n['’]t)|(?:are|is|were|was) (?:un)?able to|can(?:not|['’]t))"
# "You fail to notice anything out of the ordinary": you notice nothing out of the ordinary.
_NOT_ANY = re.compile(
    rf"\b(?P<who>[Yy]ou|(?:your|the|this) (?:\w+ ){{0,2}}?(?:investigation|search|inspection|examination|efforts?|look|gaze|eyes)|it)(?P<adverb>(?: \w+ly| still)?) (?:{_FAILS.replace('(?:un)?able', 'unable')}) (?P<does>{_SEE}) "
    r"(?P<any>anything|any(?= \w))",
)
_PLURAL = re.compile(r"(?:efforts|eyes)$|^you$", re.I)
_MISSES_IT = re.compile(
    rf"\byou (?:\w+ly |still )?(?:fail(?:s|ed)? to|(?:do|did)(?: not|n['’]t)|are unable to|cannot|can['’]t) {_SEE} (?:it|this|that|them|these|those|the|its|their|how|what|who|where)\b|"
    r"\byou (?:\w+ly )?(?:miss|overlook)(?:ed)? (?:it|this|that|them|these|those|the|its|their|a)\b|\b(?:goes|go|went|slips?|slipped|escapes?|escaped) (?:entirely |completely )?(?:unnoticed by you|past you|your (?:notice|attention|eye))\b|"
    r"\b(?:unsure|wondering|not sure|uncertain) (?:if|whether) (?:you|there)[^.!?]{0,20}(?:missed|overlooked)\b|\b(?:the|its|their) (?:\w+ )?(?:significance|meaning|importance) (?:of it )?(?:is lost on|escapes|eludes) you\b|"
    r"\byou (?:are|remain|stay) (?:\w+ly )?(?:unaware|oblivious)\b|\bunnoticed by you\b",
    re.I,
)
_ON_PURPOSE = re.compile(
    r"\b(?:miss(?:ed)? (?:the (?:boat|ferry|coach|bus|days?|old|sea|road|warmth|smell|company)|a (?:step|beat|meal|stair)|them (?:both|all)))\b",
    re.I,
)
_HAS_FAILED = re.compile(
    r"\b(?:your|the|this) (?:[\w’'-]+ ){0,2}?(?:attempts?|efforts?|investigation|search|inspection|check|plea|persuasion|words)\b[^.!?“”\"]{0,70}\b(?:ha(?:s|ve) failed|(?:is|was|were|are|proves?|proved) (?:unsuccessful|a failure|in vain|fruitless|futile))\b",
    re.I,
)
_QUOTED = re.compile(r"[“\"][^“”\"]*[”\"]")
LEAST = 18  # words that a scene keeps


def _verb(does: str, who: str) -> str:
    if who.casefold() == "you" or _PLURAL.search(who):
        return does
    return does + ("es" if does.endswith(("s", "ch", "sh")) else "s")


def _said(found: re.Match[str]) -> str:
    who = found["who"]
    nothing = "nothing" if found["any"] == "anything" else "no"
    does = "reveal" if who.casefold() not in {"you"} and found["does"] in {"reveal", "uncover", "find"} else found["does"]  # fmt: skip
    return f"{who} {_verb(does, who)} {nothing}"


# “And you failed to convince me,” said the hooded figure, who had seen the dice.
_KNOWS_THE_DICE = re.compile(
    r"\b(?P<and>(?:And|But|And yet|Yet),? )?(?P<you>[Yy]ou)(?:['’]ve| have)? failed to (?P<does>convince|persuade|impress|deceive|fool) (?P<who>me|us)\b"
)
_HAVE = {"convince": "convinced", "persuade": "persuaded", "impress": "impressed", "deceive": "fooled", "fool": "fooled"}  # fmt: skip


def nobody_says_what_was_missed(text: str) -> str:
    """After a check that failed."""
    text = _KNOWS_THE_DICE.sub(
        lambda found: (
            f"{found['and'] or ''}{found['you']} haven’t {_HAVE[found['does']]} {found['who']}"
        ),
        text,
    )
    text = "".join(
        one if _QUOTED.fullmatch(one) else _NOT_ANY.sub(_said, one)
        for one in re.split(r"([“\"][^“”\"]*[”\"])", text)
    )
    kept, lost = [], False
    for paragraph in text.split("\n"):
        lines = []
        for sentence in _SENTENCE.split(paragraph):
            told = _QUOTED.sub(" ", sentence)
            tells = _MISSES_IT.search(told) and not _ON_PURPOSE.search(told) or _HAS_FAILED.search(told)  # fmt: skip
            if tells and told.count("“") + told.count('"') == 0 and sentence == told:
                lost = True
                continue
            lines.append(sentence)
        kept.append(" ".join(one for one in lines if one.strip()))
    if not lost:
        return text
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return told if len(told.split()) >= LEAST else text

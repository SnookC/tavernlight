"""The dead stay dead. The storyteller is told who has been killed, and a small one forgets it in the next
scene: Provost Ilme Carrow, struck down by a swarm of meteors, looks on with a smirk."""

from __future__ import annotations

import re
from collections.abc import Sequence

_QUOTED = re.compile(r"“[^”]*”|\"[^\"]*\"")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“])|(?<=[.!?][\"”])\s+(?=[A-Z\"“])")
_ALIVE = re.compile(
    r"\b(?:sa(?:ys|id)|asks?|asked|repl(?:ies|ied)|answers?|remarks?|whispers?|mutters?|murmurs?|calls?|shouts?|hisses|"
    r"laughs?|smiles?|smirks?|grins?|sneers?|frowns?|nods?|shrugs?|sighs?|glares?|stares?|looks?|watch(?:es)?|observes?|"
    r"eyes|narrows?|turns?|steps?|walks?|strides?|moves?|approach(?:es)?|leans?|gestures?|points?|raises?|lifts?|"
    r"reach(?:es)?|draws?|hands?|waits?|regards?|tilts?|chuckles?|snaps?|waves?|stands? (?:up|by|before|at|near|in|there)|"
    r"voice|explains?|continues?|pauses?|considers?|studies|greets?|welcomes?)\b", re.I,
)  # fmt: skip
_GONE = re.compile(
    r"\b(?:dead|death|died|dies|body|corpse|remains|lies|lay|lying|motionless|lifeless|still form|slumped|fallen|fell|"
    r"falls|killed|slain|blood|grave|buried|ashes|ghost|spirit|spectre|specter|memory|remember\w*|once|used to|had|"
    r"late|was|were|no longer|never again|last words|belong\w*)\b", re.I,
)  # fmt: skip
_CALLS_THEM_BACK = re.compile(
    r"\b(?:speak with dead|raise|resurrect\w*|revivify|reviv\w*|animate|reincarnat\w*|bring (?:him|her|them) back|"
    r"ghost|spirit|s[eé]ance|dream\w*|remember\w*)\b", re.I,
)  # fmt: skip


def names_of(fallen: Sequence[str], here: Sequence[str] = ()) -> tuple[str, ...]:
    """Out of "Vessa (slain)" and "Rusk (captured)": only those who can't come back into a scene. `here`:
    the kinds of the nameless ones who lie in this very place, as a scene calls them."""
    return (
        *(one.removesuffix(" (slain)") for one in fallen if one.endswith(" (slain)")),
        *here, *(one.capitalize() for one in here),
    )  # fmt: skip


def _called(name: str) -> re.Pattern[str]:
    """ "Provost Ilme Carrow", "Ilme Carrow" and "Provost Ilme", but not any Carrow there is."""
    words = name.split()
    ways = {name, *(" ".join(words[at : at + 2]) for at in range(len(words) - 1))}
    return re.compile(rf"\b(?:{'|'.join(sorted(map(re.escape, ways), key=len, reverse=True))})\b")


def up_and_about(text: str, dead: Sequence[str], action: str = "") -> str:
    """Who of the dead does something in this scene, or "". When the hero calls somebody back, it's meant."""
    if not dead or _CALLS_THEM_BACK.search(action):
        return ""
    for name in dead:
        called = _called(name)
        for sentence in _SENTENCE.split(text):
            told = _QUOTED.sub(" ", sentence)
            if called.search(told) and _ALIVE.search(told) and not _GONE.search(told):
                return name
    return ""


def hint(name: str) -> str:
    name = f"the {name.lower()}" if name.islower() else name
    return (
        f"\n\n{name[:1].upper() + name[1:]} is dead. The body lies where it fell, and says and does nothing, now or later. Write this "
        f"scene without {name} in it, except as somebody who has died."
    )


def let_them_lie(text: str, dead: Sequence[str]) -> str:
    """When a second try has them up again: the scene without the sentences in which they are."""
    calls = [_called(name) for name in dead]
    kept, lost = [], False
    for paragraph in text.split("\n"):
        lines = []
        for sentence in _SENTENCE.split(paragraph):
            told = _QUOTED.sub(" ", sentence)
            if any(one.search(told) for one in calls) and _ALIVE.search(told) and not _GONE.search(told):  # fmt: skip
                lost = True
                continue
            if lost and re.match(r"\s*[“\"]", sentence) and not re.search(r"\b[A-Z][a-z]+\b", told.strip()):  # fmt: skip
                continue  # and what they went on to say
            lost = False
            lines.append(sentence)
        kept.append(" ".join(lines))
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return told if len(told) >= 40 else text


# --- And a lid that's up is up -------------------------------------------------------------------------

_STAYS_SHUT = re.compile(
    r"\b(?:resists?|refus\w+ to (?:budge|open|yield|give)|won['’]t (?:budge|open|give)|"
    r"(?:stays?|remains?|is still|holds?) (?:\w+ly )?(?:shut|closed|sealed|locked|fast)|"
    r"(?:does|did)(?:n['’]t| not) (?:open|budge|give|yield)|fails? to open|cannot be opened|can['’]t be opened)\b", re.I,
)  # fmt: skip


def stays_shut(text: str) -> bool:
    """The storyteller says that the chest won't open, when it's open."""
    return bool(_STAYS_SHUT.search(_QUOTED.sub(" ", text)))


def hint_open(inside: str) -> str:
    return (
        f"\n\nIt opens at once, and without any trouble: there's no lock any more, and nothing resists. In it lies: {inside}. "
        "Begin with the lid coming up and with what the hero sees in there."
    )


def lid_up(text: str, inside: str) -> str:
    """The scene without the sentences about a lid that won't move, and with what's under it in front."""
    kept = []
    for paragraph in text.split("\n"):
        lines = [
            one for one in _SENTENCE.split(paragraph) if not _STAYS_SHUT.search(_QUOTED.sub(" ", one))
        ]  # fmt: skip
        kept.append(" ".join(lines))
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return f"The lid comes up. In there: {inside}.\n\n{told}".strip()

"""The air is thick with the scent of wet earth. It was thick in six of twelve openings, and in every third scene after that. It smells of
wet earth: that says it. And a hero who “finds themselves in a kitchen” is in a kitchen."""

from __future__ import annotations

import re

from dndllm26.game.text import _SENTENCE

_THICK = re.compile(
    r"\b(?P<the>[Tt])he air (?:here |around you |inside |outside |in here )?(?:is|was|hangs|grows|feels|becomes) (?:\w+ly )?(?:thick|heavy|filled|rich|alive|laden|dense|redolent|permeated) with "
    r"(?:the |a )?(?:[\w-]+ ){0,2}?(?:scents?|smells?|aromas?|stench|odors?|fragrances?|tang|reek) of (?P<of>[^.;!?“”\"]+)"
)
_AND_A_SOUND = re.compile(
    r",? and (?:the |a )(?P<how>(?:[\w-]+ ){0,2}?)(?P<what>sounds?|murmurs?|hum|clatter|echo(?:es)?|whispers?|noise) of "
)
_PALPABLE = re.compile(
    r"^\W*(?:the|a|an) (?:\w+ )?(?:tension|unease|anticipation|urgency|silence|fear)(?: (?:in the (?:air|room|inn|hall|tavern|square)|between (?:you|them)[^.!?]{0,30}|here|around you))? "
    r"(?:is|was|hangs|feels|grows|becomes) (?:\w+ )?(?:palpable|thick|heavy|tangible)\b[^.!?;“”\"]*[.!?;]?\s*$|"
    r"^\W*the air (?:\w+ ){0,2}?(?:is|feels|grows|hangs) (?:\w+ )?(?:thick|heavy|charged|electric) with (?:\w+ )?(?:tension|anticipation|unease|expectation|suspicion|fear)\b[^.!?;“”\"]*[.!?;]?\s*$",
    re.I,
)
# The same, hung on to the end of a sentence: “You trudge along the road, the air thick with an unspoken tension.”
_HUNG_ON = re.compile(
    r",? (?:with )?the air (?:\w+ly )?(?:thick|heavy|charged|laden|electric|alive) with (?:an? |the )?(?:\w+ )?(?:tension|anticipation|unease|expectation|suspicion|fear|dread|foreboding)(?=[,.;!?])"
)
_SMELLING = re.compile(
    r"\bthe air (?:\w+ly )?(?:thick|heavy|filled|rich|laden|dense) with (?:the |a )?(?:[\w-]+ ){0,2}?(?:scents?|smells?|aromas?|stench|odors?) of "
)
_FINDS_YOU = re.compile(
    r"(?<!will )(?<!may )(?<!can )(?<!could )(?<!might )(?<!would )\b(?P<y>[Yy])ou (?:now |once again |soon |suddenly )?find yourself (?!(?:an?|some|something|somewhere|another|one)\b)"
)


def _smells(found: re.Match[str]) -> str:
    of = found["of"]
    if heard := _AND_A_SOUND.search(of):
        there = "there are" if heard["what"].endswith("s") else "there's"
        of = f"{of[: heard.start()]}, and {there} the {heard['how']}{heard['what']} of {of[heard.end() :]}"
    return f"{'It' if found['the'] == 'T' else 'it'} smells of {of}"


def _plain(told: str) -> str:
    told = _SMELLING.sub("the air smelling of ", _HUNG_ON.sub("", _THICK.sub(_smells, told)))
    return _FINDS_YOU.sub(lambda found: f"{found['y']}ou’re ", told)


def plain_air(text: str) -> str:
    """Nothing that is said aloud is touched, and nothing is left out."""
    return "".join(
        one if at % 2 else _plain(one)
        for at, one in enumerate(re.split(r"([“\"][^“”\"]*(?:[”\"]|$))", text))
    )


class PlainAir:
    """The same while the scene is being written, a sentence at a time. A sentence that only says that there is
    tension is left out, unless it's the first."""

    def __init__(self) -> None:
        self._waiting = ""
        self._open = False  # somebody is speaking
        self._begun = False

    def feed(self, piece: str) -> str:
        self._waiting += piece
        ends = [found.end() for found in _SENTENCE.finditer(self._waiting)]
        ends += [found.end() for found in re.finditer(r"\n+(?=.)", self._waiting)]
        if not ends:
            return ""
        cut = max(ends)
        ready, self._waiting = self._waiting[:cut], self._waiting[cut:]
        return self._shown(ready)

    def rest(self) -> str:
        left, self._waiting = self._waiting, ""
        return self._shown(left)

    def _shown(self, ready: str) -> str:
        out = ""
        at = 0
        for end in [*(found.end() for found in re.finditer(r"(?<=[.!?”\"])\s+", ready)), len(ready)]:  # fmt: skip
            one, at = ready[at:end], end
            if not one:
                continue
            was_open = self._open
            for mark in re.findall(r"[\"“”]", one):
                self._open = {"“": True, "”": False}.get(mark, not self._open)
            if was_open or self._open:
                out += one
            elif self._begun and _PALPABLE.match(one.strip()):
                out += "\n\n" if "\n" in one and not out.endswith("\n") else ""
            else:
                out += plain_air(one)
            self._begun = self._begun or bool(one.strip())
        return out


_HALF = re.compile(
    r"(?P<half>(?:^|(?<=[.!?”\"] )|(?<=\n))(?:As|While|When|Although|Though|Before|After) (?!always|ever|usual|if|for|soon)[^.,;!?“”\"\n]{12,120}?)\.(?P<gap> )(?P<next>(?:You|The|A|An|He|She|They|It|Your|His|Her|Their|There)\b)"
)
_HAS_A_VERB = re.compile(
    r"\b(?:is|are|was|were|has|have|do(?:es)?|goes|go|\w{3,}(?:s|ed))\b(?! of\b)", re.I
)


def whole_again(text: str) -> str:
    """“As the storm continues to rage. You can feel …”: what stood between has been struck out, and left half a sentence."""

    def joined(found: re.Match[str]) -> str:
        if not _HAS_A_VERB.search(found["half"]):
            return found.group(0)
        return f"{found['half']}, {found['next'][0].lower()}{found['next'][1:]}"

    return _HALF.sub(joined, text)

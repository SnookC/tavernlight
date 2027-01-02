"""At a good table a letter is handed over, and not only read out. Whatever is written down in a scene (on paper, on a board, in stone) is kept word
for word: it's shown as what it is, it can be read again in the journal, and it says the same thing the second time."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Turn
from dndllm26.game.stories.handouts import OURS, key_of

MOST = 60  # shown in the journal
SCENES = 1500

_KINDS: tuple[tuple[str, str], ...] = (
    ("stone", r"inscription|plaque|tomb(?:stone)?|gravestone|headstone|altar|statue|pillar|archway?|pedestal|obelisk|monument|milestone|medallion|ring|blade|hilt|locket|coin|button|bell|bracelet|runes?|stone|lintel|keystone"),
    ("sign", r"sign(?:post|board)?|poster|notice|placard|board|banner|handbill|wanted poster|label|crate|barrel|flag|door|gate|wall|plank|shutters?"),
    ("page", r"journal|diary|ledger|log ?book|books?|pages?|entry|entries|tome|manuscript|register|contract|lists?|recipe|bill|receipt|notebook|treaty|charter|will|script|verse|poem|prophecy"),
    ("card", r"card|ticket|tag|token|pass|calling card|invitation"),
    ("map", r"maps?|charts?|margin"),
    ("letter", r"letters?|notes?|messages?|parchment|scrolls?|scraps?|slips?|envelope|missive|papers?|address|postscript|telegram|summons|reply"),
)  # fmt: skip
_NOUN = re.compile(rf"\b(?P<noun>{'|'.join(words for _kind, words in _KINDS)})\b", re.I)
_WRITTEN = (
    r"(?:reads?|reading|written|scrawled|scribbled|carved|etched|engraved|inscribed|painted|chalked|stamped|printed|embroidered|scratched|penned|marked|(?:bears?|bearing|with|in) the (?:\w+ )?(?:words?|inscription|line|name|message)|"
    r"(?:the|these|those|two|three|four|following|single|few) (?:\w+ )?(?:words|lines|line|word)|it says|states|declares|announces|titled|labell?ed|signed)"
)
_ALL = "|".join(words for _kind, words in _KINDS)
_SAYS = rf"(?:{_ALL})\b[^.!?“”\"\n]{{0,40}}\b(?:says|said|announces)"
# “a note attached to the crate: “Brock Larkin, take the lantern.””
_COLON = (
    rf"\b(?:an?|another|one|single) (?:[\w-]+ ){{0,4}}(?:{_ALL})"
    r"(?: (?:attached|pinned|tacked|nailed|tied|stuck|glued|left|folded|tucked|slipped|hanging|lying|on|in|from|beside|under|above|with|to|at)\b[^.!?“”\"\n]{0,50})?:\s*(?=[“\"])"
)
_IT_READS = re.compile(
    rf"(?P<lead>(?:^|(?<=[.!?”\"]\s)|(?<=\n))[^.!?“”\"\n]*?(?:\b(?:{_WRITTEN}|{_SAYS})\b[^.!?“”\"\n]{{0,60}}?[:,]?\s*|{_COLON}))(?P<open>[“\"])(?P<text>[^“”\"]{{6,900}})[”\"]",
    re.I,
)
_QUOTED = re.compile(r"[“\"](?P<text>[^“”\"]{6,900})[”\"]")
_SPOKEN = re.compile(
    r"\b(?:he|she|they|who|you|and) (?:\w+ly )?(?:says?|said|asks?|asked|reads? (?:it )?aloud|mutters?|whispers?|replies|adds|murmurs?|shouts?|calls?)\b[^“”\"]{0,40}$",
    re.I,
)
# A storyteller who forgot to close the quotation marks: that's the scene going on, and no letter.
_TELLING = re.compile(r"\b(?:as )?you (?:finish|notice|find|pull|see|open|feel|hear|step|turn|look|read|pick|reach)\b", re.I)  # fmt: skip
_THE_WORDS = re.compile(r",? ?(?:\band )?[^,]{0,60}\b(?:is|are|stands?|runs?) (?:the|these|this|those) (?:\w+ )?(?:words?|lines?|message)$", re.I)  # fmt: skip
_ONLY_THAT = re.compile(
    r"[,;]? ?(?:\b(?:which|that|and it|it)\b )?\b(?:simply |only )?(?:reads?|says?|announces|is)$",
    re.I,
)
_SIGNED = re.compile(r"[\s,]*(?:[—–]|--|\s-)\s*(?P<who>[A-Z][\w.’' ]{0,40}?)\.?\s*$")
# Something can be written on these, but what hangs there is what's read.
_SURFACE = re.compile(r"crate|barrel|flag|door|gate|wall|plank|shutters?|altar|statue|pillar|archway?|pedestal|lintel|stone|ring|blade|hilt|bell|envelope|margin", re.I)  # fmt: skip
# “in letters worn smooth”: those are of the alphabet.
_ABC = re.compile(
    r"\b(?:in|of) (?:[\w-]+ ){0,3}letters\b|\bletters (?:worn|cut|carved|as|a|half|burned|of)\b",
    re.I,
)


@dataclass(frozen=True, slots=True)
class Paper:
    kind: str
    noun: str
    text: str
    signed: str = ""
    raw: str = ""  # as it stands between the quotation marks
    where: str = ""
    called: str = ""

    @property
    def title(self) -> str:
        if self.called:
            return self.called
        if self.noun == "margin":
            return "In the margin"
        return f"{'An' if self.noun[0] in 'aeiou' else 'A'} {self.noun}"


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _what(lead: str, before: str) -> tuple[str, str]:
    """(kind, noun): the last thing that's spoken of before the words begin."""
    for where in (_ABC.sub(" ", lead), _ABC.sub(" ", before)):
        found = list(_NOUN.finditer(where))
        if not found:
            continue
        # “the note on the tree”, “a card pinned to the door”: what it's on is not what it is.
        papers_first = [one for one in found if _kind_of(one["noun"]) in {"letter", "card", "page"}]
        first = (papers_first or [one for one in found if not _SURFACE.fullmatch(one["noun"])] or found)[-1 if not papers_first else 0]  # fmt: skip
        noun = first["noun"].casefold()
        single = noun if noun in {"runes"} else re.sub(r"(?<=[a-z]{3})s$", "", noun).replace("entrie", "entry")  # fmt: skip
        return _kind_of(noun), single
    return "", ""


def _kind_of(noun: str) -> str:
    return next((kind for kind, words in _KINDS if re.fullmatch(words, noun, re.I)), "")


def _where(told: str, lead: str, start: int, noun: str) -> str:
    """The sentence that it turned up in: “You spot a note tacked to a nearby tree.”"""
    for where in (lead, told[max(0, start - 200) : start]):
        for one in reversed(re.split(r"(?<=[.!?”\"])\s+|\n+", where)):
            if re.search(rf"\b{re.escape(noun)}s?\b", one, re.I) and 12 < len(one) < 180:
                plain = one.strip().rstrip(":, ")
                short = _THE_WORDS.sub("", plain)
                plain = _ONLY_THAT.sub("", short if len(short.split()) >= 5 else plain).rstrip(
                    ",. "
                )
                return f"{plain}." if len(plain.split()) >= 5 else ""
    return ""


@lru_cache(maxsize=4096)
def written_in(told: str) -> tuple[Paper, ...]:
    """Everything in a scene that stands written somewhere, in its own words."""
    found_: list[Paper] = []
    for quoted in _QUOTED.finditer(told):  # the letters of our own adventures
        ours = OURS.get(key_of(quoted["text"]))
        if ours is not None:
            text = quoted["text"]
            if ours.signed:
                text = text.removesuffix(f"—{ours.signed}").rstrip()
            noun = ours.title.split()[-1].casefold()
            found_.append(Paper(ours.kind, noun, text, ours.signed, quoted["text"], "", ours.title))
    for found in _IT_READS.finditer(told):
        lead = found["lead"]
        if _SPOKEN.search(lead):
            continue
        kind, noun = _what(lead, told[max(0, found.start() - 160) : found.start()])
        text = found["text"].strip().strip(",")
        if not kind or len(text.split()) < 2 or _TELLING.search(text):
            continue
        signed = _SIGNED.search(text)
        who = signed["who"].strip() if signed and len(signed["who"].split()) <= 4 else ""
        if who and signed:
            text = text[: signed.start()].rstrip(" ,")
        if len(text.split()) >= 2 and all(_plain(text) != _plain(one.text) for one in found_):
            where = _where(told, lead, found.start(), noun)
            found_.append(Paper(kind, noun, text, who, found["text"], where))
    return tuple(found_[:3])


def _told(session: Session, campaign_id: int) -> list[tuple[int, Paper]]:
    """From the story itself, newest first: what was taken back or told again is gone with it."""
    rows = session.exec(
        select(Turn.id, Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
        .limit(SCENES)
    ).all()
    had: set[str] = set()
    kept: list[tuple[int, Paper]] = []
    for turn, content in rows:
        for one in reversed(written_in(content)):
            if (plain := _plain(one.text)) not in had:
                had.add(plain)
                kept.append((turn or 0, one))
        if len(kept) >= MOST:
            break
    return kept[:MOST]


def papers(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """For the journal, newest first; `turn` is the scene that it stands in."""
    return [
        {"turn": turn, "kind": one.kind, "title": one.title, "text": one.text, "signed": one.signed, "raw": one.raw, "where": one.where}
        for turn, one in _told(session, campaign_id)
    ]  # fmt: skip


def for_the_gm(session: Session, campaign_id: int) -> tuple[tuple[str, str], ...]:
    """(what it is, its words), newest first."""
    return tuple(
        (one.noun, one.text + (f" —{one.signed}" if one.signed else ""))
        for _turn, one in _told(session, campaign_id)[:12]
    )


_LOOKS = re.compile(
    r"\b(?:re-?read|read|look (?:at|over)|study|examine|inspect|check|unfold|take out|show|go over)\b",
    re.I,
)


def same_words(action: str, known: Sequence[tuple[str, str]]) -> str:
    """For the storyteller, when something is read again."""
    if not _LOOKS.search(action):
        return ""
    for noun, text in known:
        if re.search(rf"\b{re.escape(noun)}s?\b", action, re.I):
            return (
                f"The {noun} has been read before, and it still says, word for word: “{text}” If it's that one, quote it just so, and go on to what the hero hadn't thought about: "
                "the hand, the paper, what's missing. If the move means another one, write another one."
            )
    return ""

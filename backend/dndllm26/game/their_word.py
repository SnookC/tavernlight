"""“If you can keep Thaddeus calm till morning, I'll pay you ten gold pieces.” The player remembers that, plays the whole
room quiet, and gets a grateful nod: three scenes later the storyteller has forgotten it. Here it's written down."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.coins import numbers_in
from dndllm26.game.said_before import who_says_what
from dndllm26.game.types import Word

TURNS = 40  # how far back a word still counts
MOST = 40  # gold for each level: more than that was only ever talk
_COIN = r"(?:gold|silver|platinum)(?: (?:pieces?|coins?|crowns?))?|gp|sp"
_SUM = re.compile(rf"(?P<sum>(?:[\w,’'-]+\s+){{1,4}}?)(?P<coin>{_COIN})\b", re.I)
_PROMISES = re.compile(
    r"(?:['’]ll|\b(?:will|would|can|could|shall)) (?:\w+ ){0,2}?(?:pay|give|offer|make it worth)\b|\b(?:is|are|['’]s) yours\b|\bin it for you\b|"
    r"\bfor (?:you|whoever|anyone|anybody|the (?:one|person|man|woman))\b[^.!?]{0,40}\b(?:who|if|when|once)\b|\bif you(?:['’]ll| can| could| would| bring| find| get| keep| help)?\b",
    re.I,
)
_A_PRICE = re.compile(r"\b(?:cost|costs|price|charge|owe|owes|fee|pay me|give me|hand over|buy|sell|sold|rent|a night|per night|apiece|each)\b", re.I)  # fmt: skip
_PAYS = re.compile(
    r"\b(?:count(?:s|ing)?|hand(?:s|ing)?|press(?:es|ing)?|slid(?:es|ing)|drop(?:s|ping)?|giv(?:es|ing)|toss(?:es|ing)?|pass(?:es|ing)?|"
    r"push(?:es|ing)?|pays?|paid|plac(?:es|ing)|here(?:['’]s| is| are)|take)\b",
    re.I,
)
_WANTS_IT = re.compile(
    r"\b(?:(?:my|the|our) (?:pay|payment|reward|money|fee|coins?)|what (?:you|she|he|they) (?:promised|owes?)|as (?:promised|agreed)|(?:you|she|he|they) promised|were promised|"
    r"(?:it['’]s|it is|that['’]s|the (?:job|work) is) done|did (?:what|as) you asked|collect|pay me)\b",
    re.I,
)


def _promise(words: str, level: int) -> tuple[str, str]:
    """The sum and the sentences around it, or two times ''."""
    lines = re.split(r"(?<=[.!?])\s+", words)
    for at, line in enumerate(lines):
        for found in _SUM.finditer(line):
            numbers = numbers_in(found["sum"])
            if len(numbers) != 1 or _A_PRICE.search(line):
                continue
            around = " ".join(lines[max(0, at - 1) : at + 1])
            if not _PROMISES.search(around):
                continue
            count = max(numbers)
            worth = count / 10 if found["coin"].casefold().startswith("s") else count
            if worth > MOST * max(1, level):
                continue
            number = next(word for word in found["sum"].split() if numbers_in(word))
            tail = found["sum"][found["sum"].index(number) :].strip()
            return f"{tail} {found['coin']}", around
    return "", ""


def _has_paid(scene: str, pay: str) -> bool:
    count = numbers_in(pay)
    return any(
        _PAYS.search(line) and count <= numbers_in(line) and re.search(_COIN, line, re.I) and not _PROMISES.search(line)
        for line in re.split(r"(?<=[.!?])[\"”]?\s+", scene)
    )  # fmt: skip


def words_given(turns: Iterable[tuple[str, str]], names: Sequence[str], level: int = 1) -> tuple[Word, ...]:  # fmt: skip
    """`turns` are (speaker, what it says), the oldest first. Who promised the hero coin and hasn't paid it."""
    open_: dict[str, Word] = {}
    for speaker, content in turns:
        if speaker == "Roll" and ": success" in content:
            open_ = {who: Word(one.who, one.pay, one.said, True) for who, one in open_.items()}
        if speaker != "DM":
            continue
        open_ = {who: one for who, one in open_.items() if not _has_paid(content, one.pay)}
        said: dict[str, list[str]] = {}
        for who, words in who_says_what(content, names):
            said.setdefault(who, []).append(words)
        for who, lines in said.items():
            pay, around = _promise(" ".join(lines), level)
            if pay and not _has_paid(content, pay):
                before = open_.get(who)
                open_[who] = Word(who, pay, around, before.earned if before else False)
    return tuple(open_.values())


def from_the_story(
    session: Session, campaign_id: int, names: Sequence[str], level: int
) -> tuple[Word, ...]:
    rows = session.exec(
        select(Turn.speaker, Turn.content)
        .where(Turn.campaign_id == campaign_id)
        .order_by(Turn.created_at.desc(), Turn.id.desc())  # type: ignore[attr-defined, union-attr]
        .limit(TURNS)
    ).all()
    return words_given(reversed(rows), names, level) if names else ()


def hero_level(party: Sequence[Character]) -> int:
    return max((one.level for one in party), default=1)


def asks_for_it(action: str, words: Sequence[Word]) -> bool:
    """ "Ask Elara for the ten gold pieces she promised": nobody has to be won over for that."""
    from dndllm26.game.jobs import is_called

    return bool(_WANTS_IT.search(action)) and any(
        is_called(one.who, action) or len(words) == 1 for one in words
    )


def their_word_line(action: str, words: Sequence[Word], last_scene: str, *, won: bool | None = None) -> str:  # fmt: skip
    """For the storyteller, when the one who gave their word is there and it may be time to keep it."""
    from dndllm26.game.jobs import is_called

    if won is False:
        return ""
    wants = bool(_WANTS_IT.search(action))
    for one in words:
        there = is_called(one.who, action) or is_called(one.who, last_scene)
        if not there or not (won or one.earned or wants):
            continue
        return (
            f"{one.who} gave the hero their word: “{one.said}” That hasn't been paid. If what {one.who} asked for is done, with this move or an earlier one, "
            f"{one.who} keeps that word in this scene without being asked: {one.pay}, all of it, put into the hero's hand, and a word about what it's for. "
            + (
                "If it isn't done yet, they say plainly what is still missing."
                if wants
                else "If it isn't done yet, no coin changes hands and nobody speaks of it."
            )
        )
    return ""

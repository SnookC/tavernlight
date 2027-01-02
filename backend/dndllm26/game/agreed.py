"""“I accept,” said the dwarf, and got a key and ten gold pieces. Four moves later he said good evening to the same farmer, who asked whether he'd
keep an eye on the scarecrows, for twenty gold pieces, and handed him the key. What's agreed is agreed."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re

from sqlmodel import Session, select

from dndllm26.db.models import Turn
from dndllm26.game.said_before import who_says_what

TURNS = 40
MOST = 3
_YES = re.compile(
    r"\b(?:i accept|i agree|agreed|it['’]s a deal|(?:we|you) have a deal|deal[,.!]|count me in|i['’]m in\b(?! (?:the|a|my))|you have my word|i promise|very well|gladly|consider it done|"
    r"(?:i|we)(?:['’]ll| will) (?:\w+ )?(?:help|do it|do that|do what|keep|stay|take (?:it|the job|this|your)|find|bring|go|look (?:into|after|for)|see to|guard|watch|deal with|stop|get|fetch|try))\b|"
    r"^\W*(?:yes|aye|sure|of course|all right|okay)\b",
    re.I,
)
_NOT_YET = re.compile(
    r"\b(?:if you|only if|unless|think about it|maybe|perhaps|not (?:yet|now|today)|later|first tell|but first|no\b|never)\b|\?",
    re.I,
)
_ASKS = re.compile(
    r"\b(?:i need|we need|needs? (?:you|someone|somebody|help)|will you|would you|could you|can you|help (?:me|us)|please|i['’]ll pay|i will pay|i['’]ll give|find|bring|keep|stop|look into|find out|"
    r"get rid|stay)\b",
    re.I,
)
_LONG = 220


def _gist(words: str) -> str:
    lines = re.split(r"(?<=[.!?])\s+", " ".join(words.split()))
    kept = [one for one in lines if _ASKS.search(one)] or lines[:1]
    text = " ".join(kept)
    return text if len(text) <= _LONG else text[:_LONG].rsplit(" ", 1)[0] + " …"


def agreements(
    turns: Iterable[tuple[str, str]], names: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    """(who, what they had asked for) for everything the hero has said yes to. `turns`: (speaker, text), the oldest first."""
    from dndllm26.game.jobs import is_called

    asked: dict[str, str] = {}  # in the last scene
    found: dict[str, str] = {}
    for speaker, content in turns:
        if speaker == "DM":
            said: dict[str, list[str]] = {}
            for who, words in who_says_what(content, names):
                said.setdefault(who, []).append(words)
            asked = {who: _gist(" ".join(lines)) for who, lines in said.items() if _ASKS.search(" ".join(lines))}  # fmt: skip
        elif speaker == "Player" and asked and _YES.search(content) and not _NOT_YET.search(content):  # fmt: skip
            who = next((one for one in asked if is_called(one, content)), list(asked)[-1])
            found.pop(who, None)
            found[who] = asked[who]
    return tuple(found.items())[-MOST:]


def from_the_story(
    session: Session, campaign_id: int, names: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    rows = session.exec(
        select(Turn.speaker, Turn.content)
        .where(Turn.campaign_id == campaign_id)
        .order_by(Turn.created_at.desc(), Turn.id.desc())  # type: ignore[attr-defined, union-attr]
        .limit(TURNS)
    ).all()
    return agreements(reversed(rows), names) if names else ()


def agreed_line(action: str, agreed: Sequence[tuple[str, str]], last_scene: str) -> str:
    """For the storyteller, when somebody is there to whom the hero has said yes."""
    from dndllm26.game.jobs import is_called

    for who, what in reversed(agreed):
        if is_called(who, action) or is_called(who, last_scene):
            return (
                f"{who} asked for this, and the hero has said yes already: “{what}” That's settled between them. {who} doesn't ask for it, explain it, offer it or haggle about it again, "
                "and hands nothing over a second time. Whatever they say now is new."
            )
    return ""

"""What people have told the hero, in their own words. Somebody who asked for help in the morning mustn't say "What do
you want, stranger?" in the evening, and a storyteller that reads only the last few scenes does just that."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re

from sqlmodel import Session, select

from dndllm26.db.models import Turn

SCENES = 120  # how far back they remember: the newest ones
LONGEST = 240  # letters of each
_QUOTE = re.compile(r"[“\"](?P<said>[^“”\"]+)(?:[”\"]|$)")
_SAYS = (
    r"(?:say|ask|repl|growl|whisper|murmur|mutter|call|shout|answer|add|grumble|snap|snarl|continue|explain|begin|grunt|"
    r"bark|sigh|laugh|chuckle|warn|demand|offer|admit|insist|hiss|greet|agree|respond|remark|announce|declare|speak|urge)\w*"
)
_AFTER = re.compile(
    rf"^\s*(?P<who>(?:[Tt]he |[Aa]n? )?[\w’'-]+(?: [\w’'-]+){{0,3}}?)\s+(?:\w+ly\s+)?{_SAYS}\b"
)
_WRITTEN = re.compile(
    r"\b(?:reads?|reading|signs?|words?|letters?|titled|called|addressed to|marked|written|inscription|note|known as)\W*(?:\w+\W+){0,3}$", re.I
)  # fmt: skip


def _parts(name: str) -> list[str]:
    """What somebody is called: the whole name, and each word of it that's written large."""
    return [name, *(one for one in name.split() if one[:1].isupper() and len(one) > 2 and one not in _TITLES)]  # fmt: skip


_TITLES = {"The", "Old", "Young", "Captain", "Mister", "Lady", "Lord", "Sir", "Mother", "Father", "Sister", "Brother", "Harbormaster", "Doctor"}  # fmt: skip


def _somebody_elses(before: str, name: str) -> bool:
    """ "Edmund Tallow says": his wife is called Tallow as well, and says nothing."""
    first = re.search(r"([A-Z][\w’'-]+) $", before)
    return bool(first) and first[1] not in _TITLES and first[1] not in name.split()


def _named(text: str, names: Sequence[str], *, first: bool = False) -> str:
    """Whoever is named last in it, or first."""
    found = [
        (one.start(), name)
        for name in names
        for part in _parts(name)
        for one in re.finditer(rf"\b{re.escape(part)}\b", text)
        if part == name or not _somebody_elses(text[: one.start()], name)
    ]
    return (min(found) if first else max(found))[1] if found else ""


def _subject(between: str, names: Sequence[str]) -> str:
    """Whom the last sentence before a quote is about: "A barmaid, Elara, stops by Kellen's table." is about Elara."""
    lines = [one for one in re.split(r"(?<=[.!?])\s+", between.strip()) if one]
    return _named(lines[-1], names, first=True) if lines else ""


def who_says_what(scene: str, names: Sequence[str]) -> list[tuple[str, str]]:
    """The lines of a scene with whoever speaks them. What the hero says isn't among them, and neither is a sign."""
    told: list[tuple[str, str]] = []
    last = ""  # whoever spoke or was named last
    for paragraph in scene.split("\n"):
        at = 0
        speaker = ""
        for quote in _QUOTE.finditer(paragraph):
            between = paragraph[at : quote.start()]
            at = quote.end()
            goes_on = (
                bool(told)
                and bool(speaker)
                and len(re.split(r"(?<=[.!?])\s+", between.strip())) == 1
            )
            named = "" if goes_on else _subject(between, names) or _named(between, names)
            last = named or last
            tag = _AFTER.match(paragraph[quote.end() :])
            if tag and quote["said"].rstrip().endswith(".") and tag["who"][:1].isupper():
                tag = None  # “Come in.” Agnes sighs: that's what Agnes does while somebody else speaks
            if tag and tag["who"].casefold().split()[0] == "you" or re.search(rf"\byou (?:\w+ly )?{_SAYS}\b[^.]*$", between, re.I):  # fmt: skip
                speaker = ""
                continue
            if _WRITTEN.search(between) or len(quote["said"].split()) < 4:
                continue
            by = _named(tag["who"], names) if tag else ""
            speaker = by or named or speaker or last
            last = speaker
            if speaker:
                told.append((speaker, " ".join(quote["said"].split())))
        last = _named(paragraph[at:], names) or last
    return told


def remembered(scenes: Iterable[str], names: Sequence[str]) -> tuple[tuple[str, tuple[str, ...]], ...]:  # fmt: skip
    """What everybody has said, from the first scene to the last: their first words, and their newest."""
    said: dict[str, list[str]] = {}
    for scene in scenes:
        lines: dict[str, list[str]] = {}
        for who, words in who_says_what(scene, names):
            lines.setdefault(who, []).append(words)
        for who, words in lines.items():
            said.setdefault(who, []).append(_short(" ".join(words)))
    return tuple((who, tuple(dict.fromkeys([words[0], *words[-2:]]))) for who, words in said.items())  # fmt: skip


def _short(words: str) -> str:
    if len(words) <= LONGEST:
        return words
    cut = words[:LONGEST]
    end = max(cut.rfind(mark) for mark in ".!?")
    return cut[: end + 1] if end > LONGEST // 3 else f"{cut.rsplit(' ', 1)[0]}…"


def from_earlier(session: Session, campaign_id: int, names: Sequence[str]) -> tuple[tuple[str, tuple[str, ...]], ...]:  # fmt: skip
    if not names:
        return ()
    rows = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(Turn.created_at.desc(), Turn.id.desc())  # type: ignore[attr-defined, union-attr]
        .limit(SCENES)
    ).all()
    return remembered(
        reversed(rows[1:]), names
    )  # the newest scene is in front of the storyteller anyway


def they_know_each_other(
    action: str, said: Sequence[tuple[str, tuple[str, ...]]], last_scene: str
) -> str:
    """For the storyteller: when the hero goes back to somebody, and when they go on talking."""
    from dndllm26.game.jobs import is_called

    names = [who for who, _ in said]
    now = dict(remembered([last_scene], names))
    lines = []
    for who, words in [one for one in said if is_called(one[0], action)][:2]:
        told = " … ".join(f"“{one}”" for one in dict.fromkeys([*words, *now.get(who, ())]))
        if who in now:
            lines.append(
                f"{who} has told the hero already: {told} None of that is said again. {who} goes further now, with a name, a place, a reason or "
                "a doubt that nobody has heard yet, or else says plainly that this is all they know."
            )
        else:
            lines.append(
                f"{who} has met the hero before and knows them. What {who} said then: {told} {who} goes on from there, as somebody who remembers "
                "it: no first greeting, no asking who they are or what they want, and not the same words again."
            )
    return " ".join(lines)

"""He or she: Captain Roz Tarn doesn't change from one day to the next. What the story has called
somebody is what they stay; for the people the game brings with it, the game knows."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from sqlmodel import Session, col, select

from dndllm26.db.models import Turn

LOOKED_AT = 160  # scenes back
MOST = 14

_HER = frozenset(
    "nan ottoline marget isolde roz celestine durra aurelia sunniva tansy ilse prewitt hesper benna "
    "yasmira mirela tilly orsolya".split()
)
_HIM = frozenset(
    "barnaby hob tam fenwick yusuf odo anselm hadrak aldous pol lucan serafin jory osgar ambrose dobbin "
    "corvin emeric".split()
)
_SPOKEN = re.compile(r"[\"“][^\"“”]*[\"”]")
_PRONOUN = re.compile(r"\b(he|him|his|himself|she|her|hers|herself)\b", re.I)
_OTHERS = re.compile(r"(?<![.!?] )(?<!^)\b[A-Z][a-z]{2,}\b")


def known_as(name: str) -> str:
    from dndllm26.game.job_list import MEN, WOMEN

    first = {word.casefold() for word in name.split()}
    if (
        name in WOMEN
        or first & _HER
        or re.match(r"(?:Mother|Lady|Dame|Mistress|Madame|Sister|Aunt|Queen)\b", name)
    ):
        return "she"
    if (
        name in MEN
        or first & _HIM
        or re.match(r"(?:Father|Lord|Sir|Mister|Brother|Uncle|King)\b", name)
    ):
        return "he"
    return ""


def told_as(name: str, scenes: Iterable[str]) -> str:
    """What the scenes call somebody: "he", "she", or "" when they don't say or don't agree."""
    votes = {"he": 0, "she": 0}
    parts = [one for one in name.split() if len(one) > 2 and one[0].isupper()]
    if not parts:
        return ""
    called = re.compile(rf"\b(?:{'|'.join(map(re.escape, parts))})\b")
    for scene in scenes:
        plain = _SPOKEN.sub(" ", scene)
        for found in called.finditer(plain):
            # "Grist hands Lena his hat": the hat is Grist's.
            begins = max(plain.rfind(mark, 0, found.start()) for mark in ".!?\n") + 1
            if re.search(r"\b(?!(?:The|As|When|While|But|And|Then|With|After|At|In)\b)[A-Z][a-z]{2,}|\b(?:he|she)\b",
                         plain[begins : found.start()]):  # fmt: skip
                continue
            after = plain[found.end() : found.end() + 90]
            word = _PRONOUN.search(after)
            # "Roz Tarn hands Tam his hat": somebody else stands in between.
            between = (
                [one for one in _OTHERS.findall(after[: word.start()]) if one not in parts]
                if word
                else []
            )
            if word and not between:
                votes["he" if word[1].casefold() in {"he", "him", "his", "himself"} else "she"] += 1
    most = max(votes, key=lambda key: votes[key])
    total = sum(votes.values())
    return most if total and votes[most] * 4 >= total * 3 else ""


def foes_line(foes: Sequence[str], scenes: Sequence[str]) -> str:
    """“Your bolt strikes the librarian's chest as he lunges”, and she had been a woman for three scenes."""
    said = []
    for name in dict.fromkeys(foes):
        what = name.split()[-1]
        votes = {"he": 0, "she": 0}
        for scene in scenes:
            for found in re.finditer(rf"\b{re.escape(what)}\b[^.!?;]{{0,80}}?\b(he|him|his|she|her|hers)\b", _SPOKEN.sub(" ", scene), re.I):  # fmt: skip
                votes["he" if found[1].casefold() in {"he", "him", "his"} else "she"] += 1
        word = known_as(name) or (
            max(votes, key=lambda one: votes[one]) if sum(votes.values()) and min(votes.values()) * 3 <= max(votes.values()) else ""
        )  # fmt: skip
        if word:
            said.append(f"{name} is a {'woman' if word == 'she' else 'man'}")
    return f"{', '.join(said[:4])}." if said else ""


def he_or_she(
    session: Session, campaign_id: int, names: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    """(name, "he" or "she") for the people the GM may bring in now."""
    wanted = [one for one in dict.fromkeys(name.strip() for name in names) if one[:1].isupper()][
        :MOST
    ]
    if not wanted:
        return ()
    scenes = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
        .limit(LOOKED_AT)
    ).all()
    found = ((name, known_as(name) or told_as(name, scenes)) for name in wanted)
    return tuple((name, word) for name, word in found if word)


def pronoun_line(known: Sequence[tuple[str, str]], *texts: str) -> str:
    """For the GM: the ones this move or the last scene has to do with."""
    told = " ".join(texts)
    here = [
        f"{name} is a {'woman' if word == 'she' else 'man'}" for name, word in known
        if any(re.search(rf"\b{re.escape(part)}\b", told) for part in name.split() if len(part) > 2 and part[0].isupper())
    ]  # fmt: skip
    return f"{', '.join(here[:6])}." if here else ""

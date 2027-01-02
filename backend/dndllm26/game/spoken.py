"""He, she or they: how people speak of the hero, and what they call them to their face. The player
says so once, and nobody says "sir" to Cora Thistledown again."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.core.errors import NotFoundError
from dndllm26.db.models import Character

KEY = "spoken_of"
WORDS = ("he", "she", "they")

_QUOTE = re.compile(r"“[^”]*”|\"[^\"]*\"")
# What a title for a man is for a woman, and for somebody who wants neither.
_TO_HER = {
    "sir": "madam", "milord": "milady", "m'lord": "m'lady", "my lord": "my lady", "lad": "lass",
    "laddie": "lassie", "young man": "young lady", "good man": "good woman", "my boy": "my girl",
    "mister": "miss",
}  # fmt: skip
_TO_HIM = {
    **{hers: his for his, hers in _TO_HER.items()},
    "ma'am": "sir", "miss": "sir", "missy": "lad", "my good woman": "my good man",
}  # fmt: skip
_TO_THEM = dict.fromkeys([*_TO_HER, *_TO_HIM], "friend")
_ORDERS = re.compile(
    r"^[“\"](?:yes|no|aye|right away|at once|very good|as you wish),? "
    r"(?:sir|madam|ma'am|my lord|my lady|milord|milady)\b", re.I,
)  # fmt: skip


def spoken_of(resources_json: str | None) -> str:
    """ "he", "she", "they", or "" as long as nobody has said."""
    try:
        word = json.loads(resources_json or "{}").get(KEY, "")
    except ValueError:
        return ""
    return word if word in WORDS else ""


def set_spoken_of(session: Session, campaign_id: int, word: str) -> str:
    """How the hero of this story is spoken of from now on. "" takes it back."""
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None:
        raise NotFoundError("This story has no hero.")
    if word and word not in WORDS:
        raise ValueError("He, she or they.")
    sheet = json.loads(hero.resources_json or "{}")
    sheet.pop(KEY, None)
    hero.resources_json = json.dumps({**sheet, **({KEY: word} if word else {})})
    session.add(hero)
    session.commit()
    return word


def for_the_gm(name: str, word: str) -> str:
    first = name.split()[0] if name.strip() else "The hero"
    if word == "she":
        return f"{first} is a woman. People who don't know her name say madam or miss to her, never sir."
    if word == "he":
        return (
            f"{first} is a man. People who don't know his name say sir to him, never madam or miss."
        )
    if word == "they":
        return (
            f"{first} goes by 'they': people say 'they' and 'them', and friend or traveler, never sir, "
            "madam or miss."
        )
    return ""


# “Good sir, or ma'am,” said a clerk who could see who stood before him.
_EITHER = re.compile(
    r"\b(?:(?:good|kind|dear|my) )?(?:sir|ma['’]am|madam|miss|lady|lord),? or (?:(?:good|kind|dear|my) )?(?:sir|ma['’]am|madam|miss|lady|lord)\b",
    re.I,
)


def addressed_rightly(text: str, word: str) -> str:
    """ "Thank you, sir," said to a heroine. Only what is said to somebody's face is put right, and not
    what a guard answers an officer: "Yes, sir." """
    text = _EITHER.sub(lambda found: "Friend" if found[0][:1].isupper() else "friend", text)
    titles = {"she": _TO_HER, "he": _TO_HIM, "they": _TO_THEM}.get(word)
    if not titles:
        return text
    called = "|".join(sorted((re.escape(one) for one in titles), key=len, reverse=True))
    to_the_face = re.compile(
        rf"(?P<lead>(?:,|[“\"]|\b(?:you|please|thanks|welcome|excuse me|good (?:morning|day|evening|night)))\s*)"
        rf"\b(?P<title>{called})\b(?=\s*[,.!?;:—”\"-])", re.I,
    )  # fmt: skip

    def rightly(found: re.Match[str]) -> str:
        title = found["title"].replace("’", "'")
        said = titles[title.casefold()]
        return found["lead"] + (said.capitalize() if title[:1].isupper() else said)

    def quote(found: re.Match[str]) -> str:
        said = found.group(0)
        return said if _ORDERS.match(said) else to_the_face.sub(rightly, said)

    return _QUOTE.sub(quote, text)

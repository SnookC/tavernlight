"""A part of somebody else's business: "One share in the Silver Vein, please, and I want it in
writing." It earns like a place of the hero's own, as long as the hero has paid and the story says
it's theirs. What it brings is what was said, but never more than any other business for the price."""

from __future__ import annotations

import re

from sqlmodel import Session, select

from dndllm26.db.models import NpcMemory

_THING = (
    r"(?P<name>(?:(?:the|his|her|their|your|a|an) )?(?:[A-Z][\w'’-]*[a-z](?: (?:of |the )?(?=[A-Z]))?)+"
    r"(?: (?:mines?|works|company|mill|inn|bank|line|trade))?|"
    r"(?:the|his|her|their|your|a|an|this) (?:[a-z'’-]+ ){0,2}?(?:mines?|works|company|mill|inn|tavern|bank|brewery|"
    r"business|shop|ship|shipyard|quarry|foundry|trading house|vineyard|theater|theatre))"
)
_SHARE_IN = re.compile(
    r"\b(?P<much>(?:\w+[ -]){0,2}?)(?:(?:shares?|stake|partnership|interest)(?: in| of)|"
    r"(?:half|third|quarter|tenth) (?:of|in)|partner in) " + _THING
)
_PAYS_FOR = re.compile(
    r"\b(?:buy|purchase|pay|count|hand|give|put|here(?:'s| is| are)|take|deal|agree|invest|slide|push)\b",
    re.I,
)
# What the story says when it's done.
_IS_THEIRS = re.compile(
    r"\byou(?:'re| are)(?: now| officially)? (?:a )?(?:part(?:ner| of| owner)|shareholder|co-owner|owner)\b|"
    r"\byours\b|\byou(?:'ll| will) (?:receive|get|have|earn)\b|\bwelcome to the\b|\byour (?:new )?shares?\b|"
    r"\bshare(?:holder)? (?:certificate|details|papers)\b|\b(?:sign|seal|stamp)\w* (?:the|this|a|your) "
    r"(?:contract|document|papers?|parchment|deed|agreement)\b|\bnew (?:partner|shareholder)\b", re.I,
)  # fmt: skip
_NOT_DONE = re.compile(
    r"\b(?:not for sale|refuses? (?:to|the|your)|isn't enough|not enough|won't sell|think about it|come back (?:with|when)|"
    r"shakes (?:his|her|their) head|once you(?:'ve| have) (?:paid|the)|bring me)\b", re.I,
)  # fmt: skip
_A_WEEK = re.compile(
    r"\b(?P<sum>\d[\d,]*) (?:gold(?: pieces| coins)?|gp)\b[^.!?]{0,30}?\b(?:a|per|each|every) week\b",
    re.I,
)
_ORDINAL = (
    "",
    "Second ",
    "Third ",
    "Fourth ",
    "Fifth ",
    "Sixth ",
    "Seventh ",
    "Eighth ",
    "Ninth ",
    "Tenth ",
)
TROUBLES = (
    ("this week's money came short, with an apology where the number should be",
     "The manager pays himself first, and better than he says."),
    ("nobody will show you the books, and three people have three reasons",
     "The same shares have been sold twice, and the other buyer has found out too."),
    ("work has stopped, and the people who do it are standing outside with their arms folded",
     "They haven't been paid in a month. The money was sent; somebody on the way kept it."),
)  # fmt: skip


def share_in(action: str, told: str = "") -> str:
    """What the hero is buying a part of: "the Silver Vein". Empty when it's nothing of the kind."""
    for text in (action, told):
        if found := _SHARE_IN.search(text.replace("’", "'")):
            name = re.sub(r"^(?:his|her|their|your|a|an|this) ", "the ", found["name"].strip())
            words = [
                word if word in {"the", "of"} else word[:1].upper() + word[1:]
                for word in name.split()
            ]
            return " ".join(words)
    return ""


def weekly_from(told: str, before: str, paid: int, most: int) -> int:
    """What it brings a week: what they said, if that's no more than such money ever earns."""
    from dndllm26.game.coins import in_figures

    for text in (told, before):
        if said := _A_WEEK.search(in_figures(text)):
            return min(int(said["sum"].replace(",", "")), most)
    return most


def signed(action: str, told: str) -> bool:
    """The hero pays for a part of a business, and the story says that it's done."""
    told = told.replace("’", "'")
    return bool(_PAYS_FOR.search(action) and _IS_THEIRS.search(told) and not _NOT_DONE.search(told))


def title_for(thing: str, have: list[str]) -> str:
    """ "A Share in the Silver Vein", and the next one is "A Second Share in the Silver Vein"."""
    sold = sum(one.casefold().endswith(f"share in {thing}".casefold()) for one in have)
    return f"A {_ORDINAL[min(sold, len(_ORDINAL) - 1)]}Share in {thing}"


def who_sells(session: Session, campaign_id: int, text: str) -> str:
    """Whoever of the people the hero knows is in this scene, by full name."""
    low = text.casefold()
    known = session.exec(select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)).all()
    # "Mr. Goldvein" in the hero's own words is Hadrak Goldvein.
    found = [
        (at, name) for name in known if " " in name
        and (at := min((spot for part in (name, name.split()[-1])
                        if len(part) > 3 and (spot := low.find(part.casefold())) >= 0), default=-1)) >= 0
    ]  # fmt: skip
    return min(found)[1] if found else ""

"""“Use this,” says the man at the well, and hands over the fifty gold pieces before anybody has touched the well. The game pays when
the work is done, so the coins never reached the purse, and the story had told a player otherwise. Now he shows them."""

from __future__ import annotations

from collections.abc import Iterator
import re

from dndllm26.game.types import WorldSnapshot

_PAYS = re.compile(
    r"^(?P<title>.+?): (?P<who>[A-Z][^,:]*), .*?pays the hero (?P<pay>[\d,]+) gp when "
)
_WORDS = {
    5: "five", 10: "ten", 15: "fifteen", 20: "twenty", 25: "twenty-five", 30: "thirty", 35: "thirty-five", 40: "forty", 45: "forty-five", 50: "fifty",
    60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety", 100: "(?:a|one) hundred", 120: "(?:a|one) hundred and twenty", 150: "(?:a|one) hundred and fifty", 200: "two hundred",
}  # fmt: skip
_HANDS = r"(?P<verb>hands?|gives?|passes|slides|tosses|throws|presses|counts(?: out)?|pushes|offers|holds out)"
_TO_YOU = r"(?: (?:over|out|across))?(?: to)?(?: you)?(?: (?:over|now|quickly|gently|solemnly|gratefully))?"


def _not_done_yet(world: WorldSnapshot) -> Iterator[tuple[str, int]]:
    """Who pays what for work that can't be done yet: it was never agreed on, or the hero hasn't been near the place."""
    for who, _title, line in world.work_on_offer:
        if found := re.search(r"\bPays ([\d,]+) gp\b", line):
            yield who, int(found[1].replace(",", ""))
    for line in world.jobs:
        found = _PAYS.match(line)
        if found and found["title"] not in world.been_there:
            yield found["who"], int(found["pay"].replace(",", ""))


def only_shown(told: str, world: WorldSnapshot) -> str:
    """ "He hands you fifty gold pieces" is "He shows you fifty gold pieces"."""
    from dndllm26.game.jobs import is_called

    for who, pay in _not_done_yet(world):
        if not is_called(who, told):
            continue
        sum_ = rf"(?:{pay:,}|{pay}{f'|{_WORDS[pay]}' if pay in _WORDS else ''})"
        money = (
            rf"(?P<what>(?:(?:a|an|the|your|some|his|her|their) )?(?:[\w-]+ ){{0,3}}?(?:(?:pouch|purse|bag|stack|handful|jar)\b[^.!?;]{{0,40}}?)?\b{sum_} ?(?:gp|gold|coins)\b|"
            r"(?:(?:a|an|the|your|his|her|their) )(?:[\w-]+ ){0,2}?(?:pouch|purse|bag) (?:of|with|full of|filled with|containing|heavy with) (?:[\w-]+ )?(?:coins?|gold|money)\b)"
        )
        told = re.sub(
            rf"\b(?:presses|puts|drops|counts|places|lays|sets|pours|slips) {money} (?:in|into|onto|on) (?:your|the) (?:hands?|palms?|open hand)\b",
            r"shows you \g<what>", told, flags=re.I,
        )  # fmt: skip
        told = re.sub(rf"\b{_HANDS}{_TO_YOU} {money}", r"shows you \g<what>", told, flags=re.I)
    return told

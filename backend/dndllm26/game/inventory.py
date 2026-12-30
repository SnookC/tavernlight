"""Hero inventory: plain strings like "healing potion (3)" and "25 gp", with stacking and money.

Entries stay strings so saves, the vault, hero templates and the GM prompt keep working unchanged.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache
from collections.abc import Iterable, Sequence

COIN_VALUES = {"pp": 1000, "gp": 100, "ep": 50, "sp": 10, "cp": 1}
COIN_ORDER = ("pp", "gp", "ep", "sp", "cp")
_METALS = {"platinum": "pp", "gold": "gp", "electrum": "ep", "silver": "sp", "copper": "cp"}
_STARTING_COINS = {
    "Fighter": "10 gp",
    "Rogue": "15 gp",
    "Cleric": "15 gp",
    "Wizard": "10 gp",
    "Ranger": "10 gp",
    "Bard": "15 gp",
    "Barbarian": "10 gp",
    "Paladin": "15 gp",
    "Sorcerer": "10 gp",
    "Warlock": "10 gp",
    "Druid": "10 gp",
    "Monk": "5 gp",
}
_NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "a dozen": 12,
}  # fmt: skip
_COIN_WORDS = re.compile(
    r"\b(?:platinum|gold|electrum|silver|copper)\s+(?:pieces?|coins?)\b|\b(?:pp|gp|ep|sp|cp)\b"
)
_PURE_COIN = re.compile(
    r"^(?:(?P<metal>platinum|gold|electrum|silver|copper)(?:\s+(?:pieces?|coins?))?|(?P<abbr>pp|gp|ep|sp|cp))$"
)


_ONES = {
    word: n for n, word in enumerate(
        "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen".split(), start=1)
}  # fmt: skip
_TENS = {
    word: 10 * n for n, word in enumerate(
        "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)
}  # fmt: skip
_SUM_IN_WORDS = re.compile(
    rf"^(?P<sum>(?:(?:\d+|a|and|hundred|thousand|{'|'.join([*_ONES, *_TENS])})[ -]+)+)"
    r"(?=(?:platinum|gold|electrum|silver|copper|pp|gp|ep|sp|cp)\b)"
)


def _in_figures(name: str) -> str:
    """ "twelve thousand gold pieces" and "12,000 gold" are both "12000 gold"."""
    name = re.sub(  # "map of 1,000 isles" keeps its comma
        r"^\d{1,3}(?:,\d{3})+\b|(?<=\()\d{1,3}(?:,\d{3})+(?=\)$)",
        lambda sum_: sum_.group().replace(",", ""), name,
    )  # fmt: skip
    words = _SUM_IN_WORDS.match(name)
    if words is None or words["sum"].strip().isdigit():
        return name
    total, running = 0, 0
    for word in re.findall(r"\w+", words["sum"]):
        if word == "thousand":
            total, running = total + (running or 1) * 1000, 0
        elif word == "hundred":
            running = (running or 1) * 100
        elif word.isdigit():
            running += int(word)
        elif word not in {"a", "and"}:
            running += _ONES.get(word, _TENS.get(word, 0))
    return f"{total + running or 1} {name[words.end() :]}"


_NOT_MANY = {"canvas", "lens", "atlas", "chaos", "bias", "alas", "bagpipes", "scissors", "thieves"}
# "Five bales of canvas" from a story are five bolts of it at any market.
_BY_THE_LOT = (
    (re.compile(r"(?:bale|bolt|roll|bundle)s? of (?:\w+ )?(?P<good>canvas?|cotton|linen|silk)"), "bolt of {}"),
    (re.compile(r"(?:barrel|sack|crate|cask)s? of (?:\w+ )?(?P<good>salt)"), "barrel of {}"),
    (re.compile(r"(?:sack|bag|crate|bale)s? of (?:\w+ )?(?P<good>ginger|cinnamon|pepper)"), "bag of {}"),
    (re.compile(r"(?:box|sack|bag|crate)(?:es|s)? of (?:\w+ )?(?P<good>cloves?)"), "box of {}"),
    (re.compile(r"(?:bar|ingot)s? of (?:\w+ )?(?P<good>iron)"), "bar of {}"),
    (re.compile(r"(?:case|crate)s? of (?:\w+ )?(?P<good>wine)"), "case of fine {}"),
    (re.compile(r"(?:jar|crock)s? of (?:\w+ )?(?P<good>saffron)"), "jar of {}"),
    (re.compile(r"(?P<good>silver|gold) (?:bar|ingot)s?|(?:bar|ingot)s? of (?P<other>silver|gold)"), "{} bar"),
)  # fmt: skip


def _by_the_lot(name: str) -> str:
    for words, lot in _BY_THE_LOT:
        if found := words.fullmatch(name):
            good = found["good"] or found.groupdict().get("other") or ""
            return lot.format({"canva": "canvas", "clove": "cloves"}.get(good, good))
    return name


def _singular(name: str) -> str:
    head, _, last = name.rpartition(" ")
    if last.endswith("ies") and len(last) > 4:
        last = last[:-3] + "y"
    elif re.search(r"(?:s|x|ch|sh)es$", last):
        last = last[:-2]
    elif (
        last.endswith("s")
        and not last.endswith(("ss", "us", "is", "'s", "s'"))
        and last not in _NOT_MANY
        and len(last) > 3
    ):
        last = last[:-1]
    return f"{head} {last}" if head else last


def _key(name: str) -> str:
    return _singular(name.casefold())


@lru_cache(maxsize=4096)
def parse_entry(text: str) -> tuple[str, int] | None:
    """Split an entry into (name, amount). Coins come back as ("gp", 25) etc.

    Money with no stated amount ("some silver") returns None so it is never counted.
    """
    name = " ".join(text.strip().casefold().split())
    if not name:
        return None
    if "nine lives" in name:  # a sword's name, not a number of them
        found = parse_entry(name.replace("nine lives", "ninelives"))
        return (found[0].replace("ninelives", "nine lives"), found[1]) if found else None
    name = _in_figures(name)
    amount: int | None = None
    trailing = re.search(r"\s*(?:\((\d+)\)|[x×:]\s*(\d+))$", name)  # and "ornate key: 1"
    if trailing:
        amount = int(trailing.group(1) or trailing.group(2))
        name = name[: trailing.start()].strip()
    leading_count = False
    leading = re.match(r"^(\d+)\s+", name)
    if leading and amount is None:
        amount = int(leading.group(1))
        leading_count = True
        name = name[leading.end() :]
    else:
        for word, value in sorted(_NUMBER_WORDS.items(), key=lambda item: -len(item[0])):
            if name.startswith(word + " "):
                amount = amount or value
                leading_count = True
                name = name[len(word) + 1 :]
                break
    name = re.sub(r"^(?:the|some|of)\s+", "", name).strip()
    name = re.sub(r",? (?:valued|worth|priced)(?: at)?$", "", name)  # "jewels valued at" what?
    coin = _PURE_COIN.match(name)
    if coin:
        denomination = _METALS[coin["metal"]] if coin["metal"] else coin["abbr"]
        return None if amount is None else (denomination, amount)
    if _COIN_WORDS.search(name) or name in _METALS:
        return None
    if leading_count and amount and amount > 1:
        name = _singular(name)
    name = _by_the_lot(name)
    return (name, amount or 1) if name else None


def _format(name: str, amount: int) -> str:
    if name in COIN_VALUES:
        return f"{amount} {name}"
    return name if amount == 1 else f"{name} ({amount})"


def has_coins(items: Iterable[str]) -> bool:
    return any((parsed := parse_entry(item)) and parsed[0] in COIN_VALUES for item in items)


def starting_coins(character_class: str) -> str:
    return _STARTING_COINS.get(character_class, "10 gp")


def with_starting_coins(items: Sequence[str], character_class: str) -> list[str]:
    items = list(items)
    return items if has_coins(items) else [*items, starting_coins(character_class)]


def _spend(wallet: dict[str, int], denomination: str, amount: int) -> None:
    cost = amount * COIN_VALUES[denomination]
    if cost > sum(wallet[coin] * COIN_VALUES[coin] for coin in COIN_ORDER):
        for coin in COIN_ORDER:
            wallet[coin] = 0
        return
    others = sorted((coin for coin in COIN_ORDER if coin != denomination), key=COIN_VALUES.get)
    remaining = cost
    for coin in (denomination, *others):
        if remaining <= 0:
            break
        take = min(wallet[coin], math.ceil(remaining / COIN_VALUES[coin]))
        wallet[coin] -= take
        remaining -= take * COIN_VALUES[coin]
        if remaining < 0:
            change = -remaining
            for smaller in (c for c in ("gp", "sp", "cp") if COIN_VALUES[c] < COIN_VALUES[coin]):
                wallet[smaller] += change // COIN_VALUES[smaller]
                change %= COIN_VALUES[smaller]
            remaining = 0


def apply_inventory_changes(
    items: Sequence[str], gained: Sequence[str], lost: Sequence[str]
) -> list[str]:
    """Add what was gained and remove what was lost. Unknown losses change nothing."""
    slots: list[
        list
    ] = []  # [name, amount] for items; a single ["$coins", 0] marker keeps money's place
    wallet = dict.fromkeys(COIN_ORDER, 0)
    for entry in [*items, *gained]:
        parsed = parse_entry(entry)
        if parsed is None:
            continue
        name, amount = parsed
        if name in COIN_VALUES:
            wallet[name] += amount
            if not any(slot[0] == "$coins" for slot in slots):
                slots.append(["$coins", 0])
            continue
        existing = next((slot for slot in slots if _key(slot[0]) == _key(name)), None)
        if existing:
            existing[1] += amount
        else:
            slots.append([name, amount])
    for entry in lost:
        parsed = parse_entry(entry)
        if parsed is None:
            continue
        name, amount = parsed
        if name in COIN_VALUES:
            _spend(wallet, name, amount)
            continue
        existing = next((slot for slot in slots if _key(slot[0]) == _key(name)), None)
        if existing:
            existing[1] -= amount
    result: list[str] = []
    for name, amount in slots:
        if name == "$coins":
            result.extend(_format(coin, wallet[coin]) for coin in COIN_ORDER if wallet[coin] > 0)
        elif amount > 0:
            result.append(_format(name, amount))
    return result

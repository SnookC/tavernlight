"""“I will let you have it for a hundred and fifty,” said the smith, and handed the lute to a bard with fifteen gold pieces. Nobody paid, and two
scenes later she sold it for a hundred and seventy-five. What somebody names a price for costs that, and nobody gives five times the price of
a new lute for an old one."""

from __future__ import annotations

from collections.abc import Sequence
import re

from dndllm26.game.coins import _coin, numbers_in
from dndllm26.game.inventory import COIN_VALUES, parse_entry
from dndllm26.game.offers import _SUM

_QUOTE = re.compile(r"[“\"][^“”\"]*[”\"]")
_ASKS = re.compile(
    r"\b(?:let you have|sell (?:it|them|her|him|this|that|you)|(?:it|they)(?:['’]s| is|['’]re| are) yours? for|yours for|part with (?:it|them|her|him)|take (?:it|them) for|(?:that|it|they)(?:['’]ll| will) be|"
    r"(?:the )?price (?:is|would be|for you is)|costs?(?: you)?|i(?:['’]m| am)? ask(?:ing)?|for you,? (?:only |just )?|have (?:it|them) for|set you back)\b",
    re.I,
)
_BUYS_FROM_YOU = re.compile(
    r"\b(?:i(?:['’]ll| will| can| could|['’]d| would)|we(?:['’]ll| will| can)) (?:give|pay|offer) (?:you )?(?!it|them|this|that|the )|\bpay you\b|\boffer you\b|\bfor your\b",
    re.I,
)
_SEALED = re.compile(
    r"\b(?:(?:deal|bargain|sale|transaction|agreement) (?:is |has been )?(?:sealed|struck|done|concluded|closed|made)|(?:firm |warm )?handshake|shakes? (?:on it|hands|your hand)|sold\b|you (?:\w+ly )?(?:buy|purchase|agree)|"
    r"pleasure doing business|(?:it|they) (?:is|are) yours now)\b",
    re.I,
)
_WANTS_IT = re.compile(
    r"\b(?:buy|purchase|(?:i|we)(?:['’]ll| will)? take (?:it|them|one|two|the|this|that|both|all)|deal|done|agreed|sold|wrap (?:it|them) up|can(?:['’]t|not) (?:leave|go|do) without|must have (?:it|them|this|that)|i want (?:it|them|this|that|the))\b",
    re.I,
)
_FOR_NOTHING = re.compile(
    r"\b(?:gift|for free|free of charge|no charge|on the house|(?:pay|settle)(?: me| us| it)? (?:later|when|back|next|after|tomorrow|once)|on credit|owe (?:me|us)|when you can|in exchange|in return|trade (?:it|you)|as payment|instead of (?:coin|payment|gold)|keep (?:it|them))\b",
    re.I,
)
_HANDS_IT_OVER = (
    r"(?:hands?|gives?|pass(?:es)?|slides?|pushes|places?|lays?|puts?|presses|offers?|holds? out)"
)


def _worth(found: re.Match[str]) -> int:
    coin = {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}[found["coin"][0].casefold()]
    return max(numbers_in(found["count"]), default=0) * COIN_VALUES[coin]


def asked_for(told: str) -> int:
    """What somebody in the scene wants for the thing on the counter, in copper."""
    for quote in _QUOTE.findall(told):
        for sentence in re.split(r"(?<=[.!?])\s+", quote):
            asks = _ASKS.search(sentence)
            if not asks or _BUYS_FROM_YOU.search(sentence):
                continue
            sums = [one for one in _SUM.finditer(sentence) if _worth(one)]
            after = [one for one in sums if one.start() >= asks.start()]
            if after or sums:
                return _worth((after or sums)[0])
    return 0


def _in_coins(copper: int) -> list[str]:
    from dndllm26.game.market import _coins

    return list(_coins(copper))


def paid_for(
    said: str, told: str, gained: Sequence[str], lost: Sequence[str], purse: int, purse_says: str, name: str, before: str = ""
) -> tuple[list[str], list[str], str, str]:  # fmt: skip
    """What was handed over the counter with a price on it, and nobody has paid: (gained, lost, what's paid, a line for the player)."""
    from dndllm26.game.market import price_text

    kept, gone = list(gained), list(lost)
    if any((coin := _coin(one)) and coin[1] for one in gone) or _FOR_NOTHING.search(told):
        return kept, gone, "", ""
    bare = _QUOTE.sub(" ", told)
    agreed = bool(_SEALED.search(bare) or _WANTS_IT.search(said.replace("’", "'")))
    price = asked_for(told) or (asked_for(before) if agreed and not _FOR_NOTHING.search(before) else 0)  # fmt: skip
    things = [
        one
        for one in kept
        if _coin(one) is None
        and re.search(rf"\b{re.escape(_noun(one))}", told, re.I)
        and re.search(rf"\b{_HANDS_IT_OVER}\b[^.!?]{{0,60}}\b(?:{re.escape(_noun(one))}|it|them)", bare, re.I)
    ]  # fmt: skip
    if not price or not things:
        return kept, gone, "", ""
    what = " and ".join(things)
    if agreed and purse >= price:
        return kept, [*gone, *_in_coins(price)], price_text(price), ""
    kept = [one for one in kept if one not in things]
    if agreed:
        return kept, gone, "", (
            f"{name} hasn't got {price_text(price)} (the purse holds {purse_says}): no coin has changed hands, and the {what} stays where it was."
        )  # fmt: skip
    short = "" if purse >= price else f" The purse holds {purse_says}."
    return kept, gone, "", f"The {what} costs {price_text(price)}. Say that you take it, and it's yours.{short}"  # fmt: skip


def _noun(item: str) -> str:
    parsed = parse_entry(item)
    return (parsed[0] if parsed else item).split(" of ")[0].split()[-1].casefold().rstrip("s")


# --- And what somebody gives for a thing of the hero's ---------------------------------------------------------

_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()  # fmt: skip
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def in_words(number: int) -> str:
    if number < 20:
        return _ONES[number]
    if number < 100:
        return _TENS[number // 10] + (f"-{_ONES[number % 10]}" if number % 10 else "")
    if number < 1000:
        rest = number % 100
        return f"{_ONES[number // 100]} hundred" + (f" and {in_words(rest)}" if rest else "")
    return f"{number:,}"


_PAYS = re.compile(r"\b(?:give|pay|offer|hand|count|slide|press|pass|worth|bid)\w*\b", re.I)
MOST = 1.25  # of what a new one costs


def no_more_than_new(told: str, action: str, pack: Sequence[str]) -> str:
    """“She offers two hundred and fifty gold pieces for the lute”: a new one costs thirty-five, and so that's what she offers."""
    from dndllm26.game.market import stocked
    from dndllm26.game.offers import _for_a_deed, _mentioned, sold_to_the_hero

    entries = [parsed for raw in pack if (parsed := parse_entry(str(raw))) and parsed[0] not in COIN_VALUES]  # fmt: skip
    talked_of = _mentioned(action, entries)
    out, at = [], 0
    for end in [*(one.end() for one in re.finditer(r"(?<=[.!?;])[\"”]?\s+", told)), len(told)]:
        sentence, at = told[at:end], end
        named = _mentioned(sentence, entries)
        goods = named or talked_of
        sums = [one for one in _SUM.finditer(sentence) if _worth(one)]
        if (
            sums and len(goods) == 1 and _PAYS.search(sentence)
            and not sold_to_the_hero(sentence) and not _for_a_deed(sentence) and not _ASKS.search(sentence)
            and (entry := stocked(goods[0][0]))
        ):  # fmt: skip
            new = entry[1] * (goods[0][1] if re.search(r"\b(?:all|both|lot|every)\b", sentence, re.I) else 1) // max(1, entry[3])  # fmt: skip
            found = sums[-1]
            if new >= COIN_VALUES["gp"] and _worth(found) > MOST * new:
                gold = max(1, new // COIN_VALUES["gp"])
                written = in_words(gold) if not re.search(r"\d", found["count"]) else f"{gold:,}"
                coins = re.sub(r"^(?:platinum|silver|copper)", "gold", found["coin"], flags=re.I)
                sentence = f"{sentence[: found.start()]}{written} {coins}{sentence[found.end() :]}"
        talked_of = named or talked_of
        out.append(sentence)
    return "".join(out)

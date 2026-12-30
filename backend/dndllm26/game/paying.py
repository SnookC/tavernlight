"""Paying what is asked. When somebody has named a price and the hero pays it, that's a sale: no
check, and no second thoughts. And money the hero offered in vain stays in the purse."""

from __future__ import annotations

import re
from collections.abc import Sequence

from dndllm26.game.coins import _PAID_OVER, _WILL_PAY, _coin, _numbers_in, _quiet
from dndllm26.game.inventory import COIN_VALUES, parse_entry
from dndllm26.game.offers import _NO, _SUM
from dndllm26.game.types import CampaignContext

_PAYS = re.compile(
    r"\b(?:pay|buy|purchase|deal|agreed|i(?:'ll| will)? take (?:it|them|one|the|both)|"
    r"(?:hand|give|count|slide|put|toss|press|lay|set|place|press|drop)\b[^.!?]{0,30}\b(?:gold|silver|coppers?|coins?|gp|sp|cp))\b", re.I,
)  # fmt: skip
_TAKEN = re.compile(
    r"\b(?:takes?|pockets?|snatch(?:es)?|grabs?|keeps?|counts?|accepts?|steals?|gone|lighter)\b",
    re.I,
)


def _sums(text: str) -> list[int]:
    """The prices a text names, in copper."""
    coins = {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}
    return [
        max(_numbers_in(found["count"]), default=0)
        * COIN_VALUES[coins[found["coin"][0].casefold()]]
        for found in _SUM.finditer(text)
    ]


def price_paid(action: str, context: CampaignContext) -> int:
    """What the hero hands over when they pay just what was asked, in copper; 0 for anything else."""
    said = re.sub(r"\b(?:any|no) ?more\b", " ", action)
    if "?" in action.split("!")[0] or not _PAYS.search(action) or _NO.search(said):
        return 0
    if _OWED.search(said) and (owed := _owed(context)):
        # What somebody owes is talked of for days, and paying more than that settles it too.
        given = max(_sums(action), default=0)
        return given if owed <= given <= _held(context) else 0
    asked: list[int] = []
    for turn in [one for one in context.turns if one.speaker in {"DM", "GM"}][-2:]:
        for sentence in re.split(r"(?<=[.!?])[\"”]?\s+", turn.content):
            if not _WILL_PAY.search(sentence):  # that would be money for the hero
                asked += _sums(sentence)
    if not asked:
        return 0
    named = _sums(action)
    price = max((one for one in named if one >= min(asked)), default=0) if named else asked[-1]
    if named and price not in asked:
        return 0
    return price if price <= _held(context) else 0


_OWED = re.compile(r"\b(?:owes?|owed|owing|debts?|interest|fines?|dues)\b", re.I)


def _owed(context: CampaignContext) -> int:
    """The last sum somebody was said to owe, in copper."""
    for turn in reversed([one for one in context.turns if one.speaker in {"DM", "GM"}]):
        for sentence in reversed(re.split(r"(?<=[.!?])[\"”]?\s+", turn.content)):
            if _OWED.search(sentence) and (sums := _sums(sentence)):
                return max(sums)
    return 0


def settled_line(action: str, context: CampaignContext) -> str:
    """For the GM, when the hero pays just what was asked, or just what was owed."""
    if not price_paid(action, context):
        return ""
    return DEBT_LINE if _OWED.search(action) and _owed(context) else SOLD_LINE


def _held(context: CampaignContext) -> int:
    """The hero's purse, in copper."""
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    purse = [parse_entry(item) for item in hero.inventory] if hero else []
    return sum(one[1] * COIN_VALUES[one[0]] for one in purse if one and one[0] in COIN_VALUES)


def short_of_money(action: str, context: CampaignContext) -> str:
    """For the GM, when the player pays with money they don't have."""
    if "?" in action or not re.search(
        r"\bi (?:\w+ )?(?:pay|give|hand|count out|buy)\b", action, re.I
    ):
        return ""
    if re.search(r"\b(?:if|will|promise|later|owe)\b", action, re.I):
        return ""
    held, sums = _held(context), _sums(action)
    if not sums or max(sums) <= held:
        return ""
    gold = f"{held // 100:,} gp" if held >= 100 else "less than one gold piece"
    return (
        f"The hero doesn't have that much: the whole purse holds {gold}. It comes out while they are "
        "counting, nothing is bought and no coin changes hands, and whoever wanted the money says what "
        "they think of that."
    )


_OFFERS = re.compile(
    r"\b(?:you can (?:take|have)|i offer|i'll (?:pay|give|offer|make it)|my (?:offer|price) is|i named|let's say|"
    r"what about|how about|i can pay|for the lot|deal)\b|\bgold for\b|\bi (?:want|wish|would like|'d like) to buy\b", re.I,
)  # fmt: skip


def offers_too_much(action: str, context: CampaignContext) -> str:
    """For the GM, when the hero names a price that they couldn't put on the table today: 75,000 for the
    lease of the Mint, with 37,852 in the purse."""
    if short_of_money(action, context) or not _OFFERS.search(action.replace("’", "'")):
        return ""
    held, sums = _held(context), _sums(action)
    if not sums or max(sums) <= held:
        return ""
    return (
        f"The hero offers {max(sums) // 100:,} gp and has {held // 100:,} gp. They can agree on the price, or fix a "
        "day for it, but no coin and no paper changes hands in this scene: whoever sells wants to see the whole sum "
        "first, and says so."
    )


_BUYS = re.compile(
    r"\bi(?:(?:'d like to |'ll | )(?:\w+ly |then |also |go and |stop to |want to |would like to |will )?|"
    r" (?:\w+ ){0,4}?(?:go|walk|head|return|run|stop|visit)\b[^.!?]{0,60}? to )"
    r"(?:buy|purchase|order|pay for)\b(?P<what>[^.!?]{0,80})", re.I,
)  # fmt: skip


_NEEDS = re.compile(
    r"\b(?:i|we)(?:'d like| would like| need| want| could use|'m looking for| am looking for|'re looking for)\b"
    r"(?P<what>[^.!?]{0,80})|\bhow much (?:is|are|for|does)\b(?P<asked>[^.!?]{0,60})", re.I,
)  # fmt: skip


def price_to_name(action: str, context: CampaignContext) -> str:
    """For the GM, when the player buys something nobody has named a price for: nothing is free."""
    found = _BUYS.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'")))
    if found is None and (wish := _NEEDS.search(action.replace("’", "'"))):
        costs = _stocked(wish["what"] or wish["asked"] or "")
        return f"What things cost here: {', '.join(costs)}. Nobody asks more." if costs else ""
    if found is None or _sums(action) or context.world.just_sold or price_paid(action, context):
        return ""
    if re.search(
        r"\b(?:if|might|could|later|tomorrow|shop|stall|inn|tavern|business|brewery|baths?)\b",
        found["what"],
        re.I,
    ):
        return ""  # a plan, or a place to own: those have their own prices
    if stocked := _stocked(found["what"]):
        return f"The hero buys: {', '.join(stocked)}. Say that price as the coins change hands."
    return (
        "The hero buys something. Say what it costs as the coins change hands, at an everyday price: "
        "a loaf 2 cp, an ale 4 cp, a chunk of meat 3 sp, a good meal 8 sp, a bottle of fine wine 10 gp."
    )


def _stocked(what: str) -> list[str]:
    from dndllm26.game.market import STOCK, price_text

    said = what.casefold().replace("armour", "armor")
    return [
        f"{name} costs {price_text(price)}"
        for name, price, shelf, _bundle in STOCK
        if shelf != "Services" and re.search(rf"\b{re.escape(name.split(' (')[0])}\b", said)
    ]


DEBT_LINE = (
    "The hero pays exactly what was owed, so it is settled now, with no test and no new condition: whoever it "
    "was owed to takes the money, says in so many words that the debt is paid, and gives some proof of it."
)
SOLD_LINE = (
    "The hero pays exactly the price that was asked, so the sale goes through now, with no test and no "
    "new condition: the seller takes the money, hands over what was bought, and says one true and "
    "useful thing about it."
)


def not_taken(lost: Sequence[str], told: str) -> list[str]:
    """After a check that failed: money goes only if the scene shows somebody taking it."""
    scene = _quiet(told)
    if _PAID_OVER.search(scene) or (_TAKEN.search(scene) and re.search(r"\b(?:coins?|gold|purse|"
                                    r"money|silver)\b", scene, re.I)):  # fmt: skip
        return list(lost)
    return [item for item in lost if _coin(item) is None]


_SELLS = re.compile(
    r"\b(?:sell\w*|sold|pay (?:me )?for|worth|offer|fetch|valu(?:ed?|ation|ing)|apprais\w*|counter|give me for|interested in|"
    r"what (?:would|will|can) you (?:give|pay)|how much (?:for|are|is))\b", re.I,
)  # fmt: skip


def fair_offers(action: str, context: CampaignContext) -> str:
    """For the GM, when the hero shows things of theirs to a buyer: what those are worth, so that a rare
    scroll doesn't go for the price of a coat."""
    from dndllm26.game.gems import gem_worth
    from dndllm26.game.market import fair_price, price_text

    if not _SELLS.search(action) or context.world.just_sold:
        return ""
    said = re.sub(r"[^a-z' +]", " ", action.casefold())
    worth = []
    for hero in context.characters:
        for raw in hero.inventory:
            parsed = parse_entry(str(raw))
            if not parsed or parsed[0] in COIN_VALUES:
                continue
            name = parsed[0].casefold()
            if re.search(rf"\b{re.escape(name)}", said) and (
                price := fair_price(name) or gem_worth(name, hero.level) * 100
            ):
                worth.append(f"{name} {price_text(price)}" + (" each" if parsed[1] > 1 else ""))
    if not worth:
        return ""
    return (
        f"What a fair buyer gives for the hero's things: {'; '.join(worth[:5])}. Offers are near these "
        "sums. Whoever hasn't got that much says so, and who has."
    )

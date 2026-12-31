"""Buying and selling in the player's own words. "I buy six jars of saffron" costs what the market asks for
six jars of saffron: the storyteller, left alone, lets them go for thirty gold and buys them back for
four hundred and fifty."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import NamedTuple

from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError
from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game import trade_goods
from dndllm26.game.coins import _coin
from dndllm26.game.inventory import COIN_VALUES, parse_entry
from dndllm26.game.paying import _sums

_BUYS = re.compile(
    r"(?:\b(?:i|we|and|then|to|me)(?:'ll| will|'d like to| would like to| want to| wanna)?|,) (?:\w+ly |also |then |just |even )?"
    r"(?P<verb>buy|purchase|order|pay for|pick up|stock up on|get (?:myself|us|me|a|an|some))\b(?P<what>[^.!?;:]*)|"
    r"\b(?:i|we)'ll take (?P<takes>[^.!?;:]*)", re.I,
)  # fmt: skip
_SELLS = re.compile(
    r"(?:\b(?:i|we|and|then|to)(?:'ll| will|'d like to| would like to| want to)?|,) (?:\w+ly |also |then |just )?"
    r"sell\b(?P<what>[^.!?;:]*)", re.I,
)  # fmt: skip
_ASKS_PRICE = re.compile(
    r"\bhow much\b|\bwhat (?:does|do|would|will|can|is|are|'s)\b[^.!?]{0,60}\b(?:cost|price|pay|give|offer|worth|want|ask)\w*\b|"
    r"\bwhat(?:'s| is| are) (?:it|they|this|that|these|those|the \w+)(?: \w+)? worth\b|\bwhat (?:is|'s) (?:the|your) (?:price|offer)\b|"
    r"\b(?:name|tell me) (?:me )?(?:a|your|the) price\b", re.I,
)  # fmt: skip
_AGREES = re.compile(
    r"\b(?:deal|sold|agreed|i accept|i(?:'ll)? take (?:it|that|the (?:offer|money|gold))|i sell|we sell|it's yours|"
    r"they're yours|here you (?:go|are)|shake on it)\b", re.I,
)  # fmt: skip
_CUT = re.compile(
    r"\s+\b(?:from|for|at|with|to|in|on|so|because|before|after|where|which|that|who|if|when|then|while|as|until|"
    r"go|walk|head|put|give|ask|and (?:i|we|then)|here|there|today|now|please)\b.*$", re.I,
)  # fmt: skip
_PLAIN = re.compile(
    r"^(?:(?:the|that|this|another|his|her|their|your|my|our|all|both|good|best|finest|new|nice|sturdy|cheap|"
    r"cheapest|warm|fresh|more|some|of)\s+)+",
    re.I,
)
# Only when the shop doesn't know it by its whole name: a "long rope" is a rope, a "short sword" isn't.
_SIZE = re.compile(r"^(?:(?:long|short|strong|thick|big|small|large|little|spare|extra)\s+)+", re.I)
_FEW = (
    (re.compile(r"^a couple (?:of )?", re.I), "2 "),
    (re.compile(r"^(?:a few|several) ", re.I), "3 "),
)


class Traded(NamedTuple):
    lines: tuple[str, ...]  # goods and coin that have changed hands
    note: str  # and what couldn't, for the GM


def only_asks_price(said: str) -> bool:
    """ "What will you give me for these?" sells nothing yet."""
    said = said.replace("’", "'")
    return bool(_ASKS_PRICE.search(said)) and not _AGREES.search(said)


def _pieces(words: str) -> list[tuple[str, int]]:
    """ "two torches, a rope and 20 arrows" -> what, and how many."""
    found = []
    for piece in re.split(r",|\s+(?:and|plus|as well as)\s+(?!(?:i|we|then)\b)", words):
        piece = _CUT.sub("", f" {piece.strip()}").strip()
        for some, count in _FEW:
            piece = some.sub(count, piece)
        parsed = parse_entry(_PLAIN.sub("", piece))
        if parsed and parsed[0] not in COIN_VALUES:
            found.append(parsed)
    return found


def _clauses(said: str, pattern: re.Pattern[str]) -> list[tuple[int, str]]:
    """Where each one starts, and what it's about. Not what somebody only asks or wonders about."""
    clauses = []
    for found in pattern.finditer(said):
        after = re.search(r"[.!?;]", said[found.end() :])
        if after and after.group() == "?":
            continue
        words = found.groupdict()
        start = "a " if (words.get("verb") or "").casefold().endswith((" a", " an")) else ""
        clauses.append(
            (found.start(), start + (words.get("what") or words.get("takes") or "").strip())
        )
    return clauses


@contextmanager
def _as_said(session: Session, turn: Turn | None, words: str) -> Iterator[None]:
    """For as long as this lasts the move was only this much of it: "I buy a rope from him and go home"
    is bought before anybody goes home."""
    before = turn.content if turn is not None else ""
    if turn is not None:
        turn.content = words
        session.add(turn)
        session.flush()
    try:
        yield
    finally:
        if turn is not None:
            turn.content = before
            session.add(turn)
            session.flush()


def _entry(session: Session, campaign_id: int, name: str) -> tuple[str, int, int] | None:
    """What a shop calls it, what the shelf asks for a bundle, and how many are in that."""
    from dndllm26.game.market import curios, stocked

    entry = (
        stocked(name)
        or stocked(name.replace(" ", ""))
        or next((one for one in curios(session, campaign_id) if one[0] == name.casefold()), None)
        or stocked(_SIZE.sub("", name))
    )
    if entry is not None and entry[2] != "Services":
        return entry[0], entry[1], entry[3]
    if good := trade_goods.good_named(name):
        return good, trade_goods.prices(session, campaign_id)[good].buy, 1
    return None


def trade_in_words(
    session: Session, campaign_id: int, action: str, turn: Turn | None = None, places: Sequence[str] = ()
) -> Traded:  # fmt: skip
    """What the move buys and sells at a shop, done at the shop's own prices before the GM speaks. No commit."""
    from dndllm26.game.campaigns import as_if_in_town
    from dndllm26.game.traders import _MOVED_ON

    said = action.replace("’", "'")
    from dndllm26.game.no_thanks import holds_back

    if _ASKS_PRICE.search(said) or holds_back(said):
        return Traded((), "")
    buying, selling = _clauses(said, _BUYS), _clauses(said, _SELLS)
    if not buying and not selling:
        return Traded((), "")
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None or hero.id is None:
        return Traded((), "")
    moved = _MOVED_ON.search(said)
    goes = moved.start() if moved else len(said) + 1
    lines: list[str] = []
    notes: list[str] = []
    done: dict[str, list[int] | list[str]] = {"goods": [], "sums": []}
    for clauses, what in ((selling, _sell), (buying, _buy)):
        for at, words in clauses:
            if at < goes:
                with _as_said(session, turn, "I look at the goods."):
                    what(session, campaign_id, hero, words, lines, notes, done)
            else:
                with as_if_in_town(session, campaign_id, action, places):
                    what(session, campaign_id, hero, words, lines, notes, done)
    if lines:
        from dndllm26.game.campaigns import add_event
        from dndllm26.game.offers import SETTLED

        add_event(session, campaign_id, SETTLED, {
            "goods": done["goods"], "sums": done["sums"], "told": False, "in_words": True,
            "traded": True, "named": _sums(said),
        })  # fmt: skip
    return Traded(tuple(lines), " ".join(notes))


def _buy(
    session: Session, campaign_id: int, hero: Character, words: str,
    lines: list[str], notes: list[str], done: dict[str, list],
) -> None:  # fmt: skip
    from dndllm26.game.market import buy, price_text, purse_copper, purse_text

    offered = max(_sums(words), default=0)
    for name, amount in _pieces(words):
        entry = _entry(session, campaign_id, name)
        if entry is None:
            continue
        item, price, bundle = entry
        lots = max(1, -(-amount // bundle))
        if offered and offered < price * lots:
            continue  # they're haggling, and that's for the dice
        before = purse_copper(hero)
        try:
            line = buy(session, campaign_id, hero.id or 0, item, lots, commit=False)
        except AppError as why:
            if "afford" in str(why):
                notes.append(
                    f"{hero.name} wants {item} ({lots}): that costs {price_text(price * lots)}, and the purse "
                    f"holds {purse_text(hero)}. Whoever sells it says the price, gives no credit and keeps the goods."
                )
            elif "left of that" in str(why):
                notes.append(f"Of {item}: {str(why)[0].lower()}{str(why)[1:]}")
            continue
        lines.append(line)
        done["goods"].append(item)
        done["sums"].append(before - purse_copper(hero))


def _sell(
    session: Session, campaign_id: int, hero: Character, words: str,
    lines: list[str], notes: list[str], done: dict[str, list],
) -> None:  # fmt: skip
    """Goods by the bale have a price here. A sword or a ring is worth haggling over, in the story."""
    from dndllm26.game.market import market_status, purse_copper, sell_goods

    if _sums(words):
        return  # they have a price of their own in mind
    shop, _why = market_status(session, campaign_id)
    if shop is None or not trade_goods.trades_in_bulk(shop):
        return
    held: dict[str, int] = {}
    for raw in json.loads(hero.inventory_json or "[]"):
        parsed = parse_entry(str(raw))
        if parsed and (good := trade_goods.good_named(parsed[0])):
            held[good] = held.get(good, 0) + parsed[1]
    plain = words.casefold()
    for good, count in held.items():
        if not re.search(rf"\b{re.escape(good.split()[-1])}\b", plain):
            continue
        wanted = trade_goods.prices(session, campaign_id)[good].wanted
        named = next(
            (n for name, n in _pieces(words) if trade_goods.good_named(name) == good and n > 1), 0
        )
        one = re.search(r"\b(?:a|one) (?:jar|bolt|bag|barrel|bar|box|case)\b", plain)
        many = min(1 if one else named or count, count, wanted)
        if not many:
            notes.append(f"Nobody here takes any more {good.split()[-1]} this week.")
            continue
        before = purse_copper(hero)
        try:
            lines.append(sell_goods(session, campaign_id, hero, good, many, commit=False))
        except AppError:
            continue
        done["goods"].append(good)
        done["sums"].append(purse_copper(hero) - before)


def _same(item: str, goods: Sequence[str]) -> bool:
    from dndllm26.game.market import stocked

    parsed = parse_entry(item)
    if parsed is None:
        return False
    entry = stocked(parsed[0])
    names = {parsed[0], trade_goods.good_named(parsed[0]), entry[0] if entry else ""}
    return bool(names & set(goods)) or any(
        parsed[0].endswith(one.split()[-1]) or one.endswith(parsed[0]) for one in goods
    )


def without_traded(paid: dict, gained: list[str], lost: list[str]) -> tuple[list[str], list[str]]:
    """The scene tells of the goods and the coin again, with sums of its own: they've changed hands."""
    from dndllm26.game.goods import unpacked

    goods = [*paid["goods"], *(parsed[0] for name in paid["goods"] for one in unpacked(name)
                               if (parsed := parse_entry(one)))]  # fmt: skip

    def told_again(item: str) -> bool:
        coin = _coin(item)
        if coin is not None:
            worth = (coin[1] or 0) * COIN_VALUES[coin[0]]
            return worth not in paid.get("named", ()) or worth in paid["sums"]
        return _same(item, goods)

    return [one for one in gained if not told_again(one)], [
        one for one in lost if not told_again(one)
    ]


def _smiled(session: Session, campaign_id: int) -> bool:
    """Somebody has just been talked into a better price."""
    rolls = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id)
        .order_by(col(Turn.id).desc())
        .limit(6)
    ).all()
    return any("Persuasion" in one and ": success" in one for one in rolls)


def at_the_shelf_price(
    session: Session, campaign_id: int, hero: Character, gained: list[str], lost: list[str]
) -> tuple[list[str], list[str], str]:
    """The net under it all: "Give me six jars" got them for a song. At a shop they cost what's on the shelf, or half
    of it for a hero with a way with words; whoever can't pay that doesn't get them. No commit."""
    from dndllm26.game.market import market_status, price_text, purse_copper

    coins = [item for item in lost if (coin := _coin(item)) and coin[1]]
    paid = sum(int(coin[1] or 0) * COIN_VALUES[coin[0]] for item in coins if (coin := _coin(item)))
    if not paid:
        return gained, lost, ""  # a gift, or a find
    worth, dear = 0, []
    for item in gained:
        parsed = parse_entry(item)
        entry = _entry(session, campaign_id, parsed[0]) if parsed and _coin(item) is None else None
        if parsed and entry:
            worth += entry[1] * max(1, -(-parsed[1] // entry[2]))
            dear.append(item)
    if worth < 20 * COIN_VALUES["gp"] or market_status(session, campaign_id)[0] is None:
        return gained, lost, ""
    least = worth // 2 if _smiled(session, campaign_id) else worth * 4 // 5
    if paid >= least:
        return gained, lost, ""
    what = " and ".join(dear)
    if purse_copper(hero) < worth:
        return (
            [item for item in gained if item not in dear], [item for item in lost if item not in coins],
            f"On second thought the price is {price_text(worth)}, and that isn't in the purse: the goods stay "
            f"on the shelf ({what}).",
        )  # fmt: skip
    from dndllm26.game.market import _coins

    return (
        gained, [*(item for item in lost if item not in coins), *_coins(worth)],
        f"The price on the shelf is {price_text(worth)} for {what}, and that's what you pay.",
    )  # fmt: skip


def last_traded(session: Session, campaign_id: int) -> dict:
    from dndllm26.game.offers import SETTLED

    row = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == SETTLED)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return json.loads(row) if row else {}

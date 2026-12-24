"""Trade goods: what a merchant lives on. The book's prices, by the bale and the barrel, a little
cheaper in one place and dearer in another, and different again next week. They sell for what they
are worth here (less the buyer's tenth), not for half like used gear; each place only wants so much
of anything in a week, more for a trader with a name. Prices are a town's, not a stall's: what was
bought in the last two days fetches no more around the corner."""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlmodel import Session, select

from dndllm26.db.models import Character, GameEvent, WorldState
from dndllm26.game.inventory import parse_entry
from dndllm26.game.places import place_key

if TYPE_CHECKING:
    from dndllm26.game.traders import Shop

SHELF = "Trade goods"
EVENT = "goods_traded"
# By the lot, in copper: the 2024 price for the pound or the yard, times what a lot holds.
GOODS: dict[str, int] = {
    "barrel of salt": 500,
    "bolt of canvas": 500,
    "bar of iron": 1000,
    "bolt of cotton": 1000,
    "bag of ginger": 1000,
    "bag of cinnamon": 2000,
    "bag of pepper": 2000,
    "box of cloves": 3000,
    "bolt of linen": 5000,
    "silver bar": 5000,
    "bolt of silk": 10000,
    "case of fine wine": 10000,
    "jar of saffron": 15000,
    "gold bar": 50000,
}
_LEVELS = (0.75, 0.8, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2, 1.3)
_BUYERS_TENTH = 0.9
_SAME_TOWN = 2  # days before the price somewhere else counts
_A_WEEK = 4000  # copper's worth of one good a place takes or has in a week, for each level


@dataclass(frozen=True)
class Lot:
    name: str
    buy: int  # copper to pay for one
    sell: int  # copper for one of yours
    word: str  # "cheap here this week", "dear here this week" or ""
    stock: int  # how many more they have
    wanted: int  # how many more they'd take


def _one(name: str) -> str:
    """A name without its plurals, so "boxes of cloves" is "box of cloves"."""
    words = name.casefold().replace("boxes", "box").split()
    return " ".join(word.removesuffix("s") for word in words)


_BY_NAME = {_one(good): good for good in GOODS}


def good_named(name: str) -> str:
    """The trade good an entry means, or ''."""
    parsed = parse_entry(name)
    return _BY_NAME.get(_one(parsed[0] if parsed else name), "")


# Words that say what kind of place it is, not which.
_ANY_MARKET = frozenset(
    "market marketplace bazaar fair docks dock harbor harbour port wharf warehouse square stalls "
    "stall street quarter district central main town city old new eastern western northern southern "
    "east west north south near outside inside at in of the and by busy crowded trading post house "
    "company trader traders merchant merchants general store emporium provisions".split()
)


_A_STALL = re.compile(r"\b(?:stalls?|booth|cart|counter)\b", re.I)


def _which(name: str) -> frozenset[str]:
    if _A_STALL.search(name):  # "Bertrand's stall" stands in a market the party knows
        return frozenset()
    words = re.findall(r"[a-z]+", name.casefold().replace("'s", "").replace("’s", ""))
    return frozenset(words) - _ANY_MARKET


def town_of(session: Session, campaign_id: int, name: str) -> str:
    """One name for one place: "Grand Bazaar square" is the Grand Bazaar the party knows, and
    "the market" is the market of the last town. The storyteller words it anew every time."""
    from dndllm26.game.places import travel_map
    from dndllm26.game.traders import trades_goods

    been = [str(one["name"]) for one in travel_map(session, campaign_id)["places"]]  # type: ignore[call-overload]
    known = [one for one in been if trades_goods(one) and _which(one)]
    mine = _which(name) or (_which(known[-1]) if known else frozenset())
    if not mine:
        return place_key(name)
    same = (one for one in known if _which(one) <= mine or mine <= _which(one))
    return place_key(next(same, name))


def _where(session: Session, campaign_id: int) -> tuple[str, int, int]:
    """The place, the day and the best level in the party."""
    from dndllm26.game.clock import current_time

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    return (
        town_of(session, campaign_id, state.current_location if state else ""),
        current_time(session, campaign_id)[0],
        max((one.level for one in party), default=1),
    )


def _rate(campaign_id: int, place: str, week: int, good: str) -> float:
    return random.Random(f"trade:{campaign_id}:{place}:{week}:{good}").choice(_LEVELS)


def prices(session: Session, campaign_id: int, where: str = "") -> dict[str, Lot]:
    """What every good costs and fetches here (or `where` they name), this week."""
    place, day, level = _where(session, campaign_id)
    place = town_of(session, campaign_id, where) if where else place
    week = day // 7
    just_paid: dict[str, int] = {}
    done: dict[tuple[str, str], int] = {}
    for payload in session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT
        )
    ).all():
        deal = json.loads(payload)
        if deal["way"] == "bought" and day - deal["day"] < _SAME_TOWN:
            just_paid[deal["good"]] = deal["price"]
        if deal["place"] == place and deal["day"] // 7 == week:
            key = (deal["good"], deal["way"])
            done[key] = done.get(key, 0) + int(deal["count"])
    lots = {}
    for name, worth in GOODS.items():
        rate = _rate(campaign_id, place, week, name)
        sold_at = min(worth * rate, just_paid.get(name, worth * rate))
        most = max(1, level * _A_WEEK // worth)
        lots[name] = Lot(
            name,
            buy=round(worth * rate),
            sell=round(sold_at * _BUYERS_TENTH),
            word="cheap here this week" if rate <= 0.8 else "dear here this week"
            if rate >= 1.2 else "",
            stock=max(0, most - done.get((name, "bought"), 0)),
            wanted=max(0, most - done.get((name, "sold"), 0)),
        )  # fmt: skip
    return lots


def traded(session: Session, campaign_id: int, good: str, way: str, count: int, price: int) -> None:
    from dndllm26.game.campaigns import add_event

    place, day, _level = _where(session, campaign_id)
    add_event(
        session,
        campaign_id,
        EVENT,
        {"place": place, "day": day, "good": good, "way": way, "count": count, "price": price},
    )


def trades_in_bulk(shop: Shop) -> bool:
    """A market, a trading house, or a merchant met on the road; not a boutique or a bookshop."""
    from dndllm26.game.traders import NAMES, trades_goods

    return "general" in shop.kinds and (shop.name in NAMES.values() or trades_goods(shop.name))


def talk_of_the_market(session: Session, campaign_id: int) -> str:
    """For the GM: what's cheap and what's dear at the market the party is at, or else at the last
    one they were at, since a move may take them back there."""
    from dndllm26.game.places import travel_map
    from dndllm26.game.traders import shop_here, trades_goods

    shop = shop_here(session, campaign_id)
    where = ""
    if shop is None or not trades_in_bulk(shop):
        been = [str(one["name"]) for one in travel_map(session, campaign_id)["places"]]  # type: ignore[call-overload]
        where = next((name for name in reversed(been) if trades_goods(name)), "")
        if not where:
            return ""
    lots = prices(session, campaign_id, where).values()
    cheap = [f"{one.name} {one.buy // 100} gp" for one in lots if one.word.startswith("cheap")]
    dear = [f"{one.name} {one.sell // 100} gp" for one in lots if one.word.startswith("dear")]
    said = []
    if cheap:
        said.append(f"cheap this week: {', '.join(cheap)}")
    if dear:
        said.append(f"dear, so people here pay well for it: {', '.join(dear)}")
    return f"Trade goods {f'at {where}' if where else 'here'} ({'; '.join(said)})." if said else ""


def word_from_the_road(session: Session, campaign_id: int) -> list[str]:
    """What traders say about this week's prices in other places the party has traded or shopped."""
    from dndllm26.game.places import travel_map
    from dndllm26.game.traders import trades_goods

    here, day, _level = _where(session, campaign_id)
    told = {here}
    lines = []
    for place in reversed(travel_map(session, campaign_id)["places"]):  # type: ignore[call-overload]
        name = str(place["name"])
        key = town_of(session, campaign_id, name)
        if key in told or not trades_goods(name):
            continue
        told.add(key)
        rates = {good: _rate(campaign_id, key, day // 7, good) for good in GOODS}
        dear = [f"{good} {round(GOODS[good] * rate * _BUYERS_TENTH) // 100} gp"
                for good, rate in rates.items() if rate >= 1.2]  # fmt: skip
        cheap = [f"{good} {round(GOODS[good] * rate) // 100} gp"
                 for good, rate in rates.items() if rate <= 0.8]  # fmt: skip
        said = [f"they pay well for {', '.join(dear)}"] if dear else []
        said += [f"cheap there: {', '.join(cheap)}"] if cheap else []
        if said:
            lines.append(f"{name[:1].upper()}{name[1:]}: {'; '.join(said)}")
        if len(lines) == 3:
            break
    return lines


def dear_next_week(session: Session, campaign_id: int) -> tuple[str, list[str]]:
    """Up to two goods that will be dear next week, at the market the party was last at."""
    from dndllm26.game.places import travel_map
    from dndllm26.game.traders import trades_goods

    _here, day, _level = _where(session, campaign_id)
    been = [str(one["name"]) for one in travel_map(session, campaign_id)["places"]]  # type: ignore[call-overload]
    name = next((one for one in reversed(been) if trades_goods(one)), "")
    if not name:
        return "the market", []
    key = town_of(session, campaign_id, name)
    rates = {good: _rate(campaign_id, key, day // 7 + 1, good) for good in GOODS}
    best = sorted(
        (good for good, rate in rates.items() if rate >= 1.2), key=lambda one: -rates[one]
    )
    return name, best[:2]


def worth_of(entries: list[str]) -> int:
    """The book value of the trade goods in a pack, in copper."""
    total = 0
    for entry in entries:
        parsed = parse_entry(entry)
        if parsed and (good := good_named(parsed[0])):
            total += GOODS[good] * parsed[1]
    return total

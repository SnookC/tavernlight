"""The ships that can be bought, the sea that they sail on, and what's worth carrying over it.

The ships are the Player's Handbook's: price, speed, crew and hold, armour, hit points and damage threshold. So are
the prices of the goods, by the ton. The sea and its ports are our own."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Hull:
    key: str
    name: str
    price: int
    miles: int  # in a day and a night of fair wind
    crew: int
    tons: int  # what the hold takes, in half tons
    ac: int
    hp: int
    threshold: int
    guns: int
    pitch: str


HULLS = (
    Hull("keelboat", "keelboat", 3_000, 24, 3, 1, 15, 100, 10, 0, "Flat, slow and faithful. She has a cabin the size of a cupboard, and goes anywhere."),
    Hull("sailing_ship", "sailing ship", 10_000, 48, 20, 200, 15, 300, 15, 1, "Two masts, a round belly and a dry hold. Merchants get rich on these, one voyage at a time."),
    Hull("longship", "longship", 10_000, 72, 40, 20, 15, 300, 15, 0, "Forty oars and a dragon's head. She's quick, she's wet, and she makes people nervous."),
    Hull("warship", "warship", 25_000, 60, 60, 400, 15, 500, 20, 4, "Four ballistas and a ram. Pirates look at her, and remember that they've left something on the stove."),
    Hull("galley", "galley", 30_000, 96, 80, 300, 15, 500, 20, 2, "Wind or no wind, she goes. Eighty people to feed, and all of them have opinions."),
    Hull("airship", "airship", 40_000, 192, 10, 2, 13, 300, 0, 1, "She doesn't touch the water at all. There are three of them in the world, and one is for sale."),
)  # fmt: skip
HULL = {one.key: one for one in HULLS}
WAGE = 2  # gp a day for a skilled hand, by the book


@dataclass(frozen=True)
class Good:
    key: str
    name: str
    price: int  # gp for half a ton
    most: int  # half tons that a port has, or takes, at one time


# The book's price for a pound, by the half ton (1,000 pounds).
GOODS = (
    Good("grain", "grain", 10, 160),
    Good("salt", "salt", 50, 100),
    Good("iron", "iron", 100, 60),
    Good("timber", "ship's timber", 40, 120),
    Good("wine", "wine in barrels", 200, 30),
    Good("copper", "copper", 500, 12),
    Good("wool", "wool and cloth", 250, 24),
    Good("ginger", "ginger and cinnamon", 1_500, 5),
    Good("cloves", "cloves", 3_000, 3),
    Good("glass", "glass and mirrors", 1_000, 6),
    Good("silver", "silver", 5_000, 2),
    Good("silk", "silk", 10_000, 1),
)  # fmt: skip
GOOD = {one.key: one for one in GOODS}


@dataclass(frozen=True)
class Port:
    key: str
    name: str
    x: float  # on a chart of 100 by 64
    y: float
    look: str
    cheap: tuple[str, ...]  # what they make, dig or grow
    dear: tuple[str, ...]  # what they'd give a lot for
    talk: str  # what's said on the quay


MILES = 9.0  # for one step on the chart
HOME = "home"
PORTS = (
    Port("gullhaven", "Gullhaven", 27, 47, "Grey roofs, grey gulls, and nets hung out like washing. Everybody waves, and everybody counts your masts.",
         ("salt", "timber"), ("wine", "glass"), "They salt everything here. They'd salt the soup, if it weren't soup already."),
    Port("amber", "Port Amber", 39, 24, "Steep streets, copper domes and a customs house bigger than the temple.",
         ("copper", "glass"), ("ginger", "silk"), "Port Amber will buy anything that smells of somewhere else."),
    Port("tin_isles", "the Tin Isles", 24, 13, "Nine black rocks with chimneys on them. The harbour lamps are lit at noon.",
         ("iron", "copper", "silver"), ("grain", "wine"), "There's silver under the third island, and nobody has had a decent loaf since spring."),
    Port("norrhavn", "Norrhavn", 47, 6, "Turf roofs under snow, sealskin boats, and a mead hall with its doors wide open.",
         ("wool", "timber"), ("salt", "ginger"), "They'll trade you a year's wool for a pot of ginger, and throw in a cousin."),
    Port("kettle_bay", "Kettle Bay", 60, 38, "No flag on the fort. Nobody asks for papers. Somebody asks what your ship cost.",
         ("wine", "cloves"), ("iron", "silver"), "Things are cheap in Kettle Bay, as nobody here has paid for them."),
    Port("isle_of_bells", "the Isle of Bells", 52, 55, "A monastery on a cliff, vineyards in steps down to the sea, and a bell for every hour, a little late.",
         ("wine", "wool"), ("copper", "glass"), "The brothers are building a bell that can be heard on the mainland. They're short of copper."),
    Port("vashti", "Vashti", 82, 50, "White walls, blue awnings and ten thousand people who are all selling something to each other.",
         ("ginger", "cloves"), ("timber", "wool", "iron"), "In Vashti a plank costs more than a peppercorn. Nothing taller than a goat grows there."),
    Port("caldera", "Caldera", 76, 20, "A harbour inside a dead volcano, and the water's warm. They say dead. They say it quite firmly.",
         ("glass", "iron"), ("grain", "cloves"), "They blow glass over the vents, and nothing will grow but thistles."),
    Port("sunder", "Sunder", 94, 33, "The end of the road from the east: camels on the quay, lanterns of paper, bales with the sand still in them.",
         ("silk", "ginger"), ("silver", "copper", "wool"), "Silk comes out of the desert once a month, and they want silver for it, by weight."),
)  # fmt: skip
PORT = {one.key: one for one in PORTS}
HOME_AT = (9.0, 38.0)


def spot(key: str) -> tuple[float, float]:
    return HOME_AT if key == HOME else (PORT[key].x, PORT[key].y)


def distance(first: str, second: str) -> int:
    """Miles by sea, to the nearest ten."""
    (a, b), (c, d) = spot(first), spot(second)
    return max(40, round(math.hypot(a - c, b - d) * MILES / 10) * 10)


def rate(campaign_id: int, port: str, week: int, good: str) -> float:
    """What a good costs here this week, beside the book's price."""
    here = PORT.get(port)
    base = (
        1.0 if here is None else 0.88 if good in here.cheap else 1.15 if good in here.dear else 1.0
    )
    return base * random.Random(f"sea:{campaign_id}:{port}:{week}:{good}").choice((0.92, 0.96, 1.0, 1.04, 1.08))  # fmt: skip


def price(campaign_id: int, port: str, week: int, good: str) -> int:
    """gp for half a ton."""
    return max(1, round(GOOD[good].price * rate(campaign_id, port, week, good)))

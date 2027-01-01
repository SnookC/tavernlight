"""Lands that can be had, what can be built in them, and what their holder is called."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Village:
    name: str
    what: str
    x: int  # on a map of 100 by 64
    y: int


@dataclass(frozen=True)
class Land:
    key: str
    name: str
    country: str  # one of journeys/lands.py, for the drawing
    told: str
    price: int
    folk: int
    love: int
    order: int
    grain: int
    villages: tuple[Village, ...]
    seat: str
    neighbour: str  # the one who'd like to have it


LANDS = (
    Land("nettlemarch", "Nettlemarch", "swamp",
         "The crown gives it away. The crown has given it away four times. There are three villages, a great deal of water, and a chair that the last "
         "holder left behind, and two before him.",
         0, 420, 4, 2, 3, (
             Village("Nether Sedge", "eels, reeds, and nobody's died there for four years", 24, 40),
             Village("Wick's Landing", "a ferry with no other side", 55, 48),
             Village("Dry Foot", "a joke that somebody made once", 72, 24),
         ), "the Old Toll House", "Sir Guyon of the Next Hill"),
    Land("harrow", "The Hundred of Harrowdown", "hills",
         "Five villages that haven't agreed since the flood. They don't say which flood. Good sheep, thin soil, and a view that's been paid for twice.",
         6_000, 980, 5, 4, 5, (
             Village("Upper Harrow", "sheep, and people who look down on Lower Harrow", 26, 20),
             Village("Lower Harrow", "sheep, and people who've stopped looking up", 34, 42),
             Village("Cobbler's Rest", "forty cobblers, all of them tired", 56, 30),
             Village("Mere", "a pond with a history", 74, 48),
             Village("Saint Oswin-by-the-Gate", "there's a saint. There isn't a gate", 80, 20),
         ), "Harrow Hall", "the Abbess of Cold Ash"),
    Land("roe", "The Vale of Roe", "grassland",
         "Nine villages, two rivers, a castle with most of a roof, and a steward who cries at harvest. It's the best land between here and the sea, and "
         "everybody within forty miles knows exactly what they'd do with it.",
         60_000, 2_600, 6, 5, 7, (
             Village("Roe Castle", "the castle, and those who live by it", 48, 30),
             Village("Honeybourne", "bees", 20, 18),
             Village("Market Anselm", "a market, on paper", 34, 46),
             Village("Long Furrow", "barley, as far as you can see, and then barley", 62, 14),
             Village("The Two Mills", "one mill", 66, 46),
             Village("Withy", "baskets, and the gossip that goes into them", 14, 40),
             Village("Oldbridge", "named for the one that fell down", 82, 30),
             Village("Starling Green", "an argument about a maypole", 86, 52),
             Village("Far End", "the far end", 50, 56),
         ), "Roe Castle", "Duke Osbert the Patient"),
)  # fmt: skip
LAND = {one.key: one for one in LANDS}


@dataclass(frozen=True)
class Work:
    key: str
    name: str
    does: str  # on the card
    done: str  # the day it stands
    cost: int  # in gp, for a land of a thousand people
    weeks: int
    love: int = 0
    order: int = 0
    grain: int = 0
    keeps: str = ""  # what it goes on doing: "grain", "order", "love", "tax", "folk", "winter", "sick", "wall"


WORKS = (
    Work("granary", "A granary", "Winter eats half as much", "It's full of mice by Tuesday and of cats by Thursday. By the end of the month it's full of grain.", 400, 2, grain=1, keeps="winter"),
    Work("mill", "A mill", "More bread every harvest", "The wheel goes round. The miller says that it's the wrong way. He says it every year, and everybody would miss it.", 600, 3, keeps="grain"),
    Work("watchtower", "A watchtower", "Order holds by itself", "Somebody sits up there with a bell and a cheese. Two carts of stolen turnips are seen on the first night, and waved at.", 500, 2, order=2, keeps="order"),
    Work("road", "A road", "A third more from the taxes", "It goes from one end to the other without once falling into anything. People walk up and down on it, just to have done it.", 900, 4, keeps="tax"),
    Work("bridge", "A bridge", "People come and stay", "For three days everybody crosses it. On the fourth somebody has a reason to.", 700, 3, love=1, keeps="folk"),
    Work("market", "A market hall", "A third more from the taxes", "There's a clock that's right twice a day, and eleven people who sell onions and hate each other.", 1_100, 4, keeps="tax"),
    Work("well", "A deep well", "Fewer sicknesses, and a better summer", "The water's so cold that it hurts. An old man drinks a cup of it, standing up, with his hat off.", 300, 2, love=1, keeps="sick"),
    Work("school", "A school", "People come and stay", "Within a week every child in the place can spell the name of the goat. Within a month the goat can't go anywhere.", 700, 3, love=2, keeps="folk"),
    Work("inn", "An inn", "Love holds by itself", "It's called The Next Hill, so that people can say that they're going there. Sir Guyon has written about it.", 800, 3, love=1, keeps="love"),
    Work("hospital", "A house for the sick", "Sicknesses do half the harm", "Nine beds, two nuns, and a cat that knows before anybody else does. Nobody sits in the cat's chair.", 900, 4, love=1, keeps="sick"),
    Work("wall", "A wall", "Raiders think twice", "It's as high as a man on another man. The two who measured it have been friends ever since.", 1_600, 6, order=1, keeps="wall"),
    Work("orchard", "An orchard", "More bread every harvest", "It'll bear in five years. In the spring, though, it's white from one end to the other, and nobody gets anything done.", 350, 2, love=1, keeps="grain"),
    Work("library", "A library", "You know better what people are after", "Eleven books, one of which is very good. There's a waiting list for it, and a fight.", 1_000, 3, keeps="wise"),
    Work("theatre", "A playhouse", "Love holds by itself", "The first play's about a lord who wastes money on a playhouse. You're in the front row. You laugh first, and that settles it.", 1_300, 4, love=2, keeps="love"),
    Work("statue", "A statue of you", "Nothing whatever", "It has your nose. By noon there's a pigeon on it, and by evening there's a hat on the pigeon. Everybody's very fond of it.", 900, 2, love=1),
)  # fmt: skip
WORK = {one.key: one for one in WORKS}


@dataclass(frozen=True)
class Rank:
    he: str
    she: str
    folk: int
    works: int
    said: str


RANKS = (
    Rank("Reeve", "Reeve", 0, 0, "It means that it's your fault."),
    Rank("Baron", "Baroness", 700, 3, "There's a hat. You're asked to return it in the condition in which you found it."),
    Rank("Count", "Countess", 1_600, 6, "You may be painted from the left."),
    Rank("Duke", "Duchess", 4_000, 9, "People you've never met are now your cousins."),
    Rank("Prince", "Princess", 8_000, 12, "Kings write to you in their own hand, and misspell it."),
)  # fmt: skip

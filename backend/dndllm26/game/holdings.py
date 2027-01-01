"""Businesses the hero owns, from a fruit stall to the dues of a harbor. Each brings in a twentieth
of its price in an ordinary week; a d20 says what kind of week it was. On a 1 there is trouble, and
nothing comes in until the hero sees to it, or sends somebody with money."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Campaign, Character, GameEvent, Quest, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula

BOUGHT, SOLD, TROUBLE, MENDED = (
    "holding_bought", "holding_sold", "holding_trouble", "holding_mended",
)  # fmt: skip
GOOD_DAY = "holding_good_day"
RENAMED = "holding_renamed"
WEEKLY = 20  # a week is worth one part in this many of the price
MEND = 10  # and sending money after trouble costs one part in this many
# How the week went: up to this on the d20, this many hundredths of the usual takings.
WEEK = ((1, 0), (5, 50), (16, 100), (19, 150), (20, 200))


@dataclass(frozen=True)
class Holding:
    key: str
    title: str
    price: int
    who: str  # runs it for the hero
    role: str
    pitch: str
    trouble: str  # what everybody can see
    twist: str  # and what is behind it, for the GM alone
    spot: str
    for_sale: bool = True  # the others come from people the hero gets to know
    brings: int = 0  # a week, when somebody said how much; else a part of the price

    @property
    def weekly(self) -> int:
        return self.brings or self.price // WEEKLY


HOLDINGS = (
    Holding("stall", "The Fruit Stall", 100, "Nan Pickle", "a fruit seller",
            "Good corner, bad knees. I sell, you own, we split.",
            "somebody tips the stall over every night",
            "It's the baker's goat, and the baker knows.", "the corner by the pump"),
    Holding("bees", "Forty Hives of Bees", 240, "Barnaby Comb", "a beekeeper",
            "They do the work. I only apologize to them.",
            "the bees have moved out",
            "They moved into the shrine, and the priest is making honey and saying nothing.",
            "an orchard with empty hives"),
    Holding("baths", "The Warm Baths", 500, "Dame Ottoline Frisk", "a bathhouse keeper",
            "Everyone comes here to be clean. They talk while they soak.",
            "the water runs cold and smells of eggs",
            "Something warm-blooded has moved into the boiler, and it has laid eggs.",
            "the boiler room under the baths"),
    Holding("inn", "The Second-Best Inn", 1_000, "Hob Larder", "an innkeeper",
            "The best inn is full. That's the whole idea.",
            "guests leave in the night and won't say why",
            "The best inn pays a man to moan in the cellar.", "a cellar with a second door"),
    Holding("brewery", "The Black Swan Brewery", 1_800, "Marget Stout", "a brewer",
            "My grandmother's recipe, my grandmother's debts. You'd be buying both.",
            "every barrel has gone sour",
            "A rival has a key. He got it from somebody who works there and drinks.",
            "a brewery that smells of vinegar"),
    Holding("barges", "Six River Barges", 3_200, "Tam Weir", "a bargeman",
            "They're slow, they're ugly, and everything in town came here on one.",
            "a chain is stretched across the river, and nobody admits to it",
            "The toll-taker upstream is dead, and somebody is wearing his hat.",
            "a toll house upstream"),
    Holding("salt", "The Salt Pans", 5_500, "Isolde Marsh", "a salt boiler",
            "Sea goes in, money comes out. It only takes patience and a hat.",
            "the salt comes out red",
            "It's harmless rust from a wreck in the inlet, and the wreck isn't empty.",
            "the salt pans at low tide"),
    Holding("print", "The Printing House", 9_000, "Fenwick Tolle", "a printer",
            "Almanacs, ballads, and whatever the council wants people to think.",
            "somebody prints lies at night, on your press",
            "They aren't lies. That is why there is trouble.", "a print shop after dark"),
    Holding("ship", "The Good Intention", 15_000, "Captain Roz Tarn", "a sea captain",
            "She's fast, she's dry, and she has never once been where she shouldn't.",
            "she's been seized by the harbor master, with all her cargo",
            "The harbor master owes money to a rival, and this is how he pays.",
            "a guarded dock"),
    Holding("theater", "The Grand Theater", 25_000, "Madame Celestine", "an impresario",
            "Four hundred seats, two ghosts, and every one of them pays.",
            "the leading lady refuses to go on, and won't say who frightened her",
            "One of the two ghosts has started to give notes.", "backstage, after the last act"),
    Holding("mine", "The Silver Mine", 42_000, "Durra Stonehand", "a dwarven mine captain",
            "It's a hole with money at the bottom. We have a ladder.",
            "the miners have walked out and stand at the gate with their arms folded",
            "They broke through into somebody's cellar, and somebody was at home.",
            "the deepest gallery"),
    Holding("spice", "The Spice Exchange", 70_000, "Yusuf al-Sadar", "a master of the exchange",
            "Nobody here ever touches a spice. We only touch what it costs.",
            "there's a rumor that the cinnamon is poisoned",
            "One sack is. It was meant for one person.", "a warehouse full of cinnamon"),
    Holding("bank", "The Bank on the Bridge", 120_000, "Aurelia Penhallow", "a banker",
            "People bring us their money and thank us for taking it.",
            "there's a queue at the door, and everybody in it wants everything back",
            "The rumor was started by someone who is in the vault at this moment.",
            "a vault under a bridge"),
    Holding("fleet", "The Amber Fleet", 220_000, "Admiral Odo Vance", "a retired admiral",
            "Thirty sails. When we're late, a city has no breakfast.",
            "three ships are missing on a calm sea",
            "They are at anchor behind an island that isn't on the charts.",
            "an island that isn't on the charts"),
    Holding("harbor", "The Dues of a Harbor", 400_000, "Lady Sunniva Holm", "a harbor warden",
            "Whatever comes in pays. Whatever goes out pays. I love the tide.",
            "a ship nobody can board lies across the harbor mouth",
            "Its captain signed a contract with something under the water, and is a day late.",
            "a silent ship in the harbor mouth"),
    Holding("valley", "A Valley, with Everything in It", 750_000, "Steward Anselm Roe", "a steward",
            "Nine villages, two rivers, a castle with most of a roof.",
            "the nine villages have stopped paying, all on the same day",
            "Somebody with a crown and a good story says that the valley is his.",
            "a castle with most of a roof"),
    # What the people on the list of the rich have to offer.
    Holding("corner", "Tansy's Other Corner", 500, "Mother Tansy", "a pie seller",
            "", "somebody sells bad pies under her name",
            "It's her brother. They haven't spoken in thirty years.", "a rival pie cart", False),
    Holding("ferry", "The Third Ferry", 1_400, "Captain Ilse Varn", "a ferry owner",
            "", "the third ferry won't float, and she's shouting at it",
            "Someone bored nine neat holes in it. She was once married to him.",
            "a boatyard full of shouting", False),
    Holding("house", "The House Next to Lord Thane's", 26_000, "Mistress Prewitt", "a housekeeper",
            "", "the walls knock back at night",
            "Lord Thane pays a man to live in the wall. The man would like to stop.",
            "a very good street", False),
    Holding("shaft", "A Shaft in Goldvein's Mountain", 130_000, "Hadrak Goldvein",
            "a dwarven mine king", "", "the shaft has begun to sing",
            "Something asleep under the mountain is having a pleasant dream.",
            "a singing mine shaft", False),
    Holding("door", "An Account behind the Fourth Door", 40_000, "the Banker of Nine Doors",
            "whom nobody has ever seen", "", "the fourth door is locked from the inside",
            "It's an examination.", "a corridor with nine doors", False),
)  # fmt: skip
BY_KEY = {one.key: one for one in HOLDINGS}


_PLACE = (
    r"(?:stalls?|stand|shops?|store|inn|tavern|alehouse|mill|bakery|smithy|forge|brewery|farm|vineyard|"
    r"(?<!\bis )(?<!\bare )(?<!\bbe )(?<!\bwas )(?<!\bit['’]s )(?<!\bthat['’]s )(?<!\bhe['’]s )(?<!\bshe['’]s )(?<!\bthey['’]re )(?<!\bof )(?<!\band )mine|"
    r"barges?|boats?|ferry|ships?|warehouse|stables?|workshop|bathhouse|theater|theatre|bookshop|apothecary|"
    r"boutique|orchard|quarry|tannery|print shop|chandlery|pawnshop|"
    r"(?<!of )(?<!some )(?<!with )(?<!fresh )mint|bank(?! of the| on the river)|shipyard|lighthouse|printing (?:house|press)|gaming (?:house|hall)|"
    r"auction house|counting house|trading post|distillery|foundry|glassworks|salt works|fishery|ranch|windmill|"
    r"watermill|playhouse|opera house|music hall|toll bridge|toll house|hospital|school|"
    # and what is only a piece of paper, but earns all the same
    r"(?:trade|trading|toll|fishing|mining|landing|market|import|water) rights|monopoly|concession|franchise|"
    r"(?:trade|trading|import|brewing) (?:licen[cs]e|charter))"
)
BUSINESS = re.compile(
    rf"\b(?:business(?:es)?|invest(?:ment|ors?)?|ventures?|for sale|(?:looking for|needs?|put in|make) money)\b|\b(?:buy|own|purchase|run|take over)\b[^.!?]{{0,40}}"
    rf"\b{_PLACE}\b", re.I,
)  # fmt: skip
_A_PLACE = re.compile(
    rf"\b(?P<name>(?:[A-Z][\w-]+(?: [A-Z][\w-]+)?['’]s )?(?:(?!the\b|this\b|that\b|your\b|my\b|his\b|her\b|"
    rf"a\b|for\b|own\b)[a-z-]+ )?{_PLACE})\b"
)  # fmt: skip
# "The Grand Theater", with its capitals on.
_A_TITLE = re.compile(rf"\b[Tt]he (?P<name>(?:[A-Z][\w'’-]+ )*(?=[A-Z])(?i:{_PLACE}))\b")
# "the silk trade rights": nobody writes that with capitals, but nobody means anything else by it.
_A_RIGHT = re.compile(
    r"\b(?:trade|trading|toll|fishing|mining|landing|import|water) rights\b", re.I
)
_BUYING = re.compile(
    r"\b(?:buy|purchase|pay|take over|deal|agree|hand|count|give|lease|you can (?:take|have))\b",
    re.I,
)
_YOURS = re.compile(
    r"\byours\b|\bnew owner\b|\b(?:now|you) own\b|\bbelongs? to you\b|\bdeeds?\b|\bsign\w* (?:it )?over\b|"
    r"\bkeys?\b|\b(?:secur\w+|with|sign\w*) (?:you )?(?:the|this|your|a) (?:lease|deal)\b|\bdeal (?:is )?sealed\b|"
    r"\bseal\w* the deal\b|\bsigns? (?:the|a) (?:contract|papers|deed|transfer)\b|\btransfers? the \w+", re.I,
)  # fmt: skip
_TROUBLES = (
    ("the lock has been changed, and it wasn't you who changed it",
     "A cousin of the last owner says it was never his to sell."),
    ("nobody has come in for a week, and across the street they are laughing",
     "Somebody is telling people that there's a curse on it, and has bought chalk to prove it."),
    ("things go missing at night, always the second-best ones",
     "A child sleeps in the roof, and leaves a coin for each thing taken."),
    ("a man with a ledger says there are nine years of dues to pay",
     "The ledger is real. The man isn't: the real one is locked in his own office."),
)  # fmt: skip


# "I'll tell everybody at my theater": a place that's the hero's already isn't what they're buying.
_OWN_PLACE = re.compile(
    rf"\b(?:my|our)(?: own)?(?: [\w'’-]+){{0,3}}? {_PLACE}\b(?! (?:now|from (?:now|today)))", re.I
)
_YOUR_PLACE = re.compile(rf"\byour(?: own)?(?: [\w'’-]+){{0,3}}? {_PLACE}\b", re.I)


def _be(title: str) -> str:
    return "are" if re.search(r"[^'’s]s$", title) else "is"


def _same_title(one: str, other: str) -> bool:
    return one.casefold().removeprefix("the ") == other.casefold().removeprefix("the ")


def _event_key(title: str) -> str:
    return "own:" + "-".join(re.findall(r"[a-z]+", title.casefold()))[:32]


def _from(event: dict[str, Any]) -> Holding | None:
    """What an event is about: one of the list, or a place bought in the story."""
    if event["key"] in BY_KEY:
        one = BY_KEY[event["key"]]
        # Bought for a song: then it earns for a song, too.
        return replace(one, price=int(event["price"])) if event.get("price") else one
    if "title" not in event:
        return None
    if re.fullmatch(r"The (?:Is|Are|Be|Was|That's|It's) Mine", event["title"]):
        event = {
            **event,
            "title": "The Lucky Mine",
        }  # version 1.2 heard a mine in "the deal is mine"
    from dndllm26.game.shares import TROUBLES as OF_SHARES

    part = " Share in " in event["title"]
    troubles = OF_SHARES if part else _TROUBLES
    trouble, twist = troubles[len(event["title"]) % len(troubles)]
    return Holding(event["key"], event["title"], int(event["price"]), event["who"],
                   "who sends your part" if part else "who minds the place", "", trouble, twist,
                   event["title"].partition(" Share in ")[2] or event["title"], False,
                   int(event.get("weekly", 0)))  # fmt: skip


def _name_of(action: str, told: str) -> str:
    """What to call a place bought in the story: "Marlon's Spice Stall"."""
    if titled := _A_TITLE.search(action) or _A_TITLE.search(told):
        return f"The {titled['name'].replace('’', chr(39))}"
    named = [found["name"] for found in _A_PLACE.finditer(action)]
    noun = max(named, key=len)
    # "his stall": the story may have a fuller name for the same thing
    kind = noun.split()[-1].casefold()
    fuller = [
        found["name"] for text in (action, told) for found in _A_PLACE.finditer(text)
        if found["name"].casefold().endswith(kind) and re.search(r"['’]s ", found["name"])
    ]  # fmt: skip
    name = fuller[0] if fuller else noun
    if not re.search(r"['’]s ", name):
        owner = re.search(
            r"\b(?:pay|give|hand|tell|from|to|with|buy) (?P<who>[A-Z][a-z]+)\b", action
        )
        if owner:
            name = f"{owner['who']}'s {name}"
    title = " ".join(word[:1].upper() + word[1:] for word in name.replace("’", "'").split())
    return title if "'" in title else f"The {title}"


def bought_in_story(
    session: Session, campaign_id: int, action: str, told: str, lost: Sequence[str]
) -> str:
    """The hero pays for a stall or an inn, and the story says it's theirs: then it is, and it
    earns like any other. Returns the line for the story. No commit."""
    from dndllm26.game.coins import _coin
    from dndllm26.game.inventory import COIN_VALUES
    from dndllm26.game.market import purse_copper

    hero = _hero(session, campaign_id)
    if owned(session, campaign_id):
        if not re.search(r"\b(?:new|now|next)\b", action, re.I):
            action = _OWN_PLACE.sub(" ", action)
        if not _YOURS.search(_YOUR_PLACE.sub(" ", told)) or not re.search(
            rf"\b{_PLACE}\b", action, re.I
        ):
            told = _YOUR_PLACE.sub(" ", told)
    coins = [coin for item in lost if (coin := _coin(item)) and coin[1]]
    paid = sum(int(amount or 0) * COIN_VALUES[name] for name, amount in coins) // 100
    place = next(
        (found for text in (action, told) for one in (_A_TITLE, _A_PLACE) if (found := one.search(text))),
        None,
    )  # fmt: skip
    if hero is None or paid * 100 > purse_copper(hero):
        return ""  # nobody sells for money that isn't there
    if line := _from_the_list(session, campaign_id, action, told, paid):
        return line
    from dndllm26.game.deals import _named

    if any(
        one.for_sale and _named(action, one.who, "") for one, _bad in owned(session, campaign_id)
    ):
        return ""  # Tam Weir's barges, once more
    if line := _part_of(session, campaign_id, action, told, paid):
        return line
    if paid < 20 or place is None or not (_BUYING.search(action) and _YOURS.search(told)):
        return ""
    if not re.search(rf"\b{_PLACE}\b", action, re.I):
        return ""
    title = _name_of(action, told)
    if any(one.key == _event_key(title) for one, _bad in owned(session, campaign_id)):
        return ""
    return _bought(session, campaign_id, title, paid)


def _part_of(
    session: Session, campaign_id: int, action: str, told: str, paid: int, *, late: bool = False
) -> str:
    """ "One share in the Silver Vein, please": a part of somebody else's business. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.deals import _named, _open_to_money
    from dndllm26.game.shares import share_in, signed, title_for, weekly_from, who_sells

    thing = share_in(action, told)
    if paid < 20 or not thing or not signed(action, told):
        return ""
    if any(_same_title(thing, one.title) for one, _bad in owned(session, campaign_id)):
        return ""  # a part of what's all the hero's already
    if any(_named(f"{action} {told}", each["who"], each["title"])
           for each in _open_to_money(session, campaign_id)):  # fmt: skip
        return ""  # a stake in a venture: that comes back once, and not every week
    have = [one.title for event in _events(session, campaign_id, BOUGHT) if (one := _from(event))]
    title = title_for(thing, have)
    if late and title != title_for(thing, []):
        return ""  # it has been found already
    who = who_sells(session, campaign_id, f"{action} {told}")
    if not who:
        who = random.Random(f"{campaign_id}:{title}").choice(_people())
    price = paid // WEEKLY * WEEKLY
    weekly = max(1, weekly_from(told, _just_said(session, campaign_id), paid, price // WEEKLY))
    add_event(session, campaign_id, BOUGHT,
              {"key": _event_key(title), "title": title, "price": price, "who": who, "weekly": weekly})  # fmt: skip
    hero = _hero(session, campaign_id)
    if hero is not None:  # "share in the silver vein", as a thing in the pack
        pack = without_titles(session, campaign_id, json.loads(hero.inventory_json or "[]"))
        hero.inventory_json = json.dumps(pack, ensure_ascii=False)
        session.add(hero)
    return _say(
        session, campaign_id,
        f"{title} is yours. {who} sends your part every week: about {weekly:,} gp.",
    )  # fmt: skip


def _people() -> list[str]:
    from dndllm26.game.jobs import MEN, WOMEN

    return list(WOMEN + MEN)


def _just_said(session: Session, campaign_id: int) -> str:
    """The scene before this one: "it pays 250 gold pieces a week"."""
    rows = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
        .limit(3)
    ).all()
    return " ".join(rows)


def _bought(session: Session, campaign_id: int, title: str, paid: int) -> str:
    """A place of the story's own is the hero's from today, for what they paid. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.jobs import MEN, WOMEN

    key = _event_key(title)
    who = random.Random(f"{campaign_id}:{key}").choice(WOMEN + MEN)
    price = paid // WEEKLY * WEEKLY
    add_event(
        session, campaign_id, BOUGHT, {"key": key, "title": title, "price": price, "who": who}
    )
    them, they = ("them", "they") if _be(title) == "are" else ("it", "it")
    return _say(
        session, campaign_id,
        f"{title} {_be(title)} yours. {who} minds {them} for you, and {they} should bring in about "
        f"{price // WEEKLY:,} gp a week.",
    )  # fmt: skip


def _from_the_list(session: Session, campaign_id: int, action: str, told: str, paid: int) -> str:
    """ "2,800 for the barges? Deal, Tam!": what Tam Weir has for sale, at the price they agreed on."""
    from dndllm26.game.deals import _named

    if not (paid and _BUYING.search(action) and _YOURS.search(told)):
        return ""
    ever = {one["key"] for one in _events(session, campaign_id, BOUGHT)}
    meant = [
        one for one in HOLDINGS
        if one.for_sale and one.key not in ever and one.price * 2 <= paid * 3 <= one.price * 5
        and _named(f"{action} {told}", one.who, one.title)
    ]  # fmt: skip
    song = 0
    if not meant:  # "Twelve thousand, and The Grand Theater is yours", half of what it's worth
        text = f"{action} {told}".casefold()
        meant = [
            one for one in HOLDINGS
            if one.for_sale and one.key not in ever and one.price <= paid * 4 and paid < one.price
            and one.title.casefold() in text
        ]  # fmt: skip
        song = paid // WEEKLY * WEEKLY
    if len(meant) != 1:
        return ""
    one = replace(meant[0], price=song) if song else meant[0]
    take_over(session, campaign_id, one.key, song)
    hero = _hero(session, campaign_id)
    if hero is not None:  # "barge (6)" went into the pack when the story said so
        pack = json.loads(hero.inventory_json or "[]")
        hero.inventory_json = json.dumps(without_buildings(pack), ensure_ascii=False)
        session.add(hero)
    line = _say(
        session, campaign_id,
        f"{one.title} {_be(one.title)} yours, for {paid:,} gp. {one.who}, {one.role}, runs it, and sends about "
        f"{one.weekly:,} gp a week.",
    )  # fmt: skip
    wish_come_true(session, campaign_id, one.title)
    return line


def wish_come_true(
    session: Session, campaign_id: int, title: str,
    wish: str = r"buy\w*|purchase|acquire|own|take over",
) -> None:  # fmt: skip
    """ "Barge Purchase" is over once the barges are the hero's; "Salt Trade" once the salt is sold."""
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.progression import finish_quest

    campaign = session.get(Campaign, campaign_id)
    jobs = {one["title"] for one in open_jobs(session, campaign_id)}
    things = {word.rstrip("s") for word in re.findall(r"[a-z]{4,}", title.casefold())}
    for quest in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        words = {word.rstrip("s") for word in re.findall(r"[a-z]{4,}", quest.title.casefold())}
        wants = re.search(rf"\b(?:{wish})\b", quest.title, re.I)
        if campaign and wants and words & things and quest.title not in jobs:
            finish_quest(session, campaign, quest)


def found_again(session: Session, campaign_id: int) -> str:
    """A business from the list that was paid for a few moves ago, and that the game missed at the
    time. Returns the line for the story. No commit."""
    rows = session.exec(
        select(GameEvent)
        .where(
            GameEvent.campaign_id == campaign_id,
            col(GameEvent.event_type).in_(("player_action", "inventory_changed")),
        )
        .order_by(col(GameEvent.id).desc())
        .limit(80)
    ).all()
    from dndllm26.game.coins import _coin
    from dndllm26.game.inventory import COIN_VALUES

    bought = _events(session, campaign_id, BOUGHT)
    for at, row in enumerate(rows):
        if row.event_type != "inventory_changed":
            continue
        coins = [
            coin for item in json.loads(row.payload_json).get("lost", [])
            if (coin := _coin(str(item))) and coin[1]
        ]  # fmt: skip
        paid = sum(int(amount or 0) * COIN_VALUES[name] for name, amount in coins) // 100
        move = next((one for one in rows[at:] if one.event_type == "player_action"), None)
        if paid < 60 or move is None:
            continue
        after = next(
            (one.id for one in reversed(rows[:at]) if one.event_type == "player_action"), None
        )
        if any((move.id or 0) < one["id"] < (after or one["id"] + 1) for one in bought):
            continue  # the game took note of that purchase at the time
        action = str(json.loads(move.payload_json).get("content", ""))
        said = session.exec(
            select(Turn.id)
            .where(
                Turn.campaign_id == campaign_id, Turn.speaker == "Player", Turn.content == action
            )
            .order_by(col(Turn.id).desc())
        ).first()
        told = session.exec(
            select(Turn.content)
            .where(
                Turn.campaign_id == campaign_id, Turn.speaker == "DM", col(Turn.id) > (said or 0)
            )
            .order_by(col(Turn.id))
        ).first()
        if not (said and told):
            continue
        if line := _from_the_list(session, campaign_id, action, told, paid) or _part_of(
            session, campaign_id, action, told, paid, late=True
        ):
            return line
        # Or a place that no list has: "the lease of the Mint".
        titled = _A_TITLE.search(action) or _A_RIGHT.search(action)
        if titled and _BUYING.search(action) and _YOURS.search(told):
            title = _name_of(action, told)
            ever = [place.title for one in bought if (place := _from(one))]
            if not any(_same_title(title, one) for one in ever):
                return _bought(session, campaign_id, title, paid)
    return ""


def without_buildings(gained: Sequence[str]) -> list[str]:
    """Nobody carries a stall in a pack."""
    return [item for item in gained if not _is_a_building(item)]


def without_titles(session: Session, campaign_id: int, gained: Sequence[str]) -> list[str]:
    """The papers of The Good Intention are no ship in the pack."""
    mine = {_plain(one.title) for one, _bad in owned(session, campaign_id)}
    return [item for item in gained if _plain(item) not in mine]


def _plain(title: str) -> str:
    """ "A Second Share in the Silver Vein" as "share in the silver vein"."""
    name = re.sub(r"^(?:the|an?|one|your|1) |\s*\(\d+\)$", "", title.casefold().strip())
    return re.sub(r"^(?:\w+ )?(?=shares? in )", "", name).replace("shares in ", "share in ")


def _is_a_building(item: str) -> bool:
    if re.search(r"\b(?:toy|model|miniature|carved|painted|paper|tiny)\b", item, re.I):
        return False
    return bool(re.search(rf"\b{_PLACE}$", re.sub(r"\s*\(\d+\)\s*$", "", item.strip()), re.I))


def _events(session: Session, campaign_id: int, *kinds: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, col(GameEvent.event_type).in_(kinds))
        .order_by(col(GameEvent.id))
    ).all()
    return [{**json.loads(row.payload_json), "id": row.id, "kind": row.event_type} for row in rows]


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def owned(session: Session, campaign_id: int) -> list[tuple[Holding, bool]]:
    """What the hero owns, the biggest first, and whether there is trouble there."""
    mine: dict[str, tuple[Holding, bool]] = {}
    for event in _events(session, campaign_id, BOUGHT, SOLD, TROUBLE, MENDED, RENAMED):
        key = event["key"]
        if event["kind"] == RENAMED:
            if key in mine:
                place, bad = mine[key]
                mine[key] = (replace(place, title=event["title"]), bad)
            continue
        if event["kind"] == SOLD:
            mine.pop(key, None)
        elif event["kind"] == BOUGHT and (place := _from(event)):
            # Version 1.28 could count a theater twice: the one on the list, and "one of the story's".
            if key in BY_KEY or not any(
                one.key in BY_KEY and _same_title(one.title, place.title) for one, _bad in mine.values()
            ):  # fmt: skip
                mine[key] = (place, False)
        elif key in mine:
            mine[key] = (mine[key][0], event["kind"] == TROUBLE)
    return sorted(mine.values(), key=lambda pair: -pair[0].price)


def _errand_title(session: Session, campaign_id: int, holding: Holding) -> str:
    """The second trouble at a place is a job of its own, with a name of its own."""
    times = sum(one["key"] == holding.key for one in _events(session, campaign_id, TROUBLE))
    return f"Trouble at {holding.title}" + (f" ({times})" if times > 1 else "")


def errand_done(session: Session, campaign_id: int, title: str) -> None:
    """A quest is finished: if it was trouble at one of the hero's places, that's over. No commit."""
    from dndllm26.game.campaigns import add_event

    for holding, bad in owned(session, campaign_id):
        if bad and title == _errand_title(session, campaign_id, holding):
            add_event(session, campaign_id, MENDED, {"key": holding.key})


def worth_of_holdings(session: Session, campaign_id: int) -> int:
    return sum(one.price for one, _bad in owned(session, campaign_id))


def _for_sale(session: Session, campaign_id: int, purse: int) -> list[Holding]:
    """The two biggest the hero could buy today, and the next one, to dream about."""
    mine = {one.key for one, _bad in owned(session, campaign_id)}
    free = [one for one in HOLDINGS if one.for_sale and one.key not in mine]
    can = [one for one in free if one.price <= purse]
    return can[-2:] + free[len(can) : len(can) + 1]


def holdings_view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import settled

    hero = _hero(session, campaign_id)
    purse = purse_copper(hero) // 100 if hero else 0
    here = settled(session, campaign_id)
    mine = owned(session, campaign_id)
    return {
        "owned": [
            {"key": one.key, "title": one.title, "who": one.who, "price": one.price,
             "weekly": one.weekly, "trouble": one.trouble if bad else "",
             "mend": one.price // MEND, "sells_for": _sells_for(one, bad)}
            for one, bad in mine
        ],
        "weekly": sum(one.weekly for one, bad in mine if not bad),
        "for_sale": [
            {"key": one.key, "title": one.title, "who": one.who, "role": one.role,
             "pitch": one.pitch, "price": one.price, "weekly": one.weekly,
             "can": one.price <= purse}
            for one in _for_sale(session, campaign_id, purse)
        ] if here else [],
    }  # fmt: skip


def _sells_for(holding: Holding, bad: bool) -> int:
    return holding.price * (5 if bad else 9) // 10


def _ready(
    session: Session, campaign_id: int, *, in_a_move: bool = False, there: bool = False
) -> Character:
    from dndllm26.game.progression import _require_idle, playable_campaign, settled

    playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    hero = _hero(session, campaign_id)
    if hero is None or not (there or settled(session, campaign_id)):
        raise ConflictError("There's no business to be done out here. Try in town.")
    return hero


def pay(hero: Character, gold: int) -> None:
    """Gold out of the hero's purse, or into it when it's negative."""
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.market import purse_copper

    if gold > 0 and gold * 100 > purse_copper(hero):
        raise ConflictError(f"{hero.name} doesn't have {gold:,} gp.")
    if gold:
        coins = [f"{abs(gold)} gp"]
        out, into = (coins, []) if gold > 0 else ([], coins)
        hero.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(hero.inventory_json or "[]"), into, out),
            ensure_ascii=False,
        )


def _say(session: Session, campaign_id: int, line: str) -> str:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    return line


def take_over(session: Session, campaign_id: int, key: str, price: int = 0) -> None:
    """The hero owns it from today, at its own price or for a song. No commit."""
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, BOUGHT, {"key": key} | ({"price": price} if price else {}))


def buy(session: Session, campaign_id: int, key: str, *, in_a_move: bool = False) -> str:
    from dndllm26.game.market import purse_copper

    hero = _ready(session, campaign_id, in_a_move=in_a_move)
    holding = next(
        (one for one in _for_sale(session, campaign_id, purse_copper(hero) // 100)
         if one.key == key), None,
    )  # fmt: skip
    if holding is None:
        raise NotFoundError("That isn't for sale.")
    pay(hero, holding.price)
    session.add(hero)
    take_over(session, campaign_id, key)
    line = _say(
        session, campaign_id,
        f"{hero.name} buys {holding.title} for {holding.price:,} gp. {holding.who}, {holding.role}, "
        f"runs it, and sends about {holding.weekly:,} gp a week.",
    )  # fmt: skip
    if not in_a_move:
        session.commit()
    return line


def _mine(session: Session, campaign_id: int, key: str) -> tuple[Holding, bool]:
    found = next((pair for pair in owned(session, campaign_id) if pair[0].key == key), None)
    if found is None:
        raise NotFoundError("You don't own that.")
    return found


def rename(session: Session, campaign_id: int, key: str, name: str) -> str:
    """A new sign over the door. It's the same place, and earns the same."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.jobs import open_jobs

    hero = _ready(session, campaign_id, there=True)
    holding, _bad = _mine(session, campaign_id, key)
    title = " ".join(re.sub(r"[^\w '’&!-]", " ", name).split())[:48].strip()
    if len(title) < 3 or not title[0].isalnum():
        raise ValidationError("Give it a name of at least three letters.")
    title = title[0].upper() + title[1:]
    if title == holding.title:
        return ""
    if any(
        one.key != key and _same_title(one.title, title)
        for one, _bad in owned(session, campaign_id)
    ):
        raise ConflictError(f"{hero.name} already owns a place called {title}.")
    if any(holding.title in str(job["title"]) for job in open_jobs(session, campaign_id)):
        raise ConflictError(
            "See to the trouble there first, or nobody will know which place is meant."
        )
    add_event(session, campaign_id, RENAMED, {"key": key, "title": title})
    line = _say(session, campaign_id, f"A new sign goes up: {holding.title} is now called {title}.")
    session.commit()
    return line


def sell(session: Session, campaign_id: int, key: str) -> str:
    from dndllm26.game.campaigns import add_event

    hero = _ready(session, campaign_id)
    holding, bad = _mine(session, campaign_id, key)
    price = _sells_for(holding, bad)
    pay(hero, -price)
    session.add(hero)
    add_event(session, campaign_id, SOLD, {"key": key})
    line = _say(session, campaign_id, f"{hero.name} sells {holding.title} for {price:,} gp.")
    session.commit()
    return line


def mend_all(session: Session, campaign_id: int) -> str:
    """Seven troubles, and one purse: the cheapest first, as far as the gold goes."""
    hero = _ready(session, campaign_id)
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.market import purse_copper

    bad = sorted((one for one, trouble in owned(session, campaign_id) if trouble), key=lambda one: one.price)  # fmt: skip
    if not bad:
        raise ConflictError("All is well, everywhere.")
    left, seen, spent = purse_copper(hero) // 100, [], 0
    for one in bad:
        cost = one.price // MEND
        if spent + cost > left:
            break
        spent += cost
        seen.append(one)
        add_event(session, campaign_id, MENDED, {"key": one.key})
    if not seen:
        raise ConflictError("There isn't enough in the purse for the smallest of them.")
    pay(hero, spent)
    session.add(hero)
    rest = f" The purse is empty before {bad[len(seen)].title} is seen to." if len(seen) < len(bad) else ""  # fmt: skip
    what = seen[0].title if len(seen) == 1 else f"{len(seen)} of their businesses"
    line = _say(
        session, campaign_id,
        f"{hero.name} sends {spent:,} gp and a good many sensible people to {what}. By evening {'it is' if len(seen) == 1 else 'they are'} open again.{rest}",
    )  # fmt: skip
    session.commit()
    return line


def mend(
    session: Session, campaign_id: int, key: str, *, in_person: bool, in_a_move: bool = False
) -> str:
    """See to trouble: with money, or by taking it on as a job."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.jobs import MOST as MOST_JOBS
    from dndllm26.game.jobs import give, open_jobs

    # Down a mine of their own an owner can see to it, too.
    hero = _ready(session, campaign_id, in_a_move=in_a_move, there=in_person and in_a_move)
    holding, bad = _mine(session, campaign_id, key)
    if not bad:
        raise ConflictError(f"All is well at {holding.title}.")
    if not in_person:
        cost = holding.price // MEND
        pay(hero, cost)
        session.add(hero)
        add_event(session, campaign_id, MENDED, {"key": key})
        line = _say(
            session, campaign_id,
            f"{hero.name} sends {cost:,} gp and two sensible people to {holding.title}. By evening "
            "it's open again.",
        )  # fmt: skip
    else:
        jobs = open_jobs(session, campaign_id)
        title = _errand_title(session, campaign_id, holding)
        if any(one["title"] == title for one in jobs):
            raise ConflictError("You've already promised to see to it.")
        if len(jobs) >= MOST_JOBS:
            raise ConflictError(f"{MOST_JOBS} jobs at a time is plenty. Finish one first.")
        line = give(session, campaign_id, {
            "key": f"holding:{key}", "title": title, "who": holding.who,
            "role": holding.role, "pitch": f"Come quickly: {holding.trouble}.",
            "pay": holding.weekly, "risk": "May come to a fight", "spot": holding.spot,
            "twist": holding.twist, "foes": "",
            "done": "the trouble there is over",
        }, milestone=1)  # fmt: skip
    if not in_a_move:
        session.commit()
    return line


_LOOKS_IN = re.compile(
    r"\b(?:trouble|problem|wrong|what(?:'s| is| has| was) (?:happen\w*|going on|the matter)|what happened|"
    r"investigat\w*|look(?:ing)? into|see(?:ing)? to|find(?:ing)? out|sort(?:ing)? (?:it|this|that|things)|"
    r"deal(?:ing)? with|get to the bottom)\b", re.I,
)  # fmt: skip
_SEARCHES = re.compile(
    r"\?|\b(?:search|inspect|examine|look (?:at|around|for|under)|check|watch)\b", re.I
)
# Words of a trouble that anybody uses about anything.
_EVERYDAY = {
    "night", "every", "everybody", "nobody", "somebody", "leave", "comes", "moved", "over", "with", "have",
    "gone", "across", "admits", "stretched", "that", "from", "they", "there", "their", "what", "when",
}  # fmt: skip


def see_to_it(session: Session, campaign_id: int, action: str) -> str:
    """The owner asks what's wrong at a place of theirs, or looks for it there: that is taking it on,
    and the GM hears what is behind it. No commit."""
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    said = action.casefold().replace("’", "'")
    if "?" not in said and re.search(
        r"\b(?:story|stories|tale|speech|song|on (?:the )?stage)\b", said
    ):
        return ""  # the fruit stall, in the story of a life
    here = (state.current_location if state else "").casefold().replace("’", "'")
    for holding, bad in owned(session, campaign_id):
        if not bad:
            continue
        title = holding.title.casefold().removeprefix("the ")
        about = [
            word for word in re.findall(r"[a-z]{4,}", holding.trouble.casefold())
            if word not in _EVERYDAY and word.removesuffix("s") not in title
        ]  # fmt: skip
        asks = bool(_LOOKS_IN.search(said)) or any(
            re.search(rf"\b{word.removesuffix('s')}s?\b", said) for word in about
        )
        named = title in said or holding.who.casefold() in said
        if (asks and (named or title in here)) or (title in here and _SEARCHES.search(said)):
            try:
                return mend(session, campaign_id, holding.key, in_person=True, in_a_move=True)
            except ConflictError:
                return ""
    return ""


_ALL_SETTLED = re.compile(
    r"\b(?:(?:is|are|been|now|all|matter|debts?|dues|trouble|dispute|claim) (?:now |finally |all |fully )?"
    r"(?:settled|resolved|sorted(?: out)?|over|dealt with|taken care of|paid in full|cleared)|back to normal|"
    r"(?:return|get|go)(?:s|es)? (?:back )?to (?:its|their|your)?\s?(?:proper|normal|usual)|no more trouble|"
    r"(?:open|running|working) again)\b(?! (?:if|when|once|until|unless))", re.I,
)  # fmt: skip
_NOT_YET = re.compile(
    r"\b(?:not|never|until|unless|if|once|when|before|isn't|aren't|won't|yet)\b", re.I
)


def settled_in_story(session: Session, campaign_id: int, action: str, told: str) -> str:
    """The owner paid the nine years of dues before anybody called it an errand, and the clerk says
    that everything is settled: then the money comes in again. Returns the line. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.jobs import open_jobs

    said = f"{action} {told}".casefold().replace("’", "'")
    over = [
        part for part in re.split(r"(?<=[.!?])\s+", told.replace("’", "'"))
        if _ALL_SETTLED.search(part) and not _NOT_YET.search(part)
    ]  # fmt: skip
    if not over:
        return ""
    taken = {one["title"] for one in open_jobs(session, campaign_id)}
    for holding, bad in owned(session, campaign_id):
        if not bad or _errand_title(session, campaign_id, holding) in taken:
            continue  # an errand ends the way every job does
        about = {
            word.removesuffix("s") for word in re.findall(r"[a-z]{4,}", holding.trouble.casefold())
            if word not in _EVERYDAY
        }  # fmt: skip
        close = sum(re.search(rf"\b{word}s?\b", said) is not None for word in about)
        if holding.title.casefold().removeprefix("the ") in said and close:
            add_event(session, campaign_id, MENDED, {"key": holding.key})
            return _say(
                session, campaign_id,
                f"The trouble at {holding.title} is over, and the takings come in again.",
            )  # fmt: skip
    return ""


def week_passes(
    session: Session, campaign_id: int, before: int, day: int, dice: RandomSource | None = None
) -> list[str]:
    """New days: for every week's end among them, everything the hero owns pays. No commit."""
    from dndllm26.game.campaigns import add_event

    weeks = day // 7 - before // 7
    hero = _hero(session, campaign_id) if weeks > 0 else None
    mine = owned(session, campaign_id) if hero else []
    if hero is None or not mine:
        return []
    shut = {one.key for one, bad in mine if bad}
    total, news = 0, []
    for _week in range(weeks):
        for one, _bad in mine:
            if one.key in shut:
                continue
            roll = roll_formula("1d20", random_source=dice).total
            total += one.weekly * next(part for top, part in WEEK if roll <= top) // 100
            if roll == 1:
                shut.add(one.key)
                add_event(session, campaign_id, TROUBLE, {"key": one.key})
                news.append(
                    f"Trouble at {one.title}: {one.trouble}. {one.who} sends for you, and nothing "
                    "comes in until it's settled."
                )
    total = _shares(session, campaign_id, total)
    pay(hero, -total)
    session.add(hero)
    if total:
        what = mine[0][0].title if len(mine) == 1 else f"your {len(mine)} businesses"
        span = "The week's" if weeks == 1 else f"{weeks} weeks'"
        news.insert(0, f"{span} takings from {what}: {total:,} gp.")
    for line in news:
        _say(session, campaign_id, line)
    if news:
        from dndllm26.game.fortunes import climb

        climb(session, campaign_id)
    return news


def good_day(session: Session, campaign_id: int, place: str) -> str:
    """The hero stands in their own shop and does something well: half a week's takings more, once
    a week for each. Returns the line for the story. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time

    here = place.casefold().replace("’", "'")
    mine = [
        one for one, bad in owned(session, campaign_id)
        if not bad and one.title.casefold().removeprefix("the ") in here
    ]  # fmt: skip
    hero = _hero(session, campaign_id)
    if not mine or hero is None:
        return ""
    day = current_time(session, campaign_id)[0]
    last = [one["day"] for one in _events(session, campaign_id, GOOD_DAY)
            if one["key"] == mine[0].key]  # fmt: skip
    extra = _shares(session, campaign_id, mine[0].weekly // 2)
    if extra < 1 or (last and day - last[-1] < 7):
        return ""
    pay(hero, -extra)
    session.add(hero)
    add_event(session, campaign_id, GOOD_DAY, {"key": mine[0].key, "day": day})
    return _say(
        session, campaign_id, f"A good day at {mine[0].title}: {extra:,} gp more than usual."
    )


_TAKINGS = re.compile(
    r"\b(?:takings?|earned|earnings?|earns?|profits?|proceeds|revenue|till|cash ?box|day's (?:money|sales|coin)|"
    r"(?:sales|ledger)\b[^.!?]{0,60}\b(?:gold|silver|coins?))\b", re.I,
)  # fmt: skip


def without_takings(
    session: Session, campaign_id: int, gained: Sequence[str], told: str, place: str
) -> list[str]:
    """What the hero's own business earns is paid at the week's end, so a scene that counts the
    till doesn't pay it too."""
    from dndllm26.game.coins import _coin

    if not _TAKINGS.search(told) or not any(_coin(item) for item in gained):
        return list(gained)
    about = f"{place} {told}".casefold().replace("’", "'")
    mine = [one.title.casefold().removeprefix("the ") for one, _bad in owned(session, campaign_id)]
    if not mine or not (any(title in about for title in mine) or re.search(
        rf"\byour (?:\w+ )?{_PLACE}\b", told, re.I)):  # fmt: skip
        return list(gained)
    return [item for item in gained if _coin(item) is None]


def _shares(session: Session, campaign_id: int, total: int) -> int:
    """What's left when whoever bought a tenth of everything has had theirs."""
    tenths = len(_events(session, campaign_id, "tenth_sold"))
    return total * max(0, 10 - tenths) // 10


_FOR_SALE = re.compile(
    r"(?:^Businesses for sale[^:]*: |; )(?P<title>[^,;.]+), [\d,]+ gp, ask (?P<who>[^,;.]+),"
)


def after_a_business(action: str, for_sale: str) -> bool:
    """Whether the move asks after a business: "what does The Grand Theater earn in a week?" too."""
    if BUSINESS.search(action):
        return True
    said = action.casefold()
    return any(
        one["title"].casefold().removeprefix("the ") in said or one["who"].casefold() in said
        for one in _FOR_SALE.finditer(for_sale)
    )


def for_sale_here(session: Session, campaign_id: int) -> str:
    """For the GM, when the player asks after a business to buy: what the Journal shows too."""
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import settled

    hero = _hero(session, campaign_id)
    if hero is None:
        return ""
    # Out on the salt pans "I go home and buy the theater" still wants its real price.
    town = (
        "in town" if settled(session, campaign_id) else "back in town, for when the hero is there"
    )
    shown = _for_sale(session, campaign_id, purse_copper(hero) // 100)
    names = "; ".join(f"{one.title}, {one.price:,} gp, ask {one.who}, {one.role}" for one in shown)
    from dndllm26.game.ventures import ventures_view

    seekers = "; ".join(
        f"{one['who']}, {one['role']}, for {one['title']} ({one['risk'].casefold()}, {one['weeks']} weeks)"
        for one in ventures_view(session, campaign_id)["offers"]
    )
    lines = []
    if names:
        lines.append(
            f"Businesses for sale {town}: {names}. Each earns about a twentieth of its price a week. "
            "Whoever is asked names one of these, or one the story has already named."
        )
    if seekers:
        lines.append(
            f"Looking for money today, to pay back with a profit or not at all: {seekers}."
        )
    return " ".join(lines)


def for_the_gm(session: Session, campaign_id: int) -> str:
    mine = owned(session, campaign_id)
    if not mine:
        return ""
    from dndllm26.game.pronouns import known_as

    def runs(one: Holding) -> str:
        word = known_as(one.who)
        return f"{one.who} ({word})" if word else one.who

    names = "; ".join(f"{one.title} (run by {runs(one)}, {one.role})" for one, _bad in mine[:5])
    more = f" and {len(mine) - 5} smaller ones" if len(mine) > 5 else ""
    bad = [f"At {one.title} {one.trouble}." for one, trouble in mine if trouble]
    weekly = sum(one.weekly for one, trouble in mine if not trouble)
    pay_day = (
        f"Their takings, about {weekly:,} gp a week, reach the purse by themselves at the week's end: "
        "a scene may say what a day brings in (a seventh of that), but nobody hands it over."
    )
    from dndllm26.game.ventures import CARGO, at_work, ventures_view

    sailing = {one.key: one for one in CARGO.values()}
    away = [
        f"{sailing[one['key']].who} is away with the hero's cargo, {sailing[one['key']].title}, until about day "
        f"{one['due']}, boat and all, and not in town: news of them comes by letter."
        for one in at_work(session, campaign_id) if one["key"] in sailing
    ]  # fmt: skip
    boats = [
        f"{one['who']} can take cargo of the hero's own, {one['title']}: up to {one['most']:,} gp of it, "
        f"{one['weeks']} weeks there and back, and it usually earns about a fifth more."
        for one in ventures_view(session, campaign_id)["cargo"][:1]
    ]
    return " ".join(
        [f"The hero owns businesses: {names}{more}. {pay_day}", *bad[:2], *away, *boats]
    )

"""Made by hand: gear, potions and spell scrolls, by the 2024 rules.

Whoever knows the trade pays half an item's price for the material and works a day for every 10 gp it
is worth. A friend with the same trade helps, and the days are shared out. A Potion of Healing takes a
day and 25 gp; a scroll takes what its level asks, from whoever has the spell ready. A new trade takes
ten weeks, less the pupil's Intelligence modifier, at 25 gp a week. Big work and lessons carry on where
they stopped.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.backgrounds import background_of, own_tool
from dndllm26.game.feats import has_feat
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.market import STOCK, price_text, purse_copper
from dndllm26.game.scrolls import SCROLLS, label, scroll_name, spell_level

TRADES, LEARNING, MAKING = "trades", "learning", "making"
KEPT = (TRADES, LEARNING, MAKING)  # what a night's sleep doesn't take away
LONGEST = 28  # days in one go; bigger work goes on next time
MOST = 20
LESSON_WEEKS, LESSON_GP = 10, 25


@dataclass(frozen=True)
class Trade:
    name: str
    does: str
    makes: tuple[str, ...] = ()
    kit: bool = False  # a kit rather than an artisan's trade: no free pick for artisans


_IRON = (
    "dagger", "handaxe", "javelin", "light hammer", "mace", "sickle", "spear", "shortsword", "scimitar", "rapier",
    "longsword", "battleaxe", "flail", "warhammer", "war pick", "morningstar", "trident", "greataxe", "greatsword",
    "maul", "glaive", "halberd", "lance", "pike", "shield", "chain shirt", "scale mail", "breastplate",
    "half plate armor", "ring mail", "chain mail", "splint armor", "plate armor", "ball bearings", "bucket",
    "caltrops", "chain", "crowbar", "firearm bullets", "grappling hook", "iron pot", "iron spikes", "sling bullets",
)  # fmt: skip
TRADE: dict[str, Trade] = {
    "smith": Trade("Smith's tools", "blades, shields, metal armour and ironware", _IRON),
    "leatherworker": Trade("Leatherworker's tools", "leather and hide armour, slings, whips, packs and pouches",
                           ("leather armor", "studded leather armor", "hide armor", "sling", "whip", "backpack",
                            "map case", "parchment", "pouch", "quiver", "waterskin")),
    "woodcarver": Trade("Woodcarver's tools", "bows, crossbows, arrows, staffs and wands",
                        ("shortbow", "longbow", "light crossbow", "heavy crossbow", "hand crossbow", "dart", "arrows",
                         "crossbow bolts", "club", "greatclub", "quarterstaff", "arcane wand", "yew wand",
                         "sprig of mistletoe", "ink pen")),
    "carpenter": Trade("Carpenter's tools", "clubs, staffs, chests, ladders and torches",
                       ("club", "greatclub", "quarterstaff", "barrel", "chest", "ladder", "pole", "portable ram",
                        "torch")),
    "weaver": Trade("Weaver's tools", "padded armour, clothes, nets, tents and rope",
                    ("padded armor", "basket", "bedroll", "blanket", "fine clothes", "net", "robe", "rope", "sack",
                     "string", "tent", "traveler's clothes")),
    "alchemist": Trade("Alchemist's supplies", "acid, alchemist's fire, oil and perfume",
                       ("vial of acid", "alchemist's fire", "component pouch", "flask of oil", "paper", "perfume")),
    "brewer": Trade("Brewer's supplies", "antitoxin, and something to drink", ("antitoxin",)),
    "cook": Trade("Cook's utensils", "rations for the road", ("rations",)),
    "tinker": Trade("Tinker's tools", "lanterns, locks, traps, bells and firearms",
                    ("musket", "pistol", "bell", "bullseye lantern", "flask", "hooded lantern", "hunting trap", "lock",
                     "manacles", "mirror", "shovel", "signal whistle", "tinderbox")),
    "calligrapher": Trade("Calligrapher's supplies", "ink, and spell scrolls for those who can cast", ("ink",)),
    "cartographer": Trade("Cartographer's tools", "maps", ("map of the region",)),
    "cobbler": Trade("Cobbler's tools", "climbing gear, and boots that fit", ("climber's kit",)),
    "glassblower": Trade("Glassblower's tools", "bottles, lenses and vials",
                         ("glass bottle", "magnifying glass", "spyglass", "vial")),
    "jeweler": Trade("Jeweler's tools", "holy symbols and arcane crystals",
                     ("arcane crystal", "arcane orb", "holy symbol")),
    "mason": Trade("Mason's tools", "block and tackle, and walls that stay up", ("block and tackle",)),
    "potter": Trade("Potter's tools", "jugs and lamps", ("jug", "lamp")),
    "disguise": Trade("Disguise kit", "costumes", ("costume",), kit=True),
    "poisoner": Trade("Poisoner's kit", "basic poison", ("basic poison",), kit=True),
    "herbalism": Trade("Herbalism kit", "healing potions, healer's kits, candles and antitoxin",
                       ("healing potion", "healer's kit", "antitoxin", "candle"), kit=True),
}  # fmt: skip
# What each background's 2024 tool is worth here. Thieves' tools, games and instruments make nothing.
_PAST = {
    "acolyte": "calligrapher", "sage": "calligrapher", "scribe": "calligrapher", "farmer": "carpenter",
    "hermit": "herbalism",
}  # fmt: skip
_CLASS = {"Druid": "herbalism"}
_PRICE = {name: (price, bundle) for name, price, shelf, bundle in STOCK if shelf != "Services"}
# Days and gold for a scroll of each level (2024).
SCROLL_WORK = {1: (1, 25), 2: (3, 100), 3: (5, 150), 4: (10, 1_000), 5: (25, 1_500), 6: (40, 10_000),
               7: (50, 12_500), 8: (60, 15_000), 9: (120, 50_000)}  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return dict(json.loads(character.resources_json or "{}"))


def _write(character: Character, sheet: dict[str, Any]) -> None:
    character.resources_json = json.dumps(sheet)


def trades(character: Character) -> list[str]:
    """What this hero can work at, keys of TRADE."""
    past = background_of(character.resources_json) or ""
    found = [
        _PAST.get(past) or own_tool(character.resources_json),
        _CLASS.get(character.character_class),
        *_sheet(character).get(TRADES, []),
    ]
    return [one for one in dict.fromkeys(found) if one in TRADE]


def still_to_pick(character: Character) -> int:
    """Trades that came with the hero's past and haven't been named yet: an artisan's own, three with
    the Crafter feat, and a monk's from the monastery."""
    past = background_of(character.resources_json)
    came = (
        (past in {"guild_artisan", "folk_hero"})
        + 3 * has_feat(character, "crafter")
        + (character.character_class == "Monk")
    )
    return max(0, came - int(_sheet(character).get("trades_picked", 0)))


def _writes_scrolls(character: Character) -> bool:
    return "calligrapher" in trades(character) or "Arcana" in json.loads(
        character.skills_json or "[]"
    )


@dataclass(frozen=True)
class Work:
    item: str  # as it goes in the pack
    trade: str  # what it takes
    days: int
    copper: int
    count: int = 1  # how many come of it


def _helpers(party: list[Character], trade: str) -> int:
    return sum(1 for one in party if one.current_hp > 0 and trade in trades(one))


def work_for(maker: Character, party: list[Character], item: str, count: int = 1) -> Work | None:
    """What it would take this hero to make so many of an item, or None if they can't."""
    from dndllm26.game.spell_lists import spells_of

    item = item.casefold().strip()
    if item.startswith("scroll of "):
        ready = {scroll_name(key): key for key in spells_of(maker) if key in SCROLLS}
        if item not in ready or not _writes_scrolls(maker):
            return None
        days, gold = SCROLL_WORK[spell_level(ready[item])]
        return Work(
            item, "Arcana or calligrapher's supplies", days * count, gold * 100 * count, count
        )
    trade = next((key for key in trades(maker) if item in TRADE[key].makes), None)
    if trade is None or item not in _PRICE:
        return None
    price, bundle = _PRICE[item]
    hands = max(1, _helpers(party, trade))
    days = count if item == "healing potion" else math.ceil(price * count / 1000)
    return Work(
        item, TRADE[trade].name, max(1, math.ceil(days / hands)), price * count // 2, bundle * count
    )


def _party(session: Session, campaign_id: int) -> tuple[Character, list[Character]]:
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())
    hero = next((one for one in party if one.role == "protagonist"), None)
    if hero is None:
        raise ConflictError("There is no hero here to do the work.")
    return hero, party


def _maker(party: list[Character], item: str, count: int) -> tuple[Character, Work] | None:
    """Whoever in the party makes it soonest, the hero first."""
    able = [
        (one, work) for one in sorted(party, key=lambda who: who.role != "protagonist")
        if one.current_hp > 0 and (work := work_for(one, party, item, count))
    ]  # fmt: skip
    return min(able, key=lambda pair: pair[1].days) if able else None


def bench(session: Session, campaign_id: int) -> dict[str, Any]:
    """Everything the workbench window shows."""
    from dndllm26.game.spell_lists import spells_of

    hero, party = _party(session, campaign_id)
    sheet = _sheet(hero)
    names = [
        item
        for item in _PRICE
        if any(item in TRADE[key].makes for one in party for key in trades(one))
    ]
    names += [
        scroll_name(key) for one in party if _writes_scrolls(one)
        for key in spells_of(one) if key in SCROLLS
    ]  # fmt: skip
    can = []
    for item in dict.fromkeys(names):
        found = _maker(party, item, 1)
        if found:
            who, work = found
            can.append({
                "item": item, "takes": work.trade, "who": who.name, "days": work.days,
                "cost": price_text(work.copper), "makes": work.count, "can": work.copper <= purse_copper(hero),
                "scroll": item.startswith("scroll of "),
            })  # fmt: skip
    lesson = sheet.get(LEARNING)
    return {
        "trades": [TRADE[key].name for key in trades(hero)],
        "to_pick": still_to_pick(hero),
        "can_make": can,
        "making": sheet.get(MAKING),
        "learning": {**lesson, "name": TRADE[lesson["trade"]].name} if lesson else None,
        "lessons": [
            {"trade": key, "name": one.name, "does": one.does, "free": not one.kit,
             "weeks": _weeks(hero)}
            for key, one in TRADE.items() if key not in trades(hero)
        ],
        "a_week": LESSON_GP,
    }  # fmt: skip


def _weeks(hero: Character) -> int:
    return max(1, LESSON_WEEKS - (int(hero.intelligence) - 10) // 2)


def pick_trade(session: Session, campaign_id: int, trade: str) -> dict[str, Any]:
    hero, _everyone = _party(session, campaign_id)
    if not still_to_pick(hero):
        raise ConflictError(f"{hero.name} has no trade left to name. A new one can be learned.")
    if trade not in TRADE or TRADE[trade].kit or trade in trades(hero):
        raise ValidationError("Choose an artisan's trade that isn't known yet.")
    sheet = _sheet(hero)
    sheet[TRADES] = [*sheet.get(TRADES, []), trade]
    sheet["trades_picked"] = int(sheet.get("trades_picked", 0)) + 1
    _write(hero, sheet)
    session.add(hero)
    session.commit()
    return bench(session, campaign_id)


def _pay(hero: Character, copper: int) -> None:
    if copper > purse_copper(hero):
        raise ConflictError(f"The material costs {price_text(copper)}, and the purse holds less.")
    pack = json.loads(hero.inventory_json or "[]")
    hero.inventory_json = json.dumps(apply_inventory_changes(pack, [], [f"{copper} cp"]))


def make(
    session: Session, campaign_id: int, item: str, count: int = 1, *, in_a_move: bool = False
) -> dict[str, Any]:
    """Start on something new: the material is bought, and the first days go into it."""
    hero, party = _party(session, campaign_id)
    if _sheet(hero).get(MAKING):
        raise ConflictError(
            f"{_sheet(hero)[MAKING]['item'].capitalize()} is still on the bench. Finish that first."
        )
    if not 1 <= count <= MOST:
        raise ValidationError(f"Make between 1 and {MOST} at a time.")
    found = _maker(party, item, count)
    if found is None:
        raise ValidationError("Nobody here knows how to make that.")
    who, work = found
    _pay(hero, work.copper)
    sheet = _sheet(hero)
    sheet[MAKING] = {"item": work.item, "count": work.count, "left": work.days, "days": work.days,
                     "who": who.name}  # fmt: skip
    _write(hero, sheet)
    session.add(hero)
    session.flush()
    return _spend(session, campaign_id, "craft", work.days, in_a_move,
                  f"The material costs {price_text(work.copper)}. ")  # fmt: skip


def go_on(session: Session, campaign_id: int) -> dict[str, Any]:
    hero, _everyone = _party(session, campaign_id)
    made = _sheet(hero).get(MAKING)
    if not made:
        raise ConflictError("There's nothing on the bench.")
    return _spend(session, campaign_id, "craft", int(made["left"]), False, "")


def learn(
    session: Session, campaign_id: int, trade: str, weeks: int = 1, *, in_a_move: bool = False
) -> dict[str, Any]:
    """Lessons, a week at a time."""
    hero, _everyone = _party(session, campaign_id)
    if trade not in TRADE or trade in trades(hero):
        raise ValidationError("Choose a trade that isn't known yet.")
    sheet = _sheet(hero)
    lesson = sheet.get(LEARNING) or {}
    if lesson and lesson["trade"] != trade:
        raise ConflictError(
            f"First finish the lessons in {TRADE[lesson['trade']].name.casefold()}."
        )
    left = int(lesson.get("left", _weeks(hero)))
    weeks = min(weeks, left, LONGEST // 7)
    if weeks < 1:
        raise ValidationError("Lessons take a week at least.")
    _pay(hero, LESSON_GP * 100 * weeks)
    sheet[LEARNING] = {"trade": trade, "left": left}
    _write(hero, sheet)
    session.add(hero)
    session.flush()
    return _spend(session, campaign_id, "learn", weeks * 7, in_a_move,
                  f"The lessons cost {LESSON_GP * weeks} gp. ")  # fmt: skip


def _spend(
    session: Session, campaign_id: int, activity: str, days: int, in_a_move: bool, before: str
) -> dict[str, Any]:
    from dndllm26.game.downtime import spend_downtime

    return spend_downtime(
        session, campaign_id, activity, min(days, LONGEST), topic=before, in_a_move=in_a_move
    )


def worked(hero: Character, activity: str, days: int, before: str) -> tuple[str, bool]:
    """What the days at the bench or with the teacher came to. Called by the downtime itself."""
    sheet = _sheet(hero)
    span = "a day" if days == 1 else f"{days} days"
    if activity == "craft":
        made = sheet.get(MAKING)
        if not made:
            raise ConflictError("There's nothing on the bench.")
        what = made["item"] if made["count"] == 1 else f"{made['item']} ({made['count']})"
        made["left"] = max(0, int(made["left"]) - days)
        who = "" if made["who"] == hero.name else f" with {made['who']}"
        if made["left"]:
            _write(hero, sheet)
            return (
                f"{before}{hero.name} works on {what}{who} for {span}: {made['left']} more to go.",
                True,
            )
        sheet.pop(MAKING)
        _write(hero, sheet)
        pack = json.loads(hero.inventory_json or "[]")
        hero.inventory_json = json.dumps(apply_inventory_changes(pack, [what], []))
        return f"{before}{hero.name} works{who} for {span}, and it's done: {what}.", True
    lesson = sheet.get(LEARNING)
    if not lesson:
        raise ConflictError("There are no lessons to go to.")
    trade = TRADE[lesson["trade"]]
    lesson["left"] = max(0, int(lesson["left"]) - days // 7)
    if lesson["left"]:
        _write(hero, sheet)
        weeks = "week" if lesson["left"] == 1 else "weeks"
        return (
            f"{before}{hero.name} learns to use {trade.name.casefold()}: {lesson['left']} {weeks} to go.",
            True,
        )
    sheet.pop(LEARNING)
    sheet[TRADES] = [*sheet.get(TRADES, []), lesson["trade"]]
    _write(hero, sheet)
    return f"{before}{hero.name} has learned a trade: {trade.name.casefold()} ({trade.does}).", True


_MAKES = re.compile(
    r"\bi (?:\w+ ){0,6}?(?:make|making|craft|crafting|forge|forging|brew|brewing|scribe|scribing|carve|carving|"
    r"sew|sewing|write|writing|weave|weaving|build|building)\b(?P<what>[^.!?]{2,80})", re.I,
)  # fmt: skip
_AT_WORK = re.compile(
    r"\b(?:craft\w*|forg\w+|brew\w*|scrib\w+|days?|weeks?|workshop|workbench|smithy|forge)\b", re.I
)
_COUNT = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10}


def make_in_words(session: Session, campaign_id: int, action: str) -> str:
    """ "I spend the day brewing a healing potion": the move is the work. Returns what the GM should know
    of it. No commit of its own."""
    from dndllm26.game.progression import settled

    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    found = _MAKES.search(said)
    if (
        found is None
        or said.rstrip().endswith("?")
        or not _AT_WORK.search(said)
        or re.search(r"\b(?:if|ask|could|would|want to know|how)\b", said, re.I)
        or not settled(session, campaign_id)
    ):
        return ""
    hero, party = _party(session, campaign_id)
    what = found["what"].casefold()
    names = [*_PRICE, *(f"scroll of {label(key).casefold()}" for key in SCROLLS)]
    item = max(
        (one for one in names if re.search(rf"\b{re.escape(one)}s?\b", what)), key=len, default=""
    )
    if not item and re.search(r"\bhealing potions?|potions? of healing\b", what):
        item = "healing potion"
    if not item or _sheet(hero).get(MAKING):
        return ""
    number = re.match(r"\s*(?:some |a few )?(\d+|two|three|four|five|six|ten)\b", what)
    count = (int(number[1]) if number[1].isdigit() else _COUNT[number[1]]) if number else 1
    bundle = _PRICE.get(item, (0, 1))[1]
    count = max(1, min(MOST, math.ceil(count / bundle)))
    if _maker(party, item, count) is None:
        return ""
    try:
        note = str(make(session, campaign_id, item, count, in_a_move=True)["note"])
    except (ConflictError, ValidationError):
        return ""
    return (
        f"The move is work, and the game has played it, days and all: {note} Tell the work in two "
        "sentences, by its smells, sounds and small mistakes, then somebody who comes in or something "
        "outside that the hero can do something about."
    )


# How people talk about each trade when they want to learn it.
_TALK = {
    "smith": r"smith\w*|black ?smith\w*|forge|forging|armou?r(?:er|ing)?|metalwork\w*",
    "leatherworker": r"leather\w*|tann(?:er|ery|ing)|cobbl\w+|saddl\w+",
    "woodcarver": r"wood ?carv\w*|carv(?:e|ing)|whittl\w+|fletch\w*|bowyer\w*|bows",
    "carpenter": r"carpent\w*|join(?:er|ery)|woodwork\w*",
    "weaver": r"weav\w+|sew(?:ing)?|tailor\w*|loom",
    "alchemist": r"alchem\w+",
    "brewer": r"brew\w*|beer|ale|mash tun",
    "cook": r"cook(?:ing|ery)?|bak(?:e|ing)|kitchen",
    "tinker": r"tinker\w*|lanterns?",
    "calligrapher": r"calligraph\w*|penmanship|fine hand",
    "herbalism": r"herbs?|herbal\w*|healing potions?",
}
_LESSONS = re.compile(
    r"\b(?:learn(?:s|ing)?(?! (?:about|that|what|who|where|why|more|anything|everything)\b)|lessons?|"
    r"taught|teach(?:es)? me|train(?:s|ing)? (?:as|with)|apprentice\w*)\b", re.I,
)  # fmt: skip


def lessons_in(action: str) -> tuple[str, int]:
    """ "I spend a week at the brewery and learn how to brew beer": which trade, and how many weeks."""
    from dndllm26.game.downtime import days_in

    for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"[\"“][^\"”]*[\"”]", " ", action)):
        if sentence.rstrip().endswith("?") or re.search(r"\b(?:if|could|would)\b", sentence, re.I):
            continue
        days = days_in(sentence)
        said = _LESSONS.search(sentence)
        if days < 7 or not said:
            continue
        # What stands behind "learn" counts first: "at the brewery I learn to cook".
        for part in (sentence[said.end() :], sentence):
            for trade, words in _TALK.items():
                if re.search(rf"\b(?:{words})\b", part, re.I):
                    return trade, days // 7
    return "", 0


def learn_in_words(session: Session, campaign_id: int, action: str) -> str:
    """The move is lessons in a trade: they're paid and the weeks go by. Returns what the GM should
    know of it, or nothing when it can't be (too poor, known already). No commit of its own."""
    from dndllm26.game.progression import settled

    trade, weeks = lessons_in(action)
    if not trade or not settled(session, campaign_id):
        return ""
    try:
        note = str(learn(session, campaign_id, trade, weeks, in_a_move=True)["note"])
    except (ConflictError, ValidationError):
        return ""
    return (
        f"The move is lessons, and the game has played them, days and all: {note} Tell the lessons in "
        "two sentences: one thing that went wrong and one the hero can do now. Then somebody who comes "
        "in or something outside that the hero can do something about."
    )

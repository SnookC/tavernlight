"""Offers on the table. When somebody in the story names a price for something in the hero's pack
("I'll give you 40 gold for the vial"), the game keeps the offer: accepting it, by the button or in
words, moves exactly that coin and those goods. The hero may ask for more, once an offer."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.coins import (
    _BIG,
    _ONES,
    _PAID_OVER,
    _TENS,
    _WILL_PAY,
    _coin,
    numbers_in,
    _tier,
)
from dndllm26.game.dice import RandomSource
from dndllm26.game.inventory import COIN_VALUES, apply_inventory_changes, parse_entry
from dndllm26.game.places import is_a_place, place_key

MADE, SETTLED = "offers_made", "offer_settled"
LASTS = 3  # moves before the buyer thinks of something else
HAGGLE_DC = 13
RAISE = 1.2
_NUMBER = rf"(?:\d[\d,]*|(?:(?:hundred|thousand|million)[ -]and |(?:{'|'.join([*_ONES, *_TENS, *_BIG, 'a'])})[ -])+)"
_SUM = re.compile(
    rf"(?P<count>{_NUMBER})\s*(?P<coin>gold|silver|copper|platinum|gp|sp|cp|pp)\b", re.I
)
_AND_ANOTHER = re.compile(
    rf"(?:,? and|,|;|,? plus) (?=(?:another |a further |maybe )?{_NUMBER}\s*(?:gold|silver|copper|platinum|"
    r"gp|sp|cp|pp)\b[^,;.]{0,24}\bfor\b)", re.I,
)  # fmt: skip
_FOR_IT = re.compile(
    r"\bfor (?:it|them|that|this|these|those|everything|both|all|your|the)\b|\b(?:each|apiece)\b",
    re.I,
)
_EACH = re.compile(r"\b(?:each|apiece|a piece|for every)\b", re.I)
_ALL_OF_THEM = re.compile(r"\b(?:the lot|everything|both|all of (?:it|them)|the whole)\b", re.I)
_PLAIN = frozenset(
    "vial bottle flask sack sealed small large rare fine pair piece pieces potion scroll magic "
    "silver gold".split()
)
_SMALL_WORDS = frozenset("some with from that this your".split())
_YES = re.compile(
    r"^\W*(?:yes|deal|agreed|done|sold)\b|[.!,;] [\"“]?(?:deal|agreed|done|sold)(?=[.!,;])|\b(?:it'?s a deal|you(?:'ve| have) (?:got )?a deal|i accept|"
    r"i agree|i(?:'ll| will)? (?:take|sell)|accept (?:the|his|her|their|\w+'s) (?:offer|price)|"
    r"accept \w+'s|sell (?:it|them|her|him|the|my|both|everything))\b", re.I,
)  # fmt: skip
_NO = re.compile(
    r"\b(?:no deal|not (?:sell|enough|for)|don'?t (?:sell|want|accept|agree)|won'?t|refuse|decline|"
    r"more|higher|better|too (?:low|little)|only if|unless|instead|how much|haggle|negotiate)\b", re.I,
)  # fmt: skip


# What people call things without naming them.
_KINDS = tuple(
    (re.compile(rf"\b(?:{said})\b", re.I), re.compile(rf"\b(?:{names})", re.I))
    for said, names in (
        (r"herbs?|plants?|flowers?|remed(?:y|ies)", "wolfsbane|mistletoe|nightshade|herb|root|moss|"
         "lea(?:f|ves)|mushroom|sage|lavender|flower|thistle|mandrake"),
        (r"gems?|jewels?|stones?|gemstones?", "rub(?:y|ies)|diamond|emerald|sapphire|pearl|opal|agate|"
         "amethyst|garnet|topaz|jade|quartz|onyx|gem|jewel|turquoise|obsidian|malachite|citrine"),
        (r"jewell?e?ry|trinkets?", "ring|necklace|bracelet|brooch|amulet|locket|earring|pendant|tiara|"
         "circlet|trinket"),
        (r"books?|tomes?|papers?", "book|tome|journal|diary|map|letter|scroll|manuscript|ledger"),
        (r"weapons?|blades?", "dagger|sword|longsword|shortsword|rapier|axe|mace|spear|bow|scimitar"),
        (r"spices?", "pepper|ginger|cinnamon|cloves|saffron|bag of|box of|jar of"),
    )
)  # fmt: skip


def _words(name: str, plain: bool = False) -> set[str]:
    found = re.findall(r"[a-z]{4,}", name.casefold())
    skip = _SMALL_WORDS if plain else _PLAIN | _SMALL_WORDS
    return {word.removesuffix("s") for word in found if word not in skip}


def _mentioned(
    text: str, pack: list[tuple[str, int]], *, plain: bool = False
) -> list[tuple[str, int]]:
    """What a text speaks of. With `plain`, "the vial" will do: there are only a few to choose from."""
    here = {word.removesuffix("s") for word in re.findall(r"[a-z]{4,}", text.casefold())}
    kinds = [names for said, names in _KINDS if said.search(text)]
    return [
        entry
        for entry in pack
        if _words(entry[0], plain) & here or any(names.search(entry[0]) for names in kinds)
    ]


_EVERY = re.compile(r"\b(?:both|all|every|each|lot|two|three|four|whole)\b", re.I)


def _which(text: str, found: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """ "The old Fenwick rapier" is the fine one from the chest, not the one at the hero's belt, and it
    is one, however many there are in the pack."""
    kept = []
    for name, count in found:
        noun = name.casefold().split()[-1]
        many = re.search(rf"\b{re.escape(noun)}(?:s|es)\b", text, re.I)
        rivals = [one for one, _count in found if one.casefold().split()[-1] == noun]
        if len(rivals) > 1 and not many:
            told = set(re.findall(r"[a-z]{4,}", text.casefold()))
            told_of = [
                one for one in rivals
                if (set(re.findall(r"[a-z]{4,}", one.casefold())) - {noun}) & told
            ]  # fmt: skip
            if told_of:
                rivals = told_of
            elif re.search(rf"\bmy (?:own )?{re.escape(noun)}\b", text, re.I):
                rivals = [min(rivals, key=len)]
            else:
                rivals = [max(rivals, key=len)]
            if name not in rivals:
                continue
        single = re.search(rf"\b{re.escape(noun)}\b", text, re.I) and not noun.endswith("s")
        kept.append((name, 1 if single and not many and not _EVERY.search(text) else count))
    return kept


def _price(sentence: str) -> int:
    """The last sum named in a sentence, in copper."""
    found = list(_SUM.finditer(sentence))
    if not found:
        return 0
    amount = max(numbers_in(found[-1]["count"]), default=0)
    coin = {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}[found[-1]["coin"][0].casefold()]
    return amount * COIN_VALUES[coin]


# "For 8,000 gold pieces, I can offer you the amulet": that is what it costs, not what they'd pay.
SELLS_YOU = re.compile(
    r"\b(?:offer|sell|give|let|show|part with|bring|get)(?:s|ing)? (?:you (?:have )?)?(?:the|this|that|these|an?|one|"
    r"my|our)\b(?! (?:fair |good |better |fine )?(?:price|sum|deal|total))(?! \d)|"
    r"\b(?:costs?|priced? (?:at|is)|is yours for|are yours for|can be yours|for sale|asking (?:price|for)|"
    r"i(?:'m| am) asking|goes for|sells for|will (?:set|run) you)\b", re.I,
)  # fmt: skip


def sold_to_the_hero(sentence: str) -> bool:
    """A sum named in this sentence is what something costs, not what somebody would pay for it."""
    said = sentence.replace("’", "'")
    found = SELLS_YOU.search(said)
    if not found or not _SUM.search(said):
        return False
    # "I'll give you 40 gold for the vial" names the sum right after the word.
    return not re.search(rf"\b(?:pay|give|offer) (?:you )?(?:\w+ )?{_NUMBER}", said, re.I)


# "She offers you 3,000 gold if you can ensure the book remains untouched": that's for a deed, and not for
# the ledger in the pack.
_FOR_A_DEED = re.compile(
    r"\bif you(?:['’]ll| will| can| could| would)? (?!sell|give|hand|part|let|throw|add|include|want|like|agree|take|"
    r"are|have|bring me|will|can|could|would)\w+|"
    r"\b(?:gold|gp|pieces|coins?) (?:for you )?to (?:ensure|make|keep|guard|watch|protect|find|help|look|stay|leave|bring|go|deliver)\b|"
    r"\bfor (?:your (?:help|trouble|silence|time|services?|protection)|keeping|guarding|watching|finding|staying|helping)\b", re.I,
)  # fmt: skip


def _for_a_deed(sentence: str) -> bool:
    deed = _FOR_A_DEED.search(sentence)
    return deed is not None and not _FOR_IT.search(sentence[: deed.start()])


def find_offers(text: str, action: str, pack: list[str], level: int) -> list[dict[str, Any]]:
    """What the scene offers to pay for things in the pack: [{item, count, price}]."""
    entries = [
        parsed for raw in pack if (parsed := parse_entry(str(raw))) and parsed[0] not in COIN_VALUES
    ]
    most = _tier(max(1, level))[2] * COIN_VALUES["gp"] // 4
    talked_of = _mentioned(action, entries)
    offers: dict[str, dict[str, Any]] = {}
    clauses = [
        (
            part,
            bool(_WILL_PAY.search(sentence))
            and not sold_to_the_hero(sentence)
            and not _for_a_deed(sentence),
        )
        for sentence in re.split(r"(?<=[.!?;])[\"”]?\s+", text)
        # "40 gold for the linen and 50 for the cloves" is two offers
        for part in (_AND_ANOTHER.split(sentence) if _WILL_PAY.search(sentence) else [sentence])
    ]
    for sentence, offered in clauses:
        named = _mentioned(sentence, entries)
        everything = named + [one for one in talked_of if one not in named]
        price = _price(sentence) if offered else 0
        if price and (named or _FOR_IT.search(sentence)):
            goods = everything if _ALL_OF_THEM.search(sentence) else named or talked_of
            goods = _which(f"{action} {text}", goods)
            if goods and price <= most:
                if _EACH.search(sentence) and len(goods) == 1:
                    price *= goods[0][1]
                if named:  # "...and 40 for the vial": the sum before was for the rest
                    offers = {
                        " and ".join(name for name, _count in left): {
                            **one, "goods": [list(good) for good in left],
                            "item": " and ".join(name for name, _count in left),
                        }
                        for one in offers.values()
                        if (left := [good for good in one["goods"] if good[0] not in
                                     {name for name, _count in named}])
                    }  # fmt: skip
                key = " and ".join(name for name, _count in goods)
                offers[key] = {"item": key, "goods": [list(one) for one in goods], "price": price}
        talked_of = named or talked_of
    return list(offers.values())


_A_NAME = re.compile(
    r"\b(?!(?:The|You|Your|As|In|At|And|But|She|He|Back|With|When|After|Old)\b)[A-Z][a-z'’-]+ [A-Z][a-z-]+\b"
)


def _who_offers(text: str, known: list[str], hero: str) -> str:
    """Whoever was named last before "I'd offer you 20,000 for them": Zephyr Stonecut the jeweler,
    and not Elara, who was in the scene before."""
    offer = next(
        (one for one in re.finditer(r"[\"“][^\"“”]*[\"”]|[^.!?\"“”]+[.!?]", text)
         if _WILL_PAY.search(one[0]) and _price(one[0]) and not sold_to_the_hero(one[0])), None,
    )  # fmt: skip
    if offer is None:
        return ""
    before = re.sub(r"[\"“][^\"“”]*[\"”]", lambda said: " " * len(said[0]), text[: offer.start()])
    seen = {
        found.start(): found[0] for found in _A_NAME.finditer(before)
        if not is_a_place(found[0]) and found[0].casefold() != hero.casefold()
    }  # fmt: skip
    seen |= {at: name for name in known if name and (at := before.rfind(name)) >= 0}
    return seen[max(seen)] if len(seen) > 1 else ""


def _buyer(text: str, known: list[str]) -> str:
    at = {name: text.find(name) for name in known if name and name in text}
    if at:
        return min(at, key=at.__getitem__)
    found = re.search(
        r"\bthe ((?:\w+ )?(?:merchant|trader|smith|apothecary|jeweller|jeweler|peddler|shopkeeper|"
        r"innkeeper|collector|captain|priest|scholar|noble\w*|stranger|buyer|old (?:man|woman)))\b",
        text, re.I,
    )  # fmt: skip
    if found:
        return f"the {found[1].casefold()}"
    # Somebody the story has only just named: "Vex Thorn's eyes sparkle."
    said = re.sub(r"[\"“][^\"“”]*[\"”]", " ", text)  # inside the quotes it's the hero who is named
    named = next((one[0] for one in _A_NAME.finditer(said) if not is_a_place(one[0])), "")
    return named or "the buyer"


def _moves(session: Session, campaign_id: int) -> int:
    return len(
        session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action"
            )
        ).all()
    )


def _place(session: Session, campaign_id: int) -> str:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return place_key(state.current_location) if state else ""


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def _latest(session: Session, campaign_id: int) -> dict[str, Any]:
    last = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == MADE)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return json.loads(last) if last else {"offers": []}


def open_offers(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """The offers still standing: made here, a few moves ago at most, for things still in the pack."""
    from dndllm26.game.combat import active_encounter

    made = _latest(session, campaign_id)
    if not made["offers"] or active_encounter(session, campaign_id):
        return []
    if made["place"] != _place(session, campaign_id):
        return []
    if _moves(session, campaign_id) - made["move"] > LASTS:
        return []
    hero = _hero(session, campaign_id)
    pack = dict(
        parsed for raw in json.loads(hero.inventory_json or "[]") if (parsed := parse_entry(str(raw)))
    ) if hero else {}  # fmt: skip
    return [
        one
        for one in made["offers"]
        if all(pack.get(name, 0) >= count for name, count in one["goods"])
    ]


def offers_view(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    from dndllm26.game.market import price_text

    return [
        {"item": one["item"], "who": one["who"], "price": price_text(one["price"]),
         "count": sum(count for _name, count in one["goods"]), "haggled": one.get("haggled", False)}
        for one in open_offers(session, campaign_id)
    ]  # fmt: skip


def _keep(session: Session, campaign_id: int, offers: list[dict[str, Any]], move: int) -> None:
    from dndllm26.game.campaigns import add_event

    place = _place(session, campaign_id)
    add_event(session, campaign_id, MADE, {"offers": offers, "place": place, "move": move})


def note_offers(
    session: Session, campaign_id: int, text: str, action: str, people: list[str]
) -> None:
    """After a scene: put what was offered on the table. Offers it didn't touch stay. No commit."""
    hero = _hero(session, campaign_id)
    if hero is None:
        return
    pack = [str(entry) for entry in json.loads(hero.inventory_json or "[]")]
    found = find_offers(text, action, pack, hero.level)
    if not found:
        return
    others = [name for name in people if name.casefold() != hero.name.casefold()]
    who = _who_offers(text, others, hero.name) or _buyer(text, others)
    new = {name for one in found for name, _count in one["goods"]}
    kept = [
        one
        for one in open_offers(session, campaign_id)
        if not new & {name for name, _count in one["goods"]}
    ]
    _keep(session, campaign_id, [*kept, *({**one, "who": who} for one in found)],
          _moves(session, campaign_id))  # fmt: skip


def _settle(
    session: Session, campaign_id: int, chosen: list[dict[str, Any]], *, in_words: bool = False
) -> list[str]:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.market import _coins, _refresh_armour, price_text, purse_text

    hero = _hero(session, campaign_id)
    if hero is None:
        return []
    lines = []
    for one in chosen:
        goods = [name if count == 1 else f"{name} ({count})" for name, count in one["goods"]]
        hero.inventory_json = json.dumps(
            apply_inventory_changes(
                json.loads(hero.inventory_json or "[]"), _coins(one["price"]), goods
            ),
            ensure_ascii=False,
        )
        lines.append(
            f"{hero.name} sells {' and '.join(goods)} to {one['who']} for {price_text(one['price'])}. "
            f"Purse: {purse_text(hero)}."
        )
        session.add(hero)
        for name, _count in one["goods"]:
            _refresh_armour(session, campaign_id, name)
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=lines[-1]))
    add_event(session, campaign_id, SETTLED, {
        "goods": [name for one in chosen for name, _count in one["goods"]], "told": False,
        "sums": [*(one["price"] for one in chosen), sum(one["price"] for one in chosen)],
        "in_words": in_words,
    })  # fmt: skip
    made = _latest(session, campaign_id)
    left = [one for one in made["offers"] if one["item"] not in {sold["item"] for sold in chosen}]
    _keep(session, campaign_id, left, made["move"])
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    return lines


def _one(session: Session, campaign_id: int, item: str) -> dict[str, Any]:
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    offer = next((one for one in open_offers(session, campaign_id) if one["item"] == item), None)
    if offer is None:
        raise NotFoundError("That offer is off the table.")
    return offer


def accept(session: Session, campaign_id: int, item: str) -> str:
    """The button: the offer is taken, exactly as made."""
    line = _settle(session, campaign_id, [_one(session, campaign_id, item)])[0]
    session.commit()
    return line


def ask_for_more(
    session: Session, campaign_id: int, item: str, dice: RandomSource | None = None
) -> str:
    """Haggle, once an offer: Persuasion for a fifth more."""
    from dndllm26.game.market import price_text
    from dndllm26.game.plain_checks import skill_check

    offer = _one(session, campaign_id, item)
    if offer.get("haggled"):
        raise ConflictError("That was the last word on the price.")
    hero = _hero(session, campaign_id)
    assert hero is not None
    total, _natural, _shown = skill_check(hero, "Persuasion", dice)
    won = total >= HAGGLE_DC
    gold = COIN_VALUES["gp"]
    raised = max(offer["price"] + 10, round(offer["price"] * RAISE / 10) * 10)
    if raised >= 20 * gold:
        raised = max(offer["price"] + gold, round(raised / gold) * gold)
    price = raised if won else offer["price"]
    made = _latest(session, campaign_id)
    changed = [{**one, "price": price, "haggled": True} if one["item"] == item else one
               for one in made["offers"]]  # fmt: skip
    _keep(session, campaign_id, changed, made["move"])
    session.commit()
    who = offer["who"][:1].upper() + offer["who"][1:]
    says = f"goes up to {price_text(price)}" if won else f"won't go over {price_text(price)}"
    return f"{who} {says} (Persuasion {total}, {HAGGLE_DC} needed)."


def accept_in_words(session: Session, campaign_id: int, action: str) -> tuple[str, ...]:
    """ "Deal!" takes what's on the table, before the GM answers: all of it, or what's named."""
    if not _YES.search(action) or _NO.search(action.partition("?")[0]):
        return ()
    standing = open_offers(session, campaign_id)
    if not standing:
        return ()
    # "Sold, the coins and the jewelry! But not the scroll, I keep that."
    kept = " ".join(found.group(0) for found in _KEEPS.finditer(action))
    standing = [
        one for one in standing
        if not kept or not _mentioned(kept, [tuple(good) for good in one["goods"]], plain=True)
    ]  # fmt: skip
    action = _KEEPS.sub(" ", action)
    named = [
        one for one in standing
        if _mentioned(action, [tuple(good) for good in one["goods"]], plain=True)
    ] or [
        one for one in standing
        if any(re.search(rf"\b{re.escape(name)}\b", action) for name in _called(one["who"]))
    ]  # fmt: skip
    if not named:
        # "Deal!" is said to whoever spoke last, and "I'll take the Red Annis job" isn't about a pearl.
        if _TAKES_ELSE.search(action):
            return ()
        told = _last_told(session, campaign_id)
        named = [
            one for one in standing
            if _mentioned(told, [tuple(good) for good in one["goods"]], plain=True)
            or any(re.search(rf"\b{re.escape(name)}\b", told) for name in _called(one["who"]))
        ]  # fmt: skip
    return tuple(_settle(session, campaign_id, named, in_words=True)) if named else ()


_KEEPS = re.compile(
    r"\b(?:but )?(?:not|except(?: for)?|without|apart from|everything but|all but|i(?:'ll| will)? (?:\w+ )?(?:keep|hold on to)|"
    r"keeping)\b(?! (?:enough|only|just))[^.!?,;]*", re.I,
)  # fmt: skip
_TAKES_ELSE = re.compile(
    r"\b(?:take|accept|sell) (?:the|his|her|that|this|your|their|a|an)\b"
    r"(?! (?:\w+'?s? ){0,2}?(?:offer|price|deal|money|gold|silver|coins?|\d[\d,]*|lot|sum|pair)\b)", re.I,
)  # fmt: skip


def _called(who: str) -> list[str]:
    from dndllm26.game.jobs import names_in

    return [name for name in names_in(who) if name[0].isupper()]


def _last_told(session: Session, campaign_id: int) -> str:
    return (
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
        ).first()
        or ""
    )


def closed_in_scene(session: Session, campaign_id: int, text: str, action: str) -> list[str]:
    """ "Could you make it 1,000?" "Very well," says the lord, and counts it into your hand: that is
    the sale, at the price the hero asked. Returns what was written down. No commit."""
    standing = open_offers(session, campaign_id)
    told = re.sub(r"[\"“][^\"”]*[\"”]", " ", text)
    if not standing or not _PAID_OVER.search(told):
        return []
    named = [
        one for one in standing
        if _mentioned(f"{action} {text}", [tuple(good) for good in one["goods"]], plain=True)
    ]  # fmt: skip
    chosen = named or standing
    price = max(set(_all_sums(action)) & set(_all_sums(text)), default=0)
    if len(chosen) != 1 or price < chosen[0]["price"] or price > 3 * chosen[0]["price"]:
        return []
    return _settle(session, campaign_id, [{**chosen[0], "price": price}], in_words=True)


def _all_sums(text: str) -> list[int]:
    coins = {"g": "gp", "s": "sp", "c": "cp", "p": "pp"}
    found = [
        max(numbers_in(one["count"]), default=0) * COIN_VALUES[coins[one["coin"][0].casefold()]]
        for one in _SUM.finditer(text)
    ]
    # "Could you make it 1,000?": a buyer and a seller both know it's gold.
    bare = re.findall(
        r"\b(?:make it|for|say|want|at) (\d[\d,]*)\b(?! ?(?:gold|gp|silver|sp|copper|cp|day|hour|men))",
        text,
    )
    return found + [int(one.replace(",", "")) * COIN_VALUES["gp"] for one in bare]


def without_settled(
    session: Session, campaign_id: int, gained: list[str], lost: list[str]
) -> tuple[list[str], list[str]]:
    """The scene after a sale tells of the coin again: it has been paid. When the sale was the move
    itself, any coin in the scene is that coin."""
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == SETTLED)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if last is None or (paid := json.loads(last.payload_json)).get("told"):
        return gained, lost
    last.payload_json = json.dumps({**paid, "told": True})
    session.add(last)
    if paid.get("traded"):
        from dndllm26.game.buy_words import without_traded

        return without_traded(paid, gained, lost)
    sold = [(name, 1) for name in paid["goods"]]
    if spent := paid.get("spent"):  # money the game has taken already: for a share, a business

        def gone(item: str) -> bool:
            coin = _coin(item)
            return coin is not None and (not coin[1] or coin[1] * COIN_VALUES[coin[0]] in spent)

        return gained, [item for item in lost if not gone(item)]

    def paid_already(item: str) -> bool:
        coin = _coin(item)
        if coin is None:
            return bool(_mentioned(item, sold))
        return paid["in_words"] or not coin[1] or coin[1] * COIN_VALUES[coin[0]] in paid["sums"]

    return (
        [item for item in gained if not paid_already(item)],
        [
            item for item in lost
            if not _mentioned(item, sold)
            and not ((coin := _coin(item)) and coin[1] and coin[1] * COIN_VALUES[coin[0]] in paid["sums"])
        ],
    )  # fmt: skip

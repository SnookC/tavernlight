"""The market: buy gear at Player's Handbook prices, sell it back for half.

It opens only where somebody is selling (traders.py): a shop, a market, an inn or a trader in the
scene, each with their own goods. Shops are shut at night. What changes hands is written into the
story so the Game Master knows. Gems and anything unusual are bought and sold through the story.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace

from sqlmodel import Session, select

from dndllm26.game.one_look import remembered
from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.feats import has_feat
from dndllm26.game.inventory import (
    COIN_ORDER,
    COIN_VALUES,
    _key,
    apply_inventory_changes,
    parse_entry,
)
from dndllm26.game import trade_goods
from dndllm26.game.goods import CONTENTS, GOODS, USES, unpacked
from dndllm26.game.trade_goods import trades_in_bulk
from dndllm26.game.traders import Shop, buys, sells, shop_here
from dndllm26.game.venoms import GOODS as VENOM_GOODS
from dndllm26.game.venoms import SHADY, under_the_counter
from dndllm26.game.venoms import USES as VENOM_USES

# name as it goes in the pack, price in copper, shelf, how many come in one purchase
STOCK: tuple[tuple[str, int, str, int], ...] = (
    ("healing potion", 5000, "Potions", 1),
    ("potion of greater healing", 15000, "Potions", 1),
    ("rations", 50, "Supplies", 1),
    ("torch", 1, "Supplies", 1),
    ("rope", 100, "Supplies", 1),
    ("hooded lantern", 500, "Supplies", 1),
    ("flask of oil", 10, "Supplies", 1),
    ("bedroll", 100, "Supplies", 1),
    ("waterskin", 20, "Supplies", 1),
    ("healer's kit", 500, "Supplies", 1),
    ("thieves' tools", 2500, "Supplies", 1),
    ("poisoner's kit", 5000, "Supplies", 1),
    ("antitoxin", 5000, "Potions", 1),
    ("vial of acid", 2500, "Supplies", 1),
    ("alchemist's fire", 5000, "Supplies", 1),
    ("holy water", 2500, "Supplies", 1),
    ("crowbar", 200, "Supplies", 1),
    ("arrows", 100, "Supplies", 20),
    ("crossbow bolts", 100, "Supplies", 20),
    ("diamond", 30000, "Supplies", 1),
    ("club", 10, "Weapons", 1),
    ("dagger", 200, "Weapons", 1),
    ("handaxe", 500, "Weapons", 1),
    ("javelin", 50, "Weapons", 1),
    ("mace", 500, "Weapons", 1),
    ("quarterstaff", 20, "Weapons", 1),
    ("spear", 100, "Weapons", 1),
    ("sling", 10, "Weapons", 1),
    ("light crossbow", 2500, "Weapons", 1),
    ("shortbow", 2500, "Weapons", 1),
    ("shortsword", 1000, "Weapons", 1),
    ("scimitar", 2500, "Weapons", 1),
    ("rapier", 2500, "Weapons", 1),
    ("longsword", 1500, "Weapons", 1),
    ("battleaxe", 1000, "Weapons", 1),
    ("warhammer", 1500, "Weapons", 1),
    ("morningstar", 1500, "Weapons", 1),
    ("greataxe", 3000, "Weapons", 1),
    ("greatsword", 5000, "Weapons", 1),
    ("maul", 1000, "Weapons", 1),
    ("glaive", 2000, "Weapons", 1),
    ("halberd", 2000, "Weapons", 1),
    ("longbow", 5000, "Weapons", 1),
    ("heavy crossbow", 5000, "Weapons", 1),
    ("shield", 1000, "Armour", 1),
    ("padded armor", 500, "Armour", 1),
    ("leather armor", 1000, "Armour", 1),
    ("studded leather armor", 4500, "Armour", 1),
    ("hide armor", 1000, "Armour", 1),
    ("chain shirt", 5000, "Armour", 1),
    ("scale mail", 5000, "Armour", 1),
    ("breastplate", 40000, "Armour", 1),
    ("half plate armor", 75000, "Armour", 1),
    ("ring mail", 3000, "Armour", 1),
    ("chain mail", 7500, "Armour", 1),
    ("splint armor", 20000, "Armour", 1),
    ("plate armor", 150000, "Armour", 1),
    ("a room at the inn", 50, "Services", 1),
    *GOODS,
    *VENOM_GOODS,
)
# Bought for the party and used, not carried: a room makes tonight's long rest a safe one.
SERVICES = frozenset({"a room at the inn"})
ROOM_EVENT = "room_rented"
_BY_KEY = {_key(name): (name, price, shelf, bundle) for name, price, shelf, bundle in STOCK}
# Other names the same goods go by in a pack.
_ALIASES = {
    "potion of healing": "healing potion",
    "greater healing potion": "potion of greater healing",
    "ration": "rations",
    "vial of antitoxin": "antitoxin",
    "acid": "vial of acid",
    "acid vial": "vial of acid",
    "flask of acid": "vial of acid",
    "flask of alchemist's fire": "alchemist's fire",
    "flask of holy water": "holy water",
    "vial of holy water": "holy water",
    "hempen rope": "rope",
    "rope (50 ft)": "rope",
    "lantern": "hooded lantern",
    "oil": "flask of oil",
    "bolts": "crossbow bolts",
    "leather": "leather armor",
    "studded leather": "studded leather armor",
    "hide": "hide armor",
    "padded": "padded armor",
    "half plate": "half plate armor",
    "splint": "splint armor",
    "plate": "plate armor",
    "wooden shield": "shield",
    "bullseye lantern": "bullseye lantern",
    "herbalism kits": "herbalism kit",
    "traveller's clothes": "traveler's clothes",
    "poison": "basic poison",
    "vial of basic poison": "basic poison",
    "vial of poison": "basic poison",
    "bag of caltrops": "caltrops",
    "bag of ball bearings": "ball bearings",
    "map": "map of the region",
    "spikes": "iron spikes",
    "battering ram": "portable ram",
    "jeweller's tools": "jeweler's tools",
    "horse": "riding horse",
}
MAX_QUANTITY = 50


def price_text(copper: int) -> str:
    """'15 gp', '5 sp', '1 gp 5 sp': the fewest coins that make the price."""
    parts = []
    for coin in ("gp", "sp", "cp"):
        count, copper = divmod(copper, COIN_VALUES[coin])
        if count:
            parts.append(f"{count:,} {coin}")
    return " ".join(parts) or "0 cp"


def _coins(copper: int) -> list[str]:
    """Copper counted out as gold, silver and copper pieces."""
    coins = []
    for coin in ("gp", "sp", "cp"):
        count, copper = divmod(copper, COIN_VALUES[coin])
        if count:
            coins.append(f"{count} {coin}")
    return coins


def purse_copper(character: Character) -> int:
    total = 0
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed and parsed[0] in COIN_VALUES:
            total += parsed[1] * COIN_VALUES[parsed[0]]
    return total


def purse_text(character: Character) -> str:
    coins = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed and parsed[0] in COIN_VALUES:
            coins.append((COIN_ORDER.index(parsed[0]), f"{parsed[1]:,} {parsed[0]}"))
    return ", ".join(text for _order, text in sorted(coins)) or "no coin"


def stocked(item: str) -> tuple[str, int, str, int] | None:
    """The shop's entry for an item name, plain or '+1'-free, if the market deals in it."""
    name = " ".join(item.casefold().split())
    name = _ALIASES.get(name, name)
    return _BY_KEY.get(_key(name))


CURIOS = 4  # how many magic things a town's shops have at once
CURIO_SHELF = "Magic"


def curios(session: Session, campaign_id: int) -> list[tuple[str, int, str, int]]:
    """The few magic items for sale here this week: uncommon things and useful potions, and now
    and then something rare once the party has made a name for itself."""
    import random

    from dndllm26.db.models import WorldState
    from dndllm26.game.clock import current_time
    from dndllm26.game.hoard import gear_for, treasure_pool
    from dndllm26.game.progression import settled
    from dndllm26.game.treasury import value_gp

    party = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    day, _time = current_time(session, campaign_id)
    level = max((member.level for member in party), default=1)
    # One shelf a week for the whole town: what the temple hears of is what the shop on the docks has.
    place = "" if state and settled(session, campaign_id) else (
        state.current_location if state else "").casefold()  # fmt: skip
    dice = random.Random(f"{campaign_id}:{place}:{day // 7}")
    # Judged without looking in anyone's pack, so buying one doesn't reshuffle the shelf.
    uncommon = [name for name in treasure_pool("uncommon") if name != "pearl of power"]
    chosen = dice.sample(uncommon, CURIOS - 1)
    fitting = [name for member in party for name in gear_for(member, "uncommon")]
    rare = level >= 5 and dice.random() < 0.5
    last = treasure_pool("rare") if rare else [name for name in fitting if name.startswith("+")]
    chosen.append(dice.choice(last or uncommon))
    return [(name, value_gp(name) * 100, CURIO_SHELF, 1) for name in dict.fromkeys(chosen)]


_AFTER_MAGIC = re.compile(
    r"\b(?:magic(?:al)?|enchanted|arcane) (?:\w+ )?(?:items?|things?|shops?|stores?|goods|wares|trinkets?|weapons?|"
    r"armou?r|swords?|rings?|cloaks?|amulets?|stuff|gear|objects?|artifacts?)\b|\bsells? magic\b", re.I,
)  # fmt: skip


def magic_on_the_shelf(session: Session, campaign_id: int) -> str:
    """For the GM: what a dealer in magic has this week, with what it does and what it costs. Without it a
    model sells an amulet of its own for whatever the hero says is in the purse."""
    from dndllm26.game.progression import settled
    from dndllm26.game.treasury import describe

    if not settled(session, campaign_id):
        return ""
    return "; ".join(
        f"{name}, {price_text(price)} ({describe(name).partition(': ')[2].rstrip('.')})"
        for name, price, _shelf, _bundle in curios(session, campaign_id)
    )


def magic_shop_line(action: str, place: str, shelf: str) -> str:
    """The GM's line when the hero is with a dealer in magic, or on the way to one."""
    from dndllm26.game.traders import PLACES

    here = rf"\b(?:{PLACES['magic']})\b"
    if not shelf or not (
        re.search(here, place, re.I) or re.search(here, action, re.I) or _AFTER_MAGIC.search(action)
    ):
        return ""
    return (
        f"Magic for sale in town this week, and there is no other: {shelf}. A dealer shows these, by these "
        "names, says plainly what each does, and asks these prices, however rich the hero is. Never make up "
        "another magic item, another effect or another price. Somebody who isn't a dealer says who is."
    )


def _magic_entry(name: str) -> tuple[str, int, str, int] | None:
    """What a magic item is worth to a merchant."""
    from dndllm26.game.treasury import identify, value_gp

    from dndllm26.game.scrolls import scroll_worth

    if worth := scroll_worth(name):
        return (" ".join(name.casefold().split()), worth * 100, CURIO_SHELF, 1)
    item = identify(name)
    return (item.name, value_gp(item.name) * 100, CURIO_SHELF, 1) if item else None


def fair_price(item: str) -> int:
    """What a merchant gives for one of these, in copper; 0 for what no price list knows."""
    entry = stocked(item) or _magic_entry(item)
    return sale_price(entry[1], entry[3], 1) if entry else 0


def market_status(session: Session, campaign_id: int) -> tuple[Shop | None, str]:
    """The shop the party can trade at right now, or None and why not."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import in_the_wild

    if active_encounter(session, campaign_id):
        return None, "No shopping in the middle of a fight."
    shop = shop_here(session, campaign_id)
    if shop is None:
        if in_the_wild(session, campaign_id):
            return None, "There's no one selling anything out here. Find a town or a trading post."
        return None, "There's no one selling anything here. Find a shop, a market or a trader."
    _day, time = current_time(session, campaign_id)
    if time == "night" and not shop.attended:
        if "inn" in shop.kinds:  # it takes guests at any hour
            return Shop(shop.name, frozenset({"inn"}), False), ""
        return None, "The shops are shut for the night. Come back in the morning."
    if under_the_counter(session, campaign_id, shop.kinds):
        shop = replace(shop, kinds=shop.kinds | {SHADY})
    return shop, ""


def shop_card(session: Session, campaign_id: int) -> dict[str, str] | None:
    """The shop for the Market button, which shows only while there's one to trade at."""
    shop, _why = market_status(session, campaign_id)
    if shop is None:
        return None
    return {"name": shop.name, "label": "Market" if buys(shop) else "Inn"}


def _shopper(session: Session, campaign_id: int, character_id: int) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise NotFoundError("That hero is not in this campaign.")
    if character.current_hp <= 0:
        raise ConflictError(f"{character.name} is in no state to go shopping.")
    return character


def _open(session: Session, campaign_id: int) -> Shop:
    shop, why = market_status(session, campaign_id)
    if shop is None:
        raise ConflictError(why)
    return shop


@remembered
def room_tonight(session: Session, campaign_id: int) -> bool:
    """A room was taken today, here: tonight's rest is under a roof."""
    from sqlmodel import col

    from dndllm26.db.models import GameEvent, WorldState
    from dndllm26.game.clock import current_time

    day, _time = current_time(session, campaign_id)
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == ROOM_EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if not payload:
        return False
    rented = json.loads(payload)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = state.current_location if state else ""
    return rented.get("day") == day and rented.get("place") == place


def _label(name: str, count: int) -> str:
    return name if count == 1 else f"{name} ({count})"


def _note(session: Session, campaign_id: int, text: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=text))


def _refresh_armour(session: Session, campaign_id: int, name: str) -> None:
    from dndllm26.game.armor import ARMOR, is_shield, sync_armor_class
    from dndllm26.game.treasury import base_name, identify

    if base_name(name) in ARMOR or is_shield(name) or identify(name):
        sync_armor_class(session, campaign_id, commit=False)


def buy(
    session: Session, campaign_id: int, character_id: int, item: str, quantity: int = 1,
    *, commit: bool = True,
) -> str:  # fmt: skip
    """Pay for goods from the market. Returns the line written into the story."""
    from dndllm26.game.hired_spells import hire, hired_named

    if spell := hired_named(item):
        shop = _open(session, campaign_id)
        if not buys(shop):
            raise ConflictError(f"Nobody at {shop.name} casts spells. Try a market or a temple.")
        line = hire(
            session, campaign_id, _shopper(session, campaign_id, character_id).id or 0, spell
        )
        session.commit()
        return line
    entry = stocked(item) or next(
        (curio for curio in curios(session, campaign_id) if curio[0] == item.casefold().strip()),
        None,
    )
    shop = _open(session, campaign_id)
    character = _shopper(session, campaign_id, character_id)
    lot = None
    if entry is None and (good := trade_goods.good_named(item)):
        lot = trade_goods.prices(session, campaign_id)[good]
        entry = (good, lot.buy, trade_goods.SHELF, 1)
        if 1 <= quantity <= MAX_QUANTITY and quantity > lot.stock:
            left = f"only {lot.stock} left" if lot.stock else "none left"
            raise ConflictError(f"There's {left} of that this week.")
    if entry is None:
        raise ValidationError("The market doesn't sell that. Ask around in the story instead.")
    if not (sells(shop, entry[0], entry[2]) if lot is None else trades_in_bulk(shop)):
        raise ConflictError(f"{shop.name} doesn't sell that. Try another shop.")
    if not 1 <= quantity <= MAX_QUANTITY:
        raise ValidationError(f"Buy between 1 and {MAX_QUANTITY} at a time.")
    name, price, shelf, bundle = entry
    if name in SERVICES:
        price *= _travellers(session, campaign_id)  # lodging is per person, as in the book
    if shelf not in {CURIO_SHELF, trade_goods.SHELF} and has_feat(character, "crafter"):
        price = price * 4 // 5 or price  # a Crafter knows what things are worth
    cost = price * quantity
    if cost > purse_copper(character):
        raise ConflictError(
            f"{character.name} can't afford that: it costs {price_text(cost)} and they have "
            f"{purse_text(character)}."
        )
    if name in SERVICES:
        own = own_inn(session, campaign_id)
        return _rent_room(session, campaign_id, character, 0 if own else price)
    count = bundle * quantity
    pack = json.loads(character.inventory_json or "[]")
    character.inventory_json = json.dumps(
        apply_inventory_changes(
            pack, unpacked(name) * quantity or [_label(name, count)], [f"{cost} cp"]
        )
    )
    session.add(character)
    line = (
        f"{character.name} buys {_label(name, count)} for {price_text(cost)}. "
        f"Purse: {purse_text(character)}."
    )
    if lot:
        trade_goods.traded(session, campaign_id, name, "bought", quantity, price)
    _note(session, campaign_id, line)
    _refresh_armour(session, campaign_id, name)
    if commit:
        session.commit()
    return line


def _travellers(session: Session, campaign_id: int) -> int:
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    return max(
        1, sum(1 for member in party if member.current_hp > 0 or member.role == "protagonist")
    )


def own_inn(session: Session, campaign_id: int) -> str:
    """The inn or tavern that belongs to the hero, if there is one."""
    from dndllm26.game.holdings import owned

    return next(
        (one.title for one, _bad in owned(session, campaign_id)
         if re.search(r"\b(?:inn|tavern|hotel|lodging|guesthouse|hostel)\b", one.title, re.I)), "",
    )  # fmt: skip


def room_price(session: Session, campaign_id: int) -> int:
    """A night's lodging for everybody who travels with the hero, in copper. Nothing, for somebody
    who owns an inn."""
    if own_inn(session, campaign_id):
        return 0
    return _BY_KEY[_key("a room at the inn")][1] * _travellers(session, campaign_id)


def _rent_room(session: Session, campaign_id: int, character: Character, price: int) -> str:
    line = rent_room(session, campaign_id, character, price)
    session.commit()
    return line


def rent_room(session: Session, campaign_id: int, character: Character, price: int) -> str:
    """No commit of its own: a move that ends in bed takes a room too."""
    from dndllm26.db.models import WorldState
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time

    if room_tonight(session, campaign_id):
        raise ConflictError("The party already has a room here tonight.")
    if price:
        pack = json.loads(character.inventory_json or "[]")
        character.inventory_json = json.dumps(apply_inventory_changes(pack, [], [f"{price} cp"]))
        session.add(character)
    day, _time = current_time(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    add_event(
        session,
        campaign_id,
        ROOM_EVENT,
        {"day": day, "place": state.current_location if state else ""},
    )
    line = (
        f"{character.name} takes a room at the inn for the party ({price_text(price)}). Tonight's "
        f"long rest is under a roof. Purse: {purse_text(character)}."
    )
    if not price:
        line = f"{character.name} sleeps at {own_inn(session, campaign_id)}, their own. Tonight's long rest is under a roof."
    _note(session, campaign_id, line)
    return line


def sell(
    session: Session, campaign_id: int, character_id: int, item: str, quantity: int = 1
) -> str:
    """Sell goods to the market for half what they cost. Returns the line written into the story."""
    shop = _open(session, campaign_id)
    if not buys(shop):
        raise ConflictError(f"{shop.name} isn't buying gear. Find a shop or a trader.")
    character = _shopper(session, campaign_id, character_id)
    if good := trade_goods.good_named(item):
        if not trades_in_bulk(shop):
            raise ConflictError(
                f"{shop.name} doesn't deal in that. Find a market or a general trader."
            )
        return sell_goods(session, campaign_id, character, good, quantity)
    entry = stocked(item) or _magic_entry(item)
    if entry is None:
        raise ValidationError(
            "The market won't buy that here. Gems and odd finds are sold through the story."
        )
    if not 1 <= quantity <= MAX_QUANTITY:
        raise ValidationError(f"Sell between 1 and {MAX_QUANTITY} at a time.")
    name, price, _shelf, bundle = entry
    pack = json.loads(character.inventory_json or "[]")
    held_name, held = next(
        (
            (parsed[0], parsed[1])
            for raw in pack
            if (parsed := parse_entry(str(raw)))
            and (stocked(parsed[0]) or _magic_entry(parsed[0])) == entry
        ),
        ("", 0),
    )
    if held < quantity:
        raise ConflictError(f"{character.name} doesn't have {_label(name, quantity)} to sell.")
    from dndllm26.game.hirelings import not_theirs_to_give

    not_theirs_to_give(character, held_name, quantity)
    paid = sale_price(price, bundle, quantity)
    character.inventory_json = json.dumps(
        apply_inventory_changes(pack, _coins(paid), [_label(held_name, quantity)])
    )
    session.add(character)
    line = (
        f"{character.name} sells {_label(held_name, quantity)} for {price_text(paid)}. "
        f"Purse: {purse_text(character)}."
    )
    _note(session, campaign_id, line)
    _refresh_armour(session, campaign_id, name)
    session.commit()
    return line


def sell_goods(
    session: Session, campaign_id: int, character: Character, good: str, quantity: int,
    *, commit: bool = True,
) -> str:  # fmt: skip
    """Trade goods go for what they're worth here."""
    lot = trade_goods.prices(session, campaign_id)[good]
    pack = json.loads(character.inventory_json or "[]")
    held_name, held = next(
        (
            parsed
            for raw in pack
            if (parsed := parse_entry(str(raw))) and trade_goods.good_named(parsed[0]) == good
        ),
        ("", 0),
    )
    if not 1 <= quantity <= held:
        raise ConflictError(f"{character.name} doesn't have that many to sell.")
    if quantity > lot.wanted:
        more = f"only {lot.wanted} more" if lot.wanted else "no more"
        raise ConflictError(f"They'll take {more} of that this week. Try another place.")
    paid = lot.sell * quantity
    character.inventory_json = json.dumps(
        apply_inventory_changes(pack, _coins(paid), [_label(held_name, quantity)])
    )
    session.add(character)
    trade_goods.traded(session, campaign_id, good, "sold", quantity, lot.sell)
    line = (
        f"{character.name} sells {_label(good, quantity)} for {price_text(paid)}. "
        f"Purse: {purse_text(character)}."
    )
    _note(session, campaign_id, line)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    if commit:
        session.commit()
    return line


def untrained_goods(character: Character) -> list[str]:
    """Armour, shields and weapons on sale that this hero isn't trained to use: armour they
    aren't trained for adds nothing to their AC, and such a weapon swings without proficiency."""
    from dndllm26.game.armor import ARMOR, training_of
    from dndllm26.game.weapons import WEAPON_DICE, proficient_with

    training = training_of(character)
    names = []
    for name, _price, shelf, _bundle in STOCK:
        if name == "shield":
            bad = "shield" not in training
        elif name in ARMOR:
            bad = ARMOR[name][0] not in training
        elif shelf == "Weapons" and name in WEAPON_DICE:
            bad = not proficient_with(character, name)
        else:
            bad = False
        if bad:
            names.append(name)
    return names


def sale_price(price: int, bundle: int, quantity: int) -> int:
    """Half the price, by the piece for bundled goods (arrows), and never less than a copper a
    piece: a torch is worth something."""
    return max(quantity, price * quantity // (2 * bundle))


def market_view(session: Session, campaign_id: int) -> dict[str, object]:
    """What the market sells, whether it's open, each hero's purse and what they could sell."""
    from dndllm26.game.hired_spells import HIRED, on_the_shelf
    from dndllm26.game.treasury import describe

    shop, why = market_status(session, campaign_id)
    roomed = room_tonight(session, campaign_id)
    goods = [entry for entry in (*STOCK, *curios(session, campaign_id))
             if shop and sells(shop, entry[0], entry[2])]  # fmt: skip
    lots = trade_goods.prices(session, campaign_id)
    trading = bool(shop and trades_in_bulk(shop))
    party = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    heroes = []
    from dndllm26.game.armor import shield_in_use, worn_entry
    from dndllm26.game.attunement import attuned
    from dndllm26.game.weapons import main_entry

    for character in party:
        in_use = {
            worn_entry(character),
            main_entry(character),
            shield_in_use(character),
            *attuned(character),
        }
        sellable = []
        for raw in json.loads(character.inventory_json or "[]"):
            parsed = parse_entry(str(raw))
            if not parsed or parsed[0] in COIN_VALUES:
                continue
            if good := trade_goods.good_named(parsed[0]):
                lot = lots[good]
                if trading:
                    wants = f"they'll take {lot.wanted} more" if lot.wanted else "no more this week"
                    note = f"{lot.word}, {wants}" if lot.word else wants
                    sellable.append({"item": parsed[0], "count": parsed[1], "in_use": False,
                                     "each": price_text(lot.sell), "note": note})  # fmt: skip
                continue
            entry = stocked(parsed[0]) or _magic_entry(parsed[0])
            if entry is None:
                continue
            _name, price, _shelf, bundle = entry
            sellable.append(
                {
                    "item": parsed[0],
                    "count": parsed[1],
                    "each": price_text(sale_price(price, bundle, 1)),
                    "in_use": parsed[0] in in_use,
                }
            )
        heroes.append(
            {
                "id": character.id,
                "name": character.name,
                "purse": purse_text(character),
                "purse_cp": purse_copper(character),
                "able": character.current_hp > 0,
                "sellable": sellable,
                "untrained": untrained_goods(character),
            }
        )
    travellers = _travellers(session, campaign_id)
    return {
        "open": shop is not None,
        "reason": why or None,
        "place": shop.name if shop else "",
        "buys": bool(shop and buys(shop)),
        "stock": [
            {
                "item": name,
                "price": price_text(price * (travellers if name in SERVICES else 1)),
                "price_cp": price * (travellers if name in SERVICES else 1),
                "shelf": shelf,
                "bundle": bundle,
                "available": name not in SERVICES or not roomed,
            }
            for name, price, shelf, bundle in goods
        ]
        + [
            {
                "item": lot.name,
                "price": price_text(lot.buy),
                "price_cp": lot.buy,
                "shelf": trade_goods.SHELF,
                "bundle": 1,
                "available": lot.stock > 0,
            }
            for lot in lots.values()
            if trading
        ]
        + (on_the_shelf() if shop and buys(shop) else []),
        "notes": {name: describe(name) for name, *_rest in curios(session, campaign_id)}
        | {one.name: one.what for one in HIRED}
        | {
            name: what
            for name, what in (USES | VENOM_USES).items()
            if any(name == entry[0] for entry in goods)
        }
        | {
            name: f"Holds: {', '.join(CONTENTS[name])}."
            for name, *_rest in goods
            if name in CONTENTS
        }
        | {
            lot.name: f"{lot.word + ', ' if lot.word else ''}they have {lot.stock}"
            for lot in lots.values()
            if trading
        },
        "road": trade_goods.word_from_the_road(session, campaign_id) if trading else [],
        "heroes": heroes,
    }

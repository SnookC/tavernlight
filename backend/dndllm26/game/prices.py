"""Standard prices from the 5e Player's Handbook, given to the GM when the hero shops."""

from __future__ import annotations

import re

PRICES: dict[str, str] = {
    "Potion of healing": "50 gp",
    "Potion of greater healing": "150 gp",
    "Diamond (for Revivify)": "300 gp",
    "Spell scroll, 1st level (rare in shops; write it as 'scroll of <spell>')": "50 gp",
    "Spell scroll, 2nd level": "150 gp",
    "Spell scroll, 3rd level": "300 gp",
    "Rations (1 day)": "5 sp",
    "Rope, hempen (50 ft)": "1 gp",
    "Torch": "1 cp",
    "Lantern, hooded": "5 gp",
    "Oil (flask)": "1 sp",
    "Bedroll": "1 gp",
    "Backpack": "2 gp",
    "Waterskin": "2 sp",
    "Healer's kit": "5 gp",
    "Thieves' tools": "25 gp",
    "Crowbar": "2 gp",
    "Dagger": "2 gp",
    "Shortsword": "10 gp",
    "Longsword": "15 gp",
    "Battleaxe": "10 gp",
    "Shortbow": "25 gp",
    "Longbow": "50 gp",
    "Arrows (20)": "1 gp",
    "Shield": "10 gp",
    "Padded armor": "5 gp",
    "Leather armor": "10 gp",
    "Studded leather armor": "45 gp",
    "Hide armor": "10 gp",
    "Chain shirt": "50 gp",
    "Scale mail": "50 gp",
    "Breastplate": "400 gp",
    "Half plate armor": "750 gp",
    "Ring mail": "30 gp",
    "Chain mail": "75 gp",
    "Splint armor": "200 gp",
    "Plate armor": "1,500 gp",
    "Riding horse": "75 gp",
    "Inn stay, modest (per day)": "5 sp",
    "Inn stay, comfortable (per day)": "8 sp",
    "Meal, modest": "3 sp",
    "Ale (mug)": "4 cp",
    "Antitoxin": "50 gp",
    "Alchemist's fire (flask)": "50 gp",
    "Acid (vial)": "25 gp",
    "Holy water (flask)": "25 gp",
    "Uncommon magic items, rarely in stock (always use these exact names): +1 weapon (e.g. "
    "'+1 longsword'), +1 shield, cloak of protection, boots of elvenkind, cloak of elvenkind, "
    "eyes of the eagle, gloves of thievery, gauntlets of ogre power, goggles of night, bag of "
    "holding, wand of magic missiles": "400 gp each",
    "Rare magic items (almost never for sale): +1 chain mail, +2 longsword, flame tongue "
    "longsword, ring of protection, bracers of defense": "4,000 gp each",
}
# What the hero might own one day. Buildings: what they cost to put up; ships: the 2024 price.
PROPERTY = {
    "Cottage or a small house in town": "1,000-2,000 gp",
    "Shop or trading post": "5,000 gp",
    "Inn, tavern or guildhall": "5,000 gp",
    "Noble's estate with a manor": "25,000 gp",
    "Fortified tower": "15,000 gp",
    "Keep or small castle": "50,000 gp",
    "Rowboat": "50 gp",
    "Keelboat": "3,000 gp",
    "Sailing ship": "10,000 gp",
    "Stall at a market, rented": "1 gp a day",
}
_PROPERTY = re.compile(
    r"\b(?:(?:buy|own|rent|build|purchase|cost|price|much)\b.{0,60}\b(?:shop|store|house|home|inn|"
    r"tavern|tower|keep|castle|manor|estate|building|property|land|farm|ship|boat|stall|business)|"
    r"(?:shop|store|house|home|inn|tavern|place|business|tower|castle|ship) of my own)\b", re.I,
)  # fmt: skip
_SHOPPING = re.compile(
    r"\b(buy|buys|bought|sell|sells|sold|shop|shops|store|merchant|trader|vendor|market|"
    r"price|prices|cost|costs|how much|haggle|barter|purchase|pay for|hire)\b",
    re.I,
)


def price_guide(action: str, trade_talk: str = "") -> str:
    """The price list when the action is about buying or selling; empty otherwise."""
    if _PROPERTY.search(action):
        listed = "; ".join(f"{what}: {price}" for what, price in PROPERTY.items())
        return (
            f"What it costs to own something (never cheaper than this by much): {listed}. Whoever "
            "sells it wants the whole price; a loan, a partner or a favour are other ways in. From "
            "level 5 a hero can found a Bastion of their own."
        )
    if not _SHOPPING.search(action):
        return ""
    listed = "; ".join(f"{item}: {price}" for item, price in PRICES.items())
    return (
        "Standard prices (Player's Handbook; merchants may haggle a little, and sell to the hero at "
        f"these prices but buy for about half): {listed}. When the hero deals with someone who sells, "
        "say plainly who or where it is (the smith, the general store, a peddler): that opens the "
        "game's Market screen."
        + (f" {trade_talk} Whoever knows the trade can say so." if trade_talk else "")
    )

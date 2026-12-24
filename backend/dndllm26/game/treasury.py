"""The treasury: every magic item Tavernlight knows, and what each one does.

Names and effects follow the System Reference Document (see NOTICE.md); the wording is our own.
Items are read from the plain names in a hero's pack, so anything the GM hands out works as long
as it carries its usual name: "+1 longsword", "flame tongue rapier", "mithral chain shirt",
"ring of fire resistance", "belt of hill giant strength".

`identify` turns a name into its Item, `base_name` finds the ordinary weapon or armour under the
magic, and `active_items` lists what is really working for a hero: items that ask for attunement
do nothing until the hero is attuned to them (see attunement.py).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from functools import lru_cache

from dndllm26.db.models import Character
from dndllm26.game.inventory import parse_entry

RARITIES = ("common", "uncommon", "rare", "very rare", "legendary")
# What a magic item fetches, in gold; things that are used up are worth half.
VALUE_GP = {"common": 100, "uncommon": 400, "rare": 4000, "very rare": 40000, "legendary": 200000}
CASTERS = ("Bard", "Cleric", "Druid", "Paladin", "Ranger", "Sorcerer", "Warlock", "Wizard")
ELEMENTS = ("acid", "cold", "fire", "force", "lightning", "necrotic", "poison", "psychic",
            "radiant", "thunder")  # fmt: skip


@dataclass(frozen=True)
class Item:
    name: str
    kind: str  # weapon, armor, shield, ring, wand, staff, wondrous, potion, book
    rarity: str
    note: str
    attune: bool = False
    classes: tuple[str, ...] = ()  # who can attune to it; empty for anyone
    ancestry: str = ""
    base: str = ""  # the ordinary weapon or armour it counts as
    plus: int = 0  # to hit and damage, or to AC for armour and shields
    ac: int = 0
    bare_ac: int = 0  # only without armour or a shield
    robe_ac: int = 0  # AC 15 + Dex when no armour is worn
    saves: int = 0
    checks: int = 0
    hit: tuple[tuple[str, str], ...] = ()  # extra (dice, type) on every hit
    bane: tuple[tuple[str, ...], str, str] | None = None  # (kinds, dice, type)
    nat20: tuple[int, str] | None = None  # flat extra damage on a natural 20
    drains: bool = False  # the nat20 damage heals the wielder
    beheads: bool = False
    venom: bool = False  # Dagger of Venom: once a long rest
    bow_damage: int = 0
    scores: tuple[tuple[str, int], ...] = ()  # sets an ability to this if it's lower
    raises: tuple[tuple[str, int], ...] = ()  # adds to an ability, to 20 at most
    resist: tuple[str, ...] = ()
    immune: tuple[str, ...] = ()
    advantage: tuple[str, ...] = ()  # skills rolled with advantage
    skill: tuple[tuple[str, int], ...] = ()
    save_advantage: tuple[str, ...] = ()  # "spells", "poison"
    dark_sight: bool = False
    min_speed: int = 0
    double_speed: bool = False
    crit_proof: bool = False
    quiet: bool = False  # no Stealth trouble from this armour
    trained: bool = False  # anyone may wear it
    free_hand: bool = False  # a shield that needs no hand
    spells: tuple[tuple[str, int], ...] = ()  # (spell, charges it costs)
    charges: int = 0
    regains: str = ""  # dice of charges back each long rest; "" means they never return
    fixed_dc: int = 0
    fixed_attack: int = 0  # the item aims for itself
    spell_attack: int = 0
    spell_dc: int = 0
    blur: bool = False  # Cloak of Displacement
    evade: bool = False  # Ring of Evasion
    free_action: bool = False
    steadies: bool = False  # Periapt of Wound Closure
    mends: bool = False  # Ring of Regeneration
    pearl: bool = False
    vigilant: bool = False
    study: tuple[str, int] | None = None  # a book that raises an ability for good
    story: bool = False  # does its work in the story, through the GM


def _worn(name: str, rarity: str, note: str, **rest: object) -> Item:
    return Item(name, str(rest.pop("kind", "wondrous")), rarity, note, **rest)  # type: ignore[arg-type]


def _story(name: str, rarity: str, note: str, **rest: object) -> Item:
    return _worn(name, rarity, note, story=True, **rest)


_GIANTS = (("hill", 21, "rare", "uncommon"), ("stone", 23, "very rare", "rare"),
           ("frost", 23, "very rare", "rare"), ("fire", 25, "very rare", "rare"),
           ("cloud", 27, "legendary", "very rare"), ("storm", 29, "legendary", "legendary"))  # fmt: skip
_STONES = (("strength", "strength"), ("agility", "dexterity"), ("fortitude", "constitution"),
           ("intellect", "intelligence"), ("insight", "wisdom"), ("leadership", "charisma"))  # fmt: skip
_BOOKS = (("manual of gainful exercise", "strength"), ("manual of quickness of action", "dexterity"),
          ("manual of bodily health", "constitution"), ("tome of clear thought", "intelligence"),
          ("tome of understanding", "wisdom"),
          ("tome of leadership and influence", "charisma"))  # fmt: skip

_ITEMS: tuple[Item, ...] = (
    # --- Worn protection -------------------------------------------------------------------
    _worn("cloak of protection", "uncommon", "+1 AC and +1 to every saving throw", attune=True,
          ac=1, saves=1),
    _worn("ring of protection", "rare", "+1 AC and +1 to every saving throw", attune=True, ac=1,
          saves=1, kind="ring"),
    _worn("bracers of defense", "rare", "+2 AC while you wear no armour and carry no shield",
          attune=True, bare_ac=2),
    _worn("cloak of displacement", "rare", "the first attack against you each round is made with "
          "disadvantage", attune=True, blur=True),
    _worn("robe of the archmagi", "legendary", "AC 15 + Dexterity without armour, advantage on "
          "saves against spells, and +2 to your spells' attacks and save DC", attune=True,
          classes=("Sorcerer", "Warlock", "Wizard"), robe_ac=15, save_advantage=("spells",),
          spell_attack=2, spell_dc=2),
    _worn("robe of stars", "very rare", "+1 to every saving throw", attune=True, saves=1),
    _worn("mantle of spell resistance", "rare", "advantage on saving throws against spells",
          attune=True, save_advantage=("spells",)),
    _worn("scarab of protection", "legendary", "advantage on saving throws against spells",
          attune=True, save_advantage=("spells",)),
    _worn("brooch of shielding", "uncommon", "half damage from force", attune=True,
          resist=("force",)),
    _worn("ioun stone of protection", "rare", "+1 AC", attune=True, ac=1),
    _worn("ioun stone of awareness", "rare", "you roll initiative twice and keep the better",
          attune=True, vigilant=True),
    # --- Strength, wits and hardiness --------------------------------------------------------
    _worn("gauntlets of ogre power", "uncommon", "your Strength is 19", attune=True,
          scores=(("strength", 19),)),
    _worn("headband of intellect", "uncommon", "your Intelligence is 19", attune=True,
          scores=(("intelligence", 19),)),
    _worn("amulet of health", "rare", "your Constitution is 19, with the hit points to match",
          attune=True, scores=(("constitution", 19),)),
    *(_worn(f"belt of {giant} giant strength", rarity, f"your Strength is {score}", attune=True,
            scores=(("strength", score),)) for giant, score, rarity, _ in _GIANTS),
    _worn("belt of dwarvenkind", "rare", "+2 Constitution (to 20 at most), half damage from "
          "poison, advantage on saves against it, and sight in the dark", attune=True,
          raises=(("constitution", 2),), resist=("poison",), save_advantage=("poison",),
          dark_sight=True),
    *(_worn(f"ioun stone of {word}", "very rare", f"+2 {ability.title()} (to 20 at most)",
            attune=True, raises=((ability, 2),)) for word, ability in _STONES),
    _worn("stone of good luck", "uncommon", "+1 to ability checks and saving throws", attune=True,
          checks=1, saves=1),
    _worn("periapt of proof against poison", "rare", "poison can't hurt you", immune=("poison",)),
    _worn("periapt of health", "uncommon", "you can't catch any disease", story=True),
    _worn("periapt of wound closure", "uncommon", "you steady yourself when dying, and hit dice "
          "heal twice as much", attune=True, steadies=True),
    # --- Skill and movement -------------------------------------------------------------------
    _worn("boots of elvenkind", "uncommon", "advantage on Stealth checks", advantage=("Stealth",)),
    _worn("cloak of elvenkind", "uncommon", "advantage on Stealth checks", attune=True,
          advantage=("Stealth",)),
    _worn("cloak of the bat", "rare", "advantage on Stealth checks, and you can glide through the "
          "dark on its edges", attune=True, advantage=("Stealth",)),
    _worn("eyes of the eagle", "uncommon", "advantage on Perception checks", attune=True,
          advantage=("Perception",)),
    _worn("eyes of minute seeing", "uncommon", "advantage on Investigation checks",
          advantage=("Investigation",)),
    _worn("robe of eyes", "rare", "advantage on Perception checks, and sight in the dark",
          attune=True, advantage=("Perception",), dark_sight=True),
    _worn("gloves of swimming and climbing", "uncommon", "advantage on Athletics checks",
          attune=True, advantage=("Athletics",)),
    _worn("gloves of thievery", "uncommon", "+5 to Sleight of Hand checks",
          skill=(("Sleight of Hand", 5),)),
    _worn("goggles of night", "uncommon", "see in the dark", dark_sight=True),
    _worn("boots of striding and springing", "uncommon", "your speed is at least 30 feet and you "
          "jump three times as far", attune=True, min_speed=30),
    _worn("boots of speed", "rare", "your speed is doubled in a pinch, and foes rarely land a "
          "parting swing", attune=True, double_speed=True),
    _worn("boots of the winterlands", "uncommon", "half damage from cold; ice and snow don't slow "
          "you", attune=True, resist=("cold",)),
    _worn("slippers of spider climbing", "uncommon", "you walk on walls and ceilings: advantage "
          "on Athletics checks", attune=True, advantage=("Athletics",)),
    _worn("cloak of arachnida", "very rare", "half damage from poison, you climb like a spider, "
          "and it casts Web once a day", attune=True, resist=("poison",), advantage=("Athletics",),
          spells=(("web", 1),), charges=1, regains="1", fixed_dc=13),
    _worn("bracers of archery", "uncommon", "+2 damage with a longbow or shortbow", attune=True,
          bow_damage=2),
    # --- Rings --------------------------------------------------------------------------------
    _worn("ring of evasion", "rare", "three times a day, a failed Dexterity save succeeds after "
          "all", attune=True, evade=True, charges=3, regains="1d3", kind="ring"),
    _worn("ring of free action", "rare", "you can't be paralyzed, restrained or held", attune=True,
          free_action=True, kind="ring"),
    _worn("ring of regeneration", "very rare", "your wounds close by themselves as the hours pass",
          attune=True, mends=True, kind="ring"),
    _worn("ring of warmth", "uncommon", "half damage from cold; the bitterest weather can't touch "
          "you", attune=True, resist=("cold",), kind="ring"),
    # --- Magic for spellcasters -----------------------------------------------------------------
    _worn("pearl of power", "uncommon", "once a day a short rest gives back a spent spell slot of "
          "level 3 or lower", attune=True, classes=CASTERS, pearl=True),
    _worn("wand of the war mage", "uncommon", "+1 to spell attacks", attune=True, classes=CASTERS,
          spell_attack=1, kind="wand"),
    _worn("wand of magic missiles", "uncommon", "fires Magic Missile without a spell slot",
          spells=(("magic_missile", 1),), charges=7, regains="1d6+1", kind="wand"),
    _worn("wand of web", "uncommon", "casts Web (save DC 13)", attune=True, classes=CASTERS,
          spells=(("web", 1),), charges=7, regains="1d6+1", fixed_dc=13, kind="wand"),
    _worn("wand of fireballs", "rare", "casts Fireball (save DC 15)", attune=True, classes=CASTERS,
          spells=(("fireball", 1),), charges=7, regains="1d6+1", fixed_dc=15, kind="wand"),
    _worn("wand of lightning bolts", "rare", "casts Lightning Bolt (save DC 15)", attune=True,
          classes=CASTERS, spells=(("lightning_bolt", 1),), charges=7, regains="1d6+1",
          fixed_dc=15, kind="wand"),
    _worn("wand of binding", "rare", "casts Hold Person (save DC 17, 2 charges)", attune=True,
          classes=CASTERS, spells=(("hold_person", 2),), charges=7, regains="1d6+1", fixed_dc=17,
          kind="wand"),
    _worn("staff of healing", "rare", "casts Cure Wounds (1 charge) or Mass Cure Wounds (5)",
          attune=True, classes=("Bard", "Cleric", "Druid"),
          spells=(("cure_wounds", 1), ("mass_cure_wounds", 5)), charges=10, regains="1d6+4",
          kind="staff", base="quarterstaff"),
    _worn("staff of fire", "very rare", "half damage from fire; casts Burning Hands (1 charge) or "
          "Fireball (3)", attune=True, classes=("Druid", "Sorcerer", "Warlock", "Wizard"),
          resist=("fire",), spells=(("burning_hands", 1), ("fireball", 3)), charges=10,
          regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of frost", "very rare", "half damage from cold; casts Ice Storm (4 charges) or "
          "Cone of Cold (5)", attune=True, classes=("Druid", "Sorcerer", "Warlock", "Wizard"),
          resist=("cold",), spells=(("ice_storm", 4), ("cone_of_cold", 5)), charges=10,
          regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("circlet of blasting", "uncommon", "casts Scorching Ray once a day (+5 to hit)",
          spells=(("scorching_ray", 1),), charges=1, regains="1", fixed_attack=5),
    _worn("necklace of fireballs", "rare", "six beads, each a Fireball (save DC 15); they don't "
          "grow back", spells=(("fireball", 1),), charges=6, fixed_dc=15),
    # --- Named weapons ---------------------------------------------------------------------------
    Item("sun blade", "weapon", "rare", "a blade of sunlight: +2 to hit and damage, radiant, and "
         "+1d8 against the undead", attune=True, base="longsword", plus=2,
         bane=(("undead",), "1d8", "radiant")),
    Item("holy avenger", "weapon", "legendary", "+3 to hit and damage, +2d10 radiant against "
         "fiends and the undead, and advantage on saves against spells", attune=True,
         classes=("Paladin",), base="longsword", plus=3,
         bane=(("undead", "fiend"), "2d10", "radiant"), save_advantage=("spells",)),
    Item("mace of disruption", "weapon", "rare", "+2d6 radiant against fiends and the undead",
         attune=True, base="mace", bane=(("undead", "fiend"), "2d6", "radiant")),
    Item("mace of smiting", "weapon", "rare", "+1 to hit and damage; a natural 20 strikes for 7 "
         "more", base="mace", plus=1, nat20=(7, "bludgeoning")),
    Item("dagger of venom", "weapon", "rare", "+1 to hit and damage; the first hit after a long "
         "rest adds 2d10 poison (Constitution save, DC 15)", base="dagger", plus=1, venom=True),
    Item("dwarven thrower", "weapon", "very rare", "+3 to hit and damage, +1d8 when it flies and "
         "comes back to your hand", attune=True, ancestry="dwarf", base="warhammer", plus=3,
         hit=(("1d8", "force"),)),
    # --- Named armour ------------------------------------------------------------------------------
    Item("elven chain", "armor", "rare", "+1 AC, and anyone can wear it", base="chain shirt",
         plus=1, trained=True),
    Item("glamoured studded leather", "armor", "rare", "+1 AC, and it looks like whatever clothes "
         "you like", base="studded leather armor", plus=1),
    Item("dwarven plate", "armor", "very rare", "+2 AC", base="plate armor", plus=2),
    Item("efreeti chain", "armor", "legendary", "+3 AC, and fire can't hurt you", attune=True,
         base="chain mail", plus=3, immune=("fire",)),
    Item("animated shield", "shield", "very rare", "floats beside you: a shield that leaves both "
         "hands free", attune=True, base="shield", free_hand=True, trained=True),
    Item("spellguard shield", "shield", "very rare", "advantage on saving throws against spells",
         attune=True, base="shield", save_advantage=("spells",)),
    # --- Books that change you -----------------------------------------------------------------------
    *(_worn(title, "very rare", f"six days of study raise your {ability.title()} by 2 for good",
            study=(ability, 2), kind="book") for title, ability in _BOOKS),
    # --- Things that shine in the story ---------------------------------------------------------------
    _story("bag of holding", "uncommon", "holds up to 500 pounds and never weighs more than 15"),
    _story("handy haversack", "rare", "a pack that holds 120 pounds, with whatever you want on "
           "top"),
    _story("portable hole", "rare", "a cloth that unfolds into a pit six feet wide and ten deep"),
    _story("rope of climbing", "uncommon", "sixty feet of rope that climbs and knots itself on "
           "command"),
    _story("decanter of endless water", "uncommon", "pours out fresh or salt water without end"),
    _story("immovable rod", "uncommon", "press the button and it stays exactly where it is, "
           "holding up to 8,000 pounds"),
    _story("chime of opening", "rare", "strike it and a lock, latch or lid opens; ten uses"),
    _story("hat of disguise", "uncommon", "makes you look like someone else (Disguise Self at "
           "will)", attune=True),
    _story("helm of comprehending languages", "uncommon", "you understand any tongue you hear or "
           "read"),
    _story("helm of telepathy", "uncommon", "you can read surface thoughts and send your own",
           attune=True),
    _story("medallion of thoughts", "uncommon", "you can read surface thoughts, three times a "
           "day", attune=True),
    _story("lantern of revealing", "uncommon", "its light shows what is invisible"),
    _story("gem of seeing", "rare", "look through it to see things as they truly are, three times "
           "a day", attune=True),
    _story("wand of secrets", "uncommon", "pulses when a secret door or trap is within 30 feet, "
           "three times a day", kind="wand"),
    _story("wand of magic detection", "uncommon", "casts Detect Magic, three times a day",
           kind="wand"),
    _story("ring of jumping", "uncommon", "you jump three times as far", attune=True, kind="ring"),
    _story("ring of swimming", "uncommon", "you swim as fast as others run", kind="ring"),
    _story("ring of water walking", "uncommon", "you walk on water as if it were stone",
           kind="ring"),
    _story("ring of feather falling", "rare", "you drift down safely from any fall", attune=True,
           kind="ring"),
    _story("ring of mind shielding", "uncommon", "no one can read your thoughts or tell if you "
           "lie", attune=True, kind="ring"),
    _story("ring of invisibility", "legendary", "you turn invisible at will until you attack or "
           "cast a spell", attune=True, kind="ring"),
    _story("boots of levitation", "rare", "you rise into the air at will", attune=True),
    _story("winged boots", "uncommon", "they fly for up to four hours a day", attune=True),
    _story("broom of flying", "uncommon", "carries you through the air as fast as a horse"),
    _story("carpet of flying", "very rare", "carries you and your friends through the air"),
    _story("cloak of the manta ray", "uncommon", "you breathe water and swim like a fish"),
    _story("necklace of adaptation", "uncommon", "you breathe in any air, and no gas can harm you",
           attune=True),
    _story("dust of disappearance", "uncommon", "a pinch thrown in the air hides everyone near "
           "you for a few minutes"),
    _story("folding boat", "rare", "a box that unfolds into a rowing boat or a small ship"),
    _story("crystal ball", "very rare", "shows you someone far away (Scrying)", attune=True),
    _story("eversmoking bottle", "uncommon", "pours out thick smoke that hides everything"),
    _story("pipes of haunting", "uncommon", "their music sends those who hear it running, three "
           "times a day"),
)  # fmt: skip


def _potion(name: str, rarity: str, note: str, **rest: object) -> Item:
    return Item(name, "potion", rarity, note, **rest)  # type: ignore[arg-type]


POTIONS: tuple[Item, ...] = (
    _potion("healing potion", "common", "restores 2d4+2 HP"),
    _potion("potion of greater healing", "uncommon", "restores 4d4+4 HP"),
    _potion("potion of superior healing", "rare", "restores 8d4+8 HP"),
    _potion("potion of supreme healing", "very rare", "restores 10d4+20 HP"),
    _potion("potion of climbing", "common", "advantage on Athletics checks for an hour",
            advantage=("Athletics",)),
    _potion("antitoxin", "common", "advantage on saving throws against poison for an hour",
            save_advantage=("poison",)),
    *(_potion(f"potion of {giant} giant strength", rarity, f"your Strength is {score} for an hour",
              scores=(("strength", score),)) for giant, score, _, rarity in _GIANTS),
    *(_potion(f"potion of {element} resistance", "uncommon", f"half damage from {element} for an "
              "hour", resist=(element,)) for element in ELEMENTS),
    _potion("potion of heroism", "rare", "10 temporary HP, and you fight as if blessed for an hour"),
    _potion("potion of invisibility", "very rare", "you vanish until you attack or cast a spell: "
            "your next attack strikes from hiding", advantage=("Stealth",)),
    _potion("potion of speed", "very rare", "+2 AC and one more weapon attack each turn, for one "
            "fight"),
    _potion("oil of sharpness", "very rare", "+3 to hit and damage with your weapon for an hour"),
    _potion("potion of water breathing", "uncommon", "you breathe water for an hour", story=True),
    _potion("potion of flying", "very rare", "you fly for an hour", story=True),
    _potion("potion of gaseous form", "rare", "you become a cloud of mist for an hour", story=True),
    _potion("potion of mind reading", "rare", "you read surface thoughts for a few minutes",
            story=True),
    _potion("potion of animal friendship", "uncommon", "beasts trust you for an hour", story=True),
    _potion("potion of growth", "uncommon", "you grow to twice your height for a few hours",
            story=True),
    _potion("potion of diminution", "rare", "you shrink to a few inches tall for a few hours",
            story=True),
)  # fmt: skip

BY_NAME: dict[str, Item] = {item.name: item for item in (*_ITEMS, *POTIONS)}
_ALIASES = {
    "bracers of defence": "bracers of defense",
    "potion of healing": "healing potion",
    "greater healing potion": "potion of greater healing",
    "superior healing potion": "potion of superior healing",
    "supreme healing potion": "potion of supreme healing",
    "luckstone": "stone of good luck",
    "vial of antitoxin": "antitoxin",
    "glamored studded leather": "glamoured studded leather",
    "wand of fireball": "wand of fireballs",
    "wand of lightning bolt": "wand of lightning bolts",
    "wand of magic missile": "wand of magic missiles",
    "potion of giant strength": "potion of hill giant strength",
    "belt of giant strength": "belt of hill giant strength",
    "slippers of spider climb": "slippers of spider climbing",
    "gloves of ogre power": "gauntlets of ogre power",
}

# Magic that can sit on any weapon: (rarity, note, what it adds).
WEAPON_MAGIC: dict[str, tuple[str, str, dict[str, object]]] = {
    "flame tongue": ("rare", "+2d6 fire on every hit", {"attune": True, "hit": (("2d6", "fire"),)}),
    "frost brand": (
        "very rare",
        "+1d6 cold on every hit, and half damage from fire",
        {"attune": True, "hit": (("1d6", "cold"),), "resist": ("fire",)},
    ),
    "vicious": ("rare", "+2d6 damage on every hit", {"hit": (("2d6", "weapon"),)}),
    "dragon slayer": (
        "rare",
        "+1 to hit and damage, and +3d6 against dragons",
        {"plus": 1, "bane": (("dragon",), "3d6", "weapon")},
    ),
    "giant slayer": (
        "rare",
        "+1 to hit and damage, and +2d6 against giants",
        {"plus": 1, "bane": (("giant",), "2d6", "weapon")},
    ),
    "vorpal": (
        "legendary",
        "+3 to hit and damage, and a natural 20 takes the head off",
        {"attune": True, "plus": 3, "beheads": True},
    ),
    "of sharpness": (
        "very rare",
        "a natural 20 cuts for 14 more",
        {"attune": True, "nat20": (14, "slashing")},
    ),
    "of life stealing": (
        "rare",
        "a natural 20 drains 15 more and gives it to you",
        {"attune": True, "nat20": (15, "necrotic"), "drains": True},
    ),
    "of wounding": (
        "rare",
        "+2d6 necrotic on every hit",
        {"attune": True, "hit": (("2d6", "necrotic"),)},
    ),
}
_PLUS_RARITY = {
    "weapon": ("", "uncommon", "rare", "very rare"),
    "shield": ("", "uncommon", "rare", "very rare"),
    "armor": ("", "rare", "very rare", "legendary"),
}
_LEAD = re.compile(
    r"^(?:\+(?P<plus>[1-3])\s+|(?P<silver>silver(?:ed)?)\s+|(?P<metal>adamantine|mithral)\s+"
    r"|(?P<magic>flame tongue|frost brand|dragon slayer|giant slayer|vicious|vorpal)(?:\s+|$))"
)
_TAIL = re.compile(r"\s+(?P<magic>of (?:sharpness|life stealing|wounding))$")
_WARD = re.compile(rf"^(?P<what>.+) of (?P<element>{'|'.join(ELEMENTS)}) resistance$")
_ALT_WARD = re.compile(rf"^(?P<what>.+) of resistance(?: to (?P<element>{'|'.join(ELEMENTS)}))?$")
_SCALES = {"red": "fire", "gold": "fire", "brass": "fire", "white": "cold", "silver": "cold",
           "blue": "lightning", "bronze": "lightning", "black": "acid", "copper": "acid",
           "green": "poison"}  # fmt: skip
_SCALE_MAIL = re.compile(rf"^(?:(?P<colour>{'|'.join(_SCALES)}) )?dragon scale mail$")
_WAR_MAGE = re.compile(r"^(?:\+([1-3]) )?wand of the war mage(?: \+([1-3]))?$")
_LOOSE = {"sword": "longsword", "blade": "longsword", "axe": "battleaxe", "hammer": "warhammer",
          "bow": "longbow", "crossbow": "light crossbow", "staff": "quarterstaff",
          "weapon": "longsword"}  # fmt: skip


def _weapon_bases() -> dict[str, str]:
    from dndllm26.game.weapons import WEAPON_DICE

    return WEAPON_DICE


def _armor_bases() -> dict[str, tuple[str, int]]:
    from dndllm26.game.armor import ARMOR

    return ARMOR


def _strip(name: str) -> tuple[str, int, set[str], bool]:
    """(what is left, plus, magic words, silvered) once the magic is read off a name."""
    plus, words, silver = 0, set(), False
    rest = name
    while match := _LEAD.match(rest):
        if match["plus"]:
            plus = int(match["plus"])
        elif match["silver"]:
            silver = True
        else:
            words.add(match["metal"] or match["magic"])
        rest = rest[match.end() :].strip()
    if tail := _TAIL.search(rest):
        words.add(tail["magic"])
        rest = rest[: tail.start()].strip()
    return rest, plus, words, silver


@lru_cache(maxsize=4096)
def base_name(name: str) -> str:
    """The ordinary weapon or armour under the magic: 'flame tongue rapier' is a rapier."""
    name = " ".join(name.casefold().split())
    known = BY_NAME.get(_ALIASES.get(name, name))
    if known and known.base:
        return known.base
    if _SCALE_MAIL.match(name):
        return "scale mail"
    if ward := (_WARD.match(name) or _ALT_WARD.match(name)):
        inner, _plus, _words, _silver = _strip(ward["what"])
        if inner in _armor_bases() or inner == "shield":
            return inner
    rest, _plus, words, _silver = _strip(name)
    if rest in _weapon_bases() or rest in _armor_bases():
        return rest
    if words & WEAPON_MAGIC.keys():
        return _LOOSE.get(rest, "longsword") if not rest or rest in _LOOSE else rest
    return rest


def _enchanted_weapon(name: str, plus: int, words: set[str]) -> Item | None:
    base = base_name(name)
    if base not in _weapon_bases() and base not in _LOOSE:
        return None
    parts: dict[str, object] = {"plus": plus}
    notes, rarity = [], _PLUS_RARITY["weapon"][plus] if plus else ""
    if plus:
        notes.append(f"+{plus} to hit and damage")
    for word in WEAPON_MAGIC:
        if word not in words:
            continue
        magic_rarity, note, adds = WEAPON_MAGIC[word]
        notes.append(note)
        rarity = max(rarity, magic_rarity, key=lambda r: RARITIES.index(r) if r else -1)
        for key, value in adds.items():
            if key == "plus":
                parts["plus"] = max(int(str(parts["plus"])), int(str(value)))
            elif key in {"hit", "resist"}:
                parts[key] = (*parts.get(key, ()), *value)  # type: ignore[misc]
            else:
                parts[key] = value
    if not notes:
        return None
    return Item(name, "weapon", rarity, "; ".join(notes), base=base, **parts)  # type: ignore[arg-type]


def _enchanted_armor(name: str, plus: int, words: set[str], element: str) -> Item | None:
    base = base_name(name)
    shield = base == "shield"
    if not shield and base not in _armor_bases() and base not in {"armor", "armour"}:
        return None
    kind = "shield" if shield else "armor"
    notes, rarities = [], []
    parts: dict[str, object] = {"plus": plus}
    if plus:
        notes.append(f"+{plus} AC")
        rarities.append(_PLUS_RARITY[kind][plus])
    if "adamantine" in words and not shield:
        notes.append("a critical hit against you is only a hit")
        rarities.append("uncommon")
        parts["crit_proof"] = True
    if "mithral" in words and not shield:
        notes.append("light and quiet: no trouble with Stealth")
        rarities.append("uncommon")
        parts["quiet"] = True
    if element:
        notes.append(f"half damage from {element}")
        rarities.append("rare")
        parts["resist"] = (element,)
        parts["attune"] = True
    if not notes:
        return None
    rarity = max(rarities, key=RARITIES.index)
    return Item(name, kind, rarity, "; ".join(notes), base=base, **parts)  # type: ignore[arg-type]


@lru_cache(maxsize=4096)
def identify(name: str) -> Item | None:
    """The magic item this name stands for, or None for ordinary gear."""
    name = " ".join(name.casefold().split())
    name = _ALIASES.get(name, name)
    if name in BY_NAME:
        return BY_NAME[name]
    if match := _WAR_MAGE.match(name):
        plus = int(match[1] or match[2] or 1)
        return replace(
            BY_NAME["wand of the war mage"],
            name=name,
            rarity=("", "uncommon", "rare", "very rare")[plus],
            note=f"+{plus} to spell attacks",
            spell_attack=plus,
        )
    if match := _SCALE_MAIL.match(name):
        element = _SCALES[match["colour"] or "red"]
        return Item(name, "armor", "very rare", f"+1 AC, and half damage from {element}",
                    attune=True, base="scale mail", plus=1, resist=(element,))  # fmt: skip
    ward = _WARD.match(name) or _ALT_WARD.match(name)
    if ward and ward["what"] in {"ring", "a ring"}:
        element = ward["element"] or "fire"
        return Item(name, "ring", "rare", f"half damage from {element}", attune=True,
                    resist=(element,))  # fmt: skip
    element = ""
    inner = name
    if ward:
        inner, element = ward["what"], ward["element"] or "fire"
    rest, plus, words, _silver = _strip(inner)
    armour = _enchanted_armor(inner, plus, words, element)
    if armour:
        return replace(armour, name=name)
    if rest in {"weapon", ""} and not (plus or words & WEAPON_MAGIC.keys()):
        return None
    return _enchanted_weapon(inner, plus, words)


def carried(character: Character) -> list[tuple[str, int]]:
    """(name, how many) for everything in the pack, in order."""
    found = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed:
            found.append((parsed[0].casefold(), parsed[1]))
    return found


def pack_items(character: Character) -> list[Item]:
    """Every magic item carried, whether or not it is doing anything."""
    return [item for name, _count in carried(character) if (item := identify(name)) is not None]


def may_attune(character: Character, item: Item) -> str:
    """'' if this hero can attune to the item, else who can."""
    if item.classes and character.character_class not in item.classes:
        if item.classes == CASTERS:
            return "Only a spellcaster can attune to it."
        return f"Only a {' or '.join(item.classes)} can attune to it."
    if item.ancestry and (character.ancestry or "").casefold() != item.ancestry:
        return f"Only a {item.ancestry} can attune to it."
    return ""


def drunk(character: Character) -> list[Item]:
    """Potions and oils still working on this hero."""
    resources = json.loads(character.resources_json or "{}")
    return [item for name in resources.get("elixirs", []) if (item := identify(str(name)))]


def active_items(character: Character) -> list[Item]:
    """The magic that is working right now: anything that needs no attunement, items the hero is
    attuned to, and potions that haven't worn off. Weapons and armour count only while used, which
    the callers check."""
    from dndllm26.game.attunement import attuned

    bound = set(attuned(character))
    found = [
        item
        for name, _count in carried(character)
        if (item := identify(name)) is not None
        and item.kind != "potion"
        and (not item.attune or name in bound)
    ]
    return found + drunk(character)


def weapon_in_hand(character: Character) -> Item | None:
    """The magic on the weapon the hero fights with, if it has any and it answers to them."""
    from dndllm26.game.attunement import attuned
    from dndllm26.game.weapons import WEAPON_DICE, holds_blade

    if holds_blade(character):
        return None
    for name, _count in carried(character):
        if base_name(name) in WEAPON_DICE:
            item = identify(name)
            if item is None:
                return None
            if item.attune and name not in attuned(character):
                # Not attuned: only the plain +N on it counts, not the magic.
                return replace(item, hit=(), bane=None, nat20=None, beheads=False, plus=0,
                               resist=(), save_advantage=(), spells=())  # fmt: skip
            return item
    return None


def worn_items(character: Character) -> list[Item]:
    """Active items that are on the hero: everything but weapons not in hand and armour or
    shields not in use."""
    from dndllm26.game.armor import shield_in_use, worn_entry

    body, arm = worn_entry(character), shield_in_use(character)
    hand = weapon_in_hand(character)
    found = []
    hand_seen = False
    for item in active_items(character):
        if item.kind == "weapon":
            if hand and item.name == hand.name and not hand_seen:
                hand_seen = True
                found.append(item)
            continue
        if item.kind == "armor" and item.name != body:
            continue
        if item.kind == "shield" and item.name != arm:
            continue
        found.append(item)
    return found


def value_gp(name: str) -> int:
    """What a magic item is worth in gold; 0 for ordinary things."""
    item = identify(name)
    if item is None:
        return 0
    if item.name in {"healing potion", "antitoxin"}:
        return 50
    worth = VALUE_GP[item.rarity]
    return worth // 2 if item.kind == "potion" else worth


def describe(name: str) -> str:
    """'Rare, needs attunement: +2d6 fire on every hit', or '' for ordinary gear."""
    item = identify(name)
    if item is None:
        return ""
    lead = item.rarity.capitalize()
    if item.attune:
        who = ""
        if item.classes and item.classes != CASTERS:
            who = f" by a {' or '.join(item.classes)}"
        elif item.classes:
            who = " by a spellcaster"
        elif item.ancestry:
            who = f" by a {item.ancestry}"
        lead += f", needs attunement{who}"
    text = f"{lead}: {item.note}"
    if item.spells and item.charges:
        text += f". {item.charges} charge{'s' if item.charges != 1 else ''}"
        if item.regains:
            text += (
                ", back with a long rest" if item.regains == "1" else f", {item.regains} back a day"
            )
    return text + "."

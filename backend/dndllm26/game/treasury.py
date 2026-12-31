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
VALUE_GP = {"common": 100, "uncommon": 400, "rare": 4000, "very rare": 40000, "legendary": 200000,
            "artifact": 0}  # fmt: skip
CASTERS = ("Bard", "Cleric", "Druid", "Paladin", "Ranger", "Sorcerer", "Warlock", "Wizard")
ELEMENTS = ("acid", "cold", "fire", "force", "lightning", "necrotic", "poison", "psychic",
            "radiant", "thunder")  # fmt: skip


@dataclass(frozen=True)
class Item:
    name: str
    kind: str  # weapon, armor, shield, ring, wand, staff, rod, wondrous, potion, book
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
    spells: tuple[tuple[str, int], ...] = ()  # (spell or power, charges it costs)
    at: tuple[tuple[str, int], ...] = ()  # the level it casts them at, when that's above their own
    pools: tuple[tuple[str, int], ...] = ()  # spells with uses of their own, apart from the charges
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
    nights: int = 0  # how long it sleeps once used up; 0 for charges that come back every dawn
    aims: bool = False  # its attack is the bearer's own: Dexterity and proficiency
    quick: bool = False  # what it casts takes only a bonus action
    warns: bool = False  # Weapon of Warning: the whole party is quick off the mark
    oath: bool = False  # Oathbow
    slays: bool = False  # Nine Lives Stealer
    luck: bool = False  # Luck Blade
    undead_light: bool = False  # Helm of Brilliance
    half_weapons: bool = False  # Armor of Invulnerability
    ranged_ac: int = 0  # against arrows and bolts
    ranged_half: bool = False
    snares: bool = False  # Gloves of Missile Snaring
    stores: int = 0  # levels of spells it can hold
    absorbs: int = 0  # swallows spells up to this level, as a reaction
    more_hp: int = 0  # hit points for each level
    mastery: int = 0  # Ioun Stone of Mastery: on everything proficiency counts for
    sworn: tuple[str, ...] = ()  # advantage against these kinds, and they have disadvantage
    curse: str = ""  # what comes with it, once someone is attuned
    brittle: bool = (
        False  # Armor of Vulnerability: one kind of weapon does half, the other two double
    )
    use: str = ""  # what the button on it says, for things used between fights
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
_HORNS = (("silver", 2, "rare"), ("brass", 3, "rare"), ("bronze", 4, "very rare"),
          ("iron", 5, "legendary"))  # fmt: skip
_FIGURINES = (
    ("bronze griffon figurine", "rare", "becomes a griffon, once every five days",
     "figurine_griffon", 5),
    ("golden lions figurines", "rare", "become two lions, once a week", "figurine_lions", 7),
    ("ivory goat figurine", "rare", "becomes a giant goat, once a month", "figurine_goat", 30),
    ("marble elephant figurine", "rare", "becomes an elephant, once a week", "figurine_elephant", 7),
    ("obsidian steed figurine", "very rare", "becomes a nightmare, once every five days; it doesn't "
     "always listen", "figurine_steed", 5),
    ("onyx dog figurine", "rare", "becomes a mastiff that can talk, once a week", "figurine_dog", 7),
    ("serpentine owl figurine", "rare", "becomes a giant owl that speaks in your mind, once every two "
     "days", "figurine_owl", 2),
    ("ebony fly figurine", "rare", "becomes a fly you can ride, once every two days", "figurine_fly",
     2),
)  # fmt: skip
_TOKENS = (
    ("anchor", "uncommon", "touched to a ship, holds it still for a day"),
    ("bird", "rare", "becomes a huge bird that carries you 144 miles in a day"),
    ("fan", "uncommon", "becomes a fan that fills one ship's sails for eight hours"),
    ("swan boat", "rare", "becomes a boat like a swan, for a day"),
    ("tree", "uncommon", "becomes a sixty-foot oak"),
)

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
    _worn("robe of stars", "very rare", "+1 to every saving throw; its six stars are each a level 5 "
          "Magic Missile, and grow back", attune=True, saves=1, spells=(("magic_missile", 1),),
          at=(("magic_missile", 5),), charges=6, regains="1d6"),
    _worn("mantle of spell resistance", "rare", "advantage on saving throws against spells",
          attune=True, save_advantage=("spells",)),
    _worn("scarab of protection", "legendary", "+1 AC and advantage on saving throws against "
          "spells", attune=True, ac=1, save_advantage=("spells",)),
    _worn("brooch of shielding", "uncommon", "half damage from force", attune=True,
          resist=("force",)),
    _worn("ioun stone of protection", "rare", "+1 AC", attune=True, ac=1),
    _worn("ioun stone of awareness", "rare", "you roll initiative twice and keep the better, and "
          "have advantage on Perception checks", attune=True, vigilant=True,
          advantage=("Perception",)),
    _story("ioun stone of sustenance", "rare", "you need neither food nor drink", attune=True),
    _worn("ioun stone of reserve", "rare", "holds up to 4 levels of spells cast into it, for you to "
          "cast later", attune=True, stores=4, use="Store a spell"),
    _worn("ring of spell storing", "rare", "holds up to 5 levels of spells cast into it, for whoever "
          "wears it to cast later", attune=True, stores=5, kind="ring", use="Store a spell"),
    _worn("ioun stone of mastery", "legendary", "+1 to everything your proficiency counts for",
          attune=True, mastery=1),
    _worn("ioun stone of regeneration", "legendary", "your wounds close by themselves as the hours "
          "pass", attune=True, mends=True),
    _worn("ioun stone of absorption", "very rare", "cancels a foe's spell of level 4 or lower, as a "
          "reaction, until it has swallowed 20 levels of them", attune=True, absorbs=4, charges=20),
    _worn("ioun stone of greater absorption", "legendary", "cancels a foe's spell of level 8 or "
          "lower, as a reaction, until it has swallowed 20 levels of them", attune=True, absorbs=8,
          charges=20),
    _worn("rod of absorption", "very rare", "swallows a foe's spell aimed at you, as a reaction, "
          "until it holds 50 levels of them", attune=True, absorbs=9, charges=50, kind="rod"),
    _worn("ring of spell turning", "legendary", "advantage on saving throws against spells, and a "
          "spell you shrug off turns back on whoever cast it", attune=True,
          save_advantage=("spells",), kind="ring"),
    _worn("gloves of missile snaring", "uncommon", "you snatch arrows out of the air: 1d10 + "
          "Dexterity less damage from a shot, once a round", attune=True, snares=True),
    _worn("rod of alertness", "very rare", "advantage on initiative and Perception checks; planted "
          "in the ground, once a day, its light gives the party +1 AC and +1 to saves", attune=True,
          vigilant=True, advantage=("Perception",), kind="rod", spells=(
              ("detect_evil_and_good", 0), ("detect_magic", 0), ("detect_poison_and_disease", 0),
              ("see_invisibility", 0)), pools=(("protective_light", 1),), regains="1"),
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
    _worn("periapt of health", "uncommon", "once a day it heals 2d4+2 HP, and you have advantage "
          "on saves against poison", attune=True, save_advantage=("poison",), charges=1,
          regains="1", use="Heal 2d4+2"),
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
    _worn("wand of binding", "rare", "casts Hold Person (2 charges) or Hold Monster (5), save DC "
          "17", attune=True, spells=(("hold_person", 2), ("hold_monster", 5)), charges=7, regains="1d6+1",
          fixed_dc=17, kind="wand"),
    _worn("wand of fear", "rare", "casts Command (1 charge) or Fear (3), save DC 15", attune=True,
          spells=(("command", 1), ("fear", 3)), charges=7, regains="1d6+1", fixed_dc=15,
          kind="wand"),
    _worn("wand of paralysis", "rare", "a thin blue ray that paralyzes (Constitution save, DC 15)",
          attune=True, classes=CASTERS, spells=(("paralysing_ray", 1),), charges=7,
          regains="1d6+1", fixed_dc=15, kind="wand"),
    _worn("wand of polymorph", "very rare", "casts Polymorph (save DC 15)", attune=True,
          classes=CASTERS, spells=(("polymorph", 1),), charges=7, regains="1d6+1", fixed_dc=15,
          kind="wand"),
    _worn("wand of wonder", "rare", "does something different every time, and not always what you "
          "would like (save DC 15)", attune=True, spells=(("wonder", 1),), charges=7,
          regains="1d6+1", fixed_dc=15, kind="wand"),
    _worn("wand of enemy detection", "rare", "points at the nearest creature that means you harm, "
          "for a minute at a time", attune=True, charges=7, regains="1d6+1", kind="wand",
          story=True),
    _worn("staff of healing", "rare", "casts Cure Wounds (1 charge) or Mass Cure Wounds (5)",
          attune=True, classes=("Bard", "Cleric", "Druid"),
          spells=(("cure_wounds", 1), ("lesser_restoration", 2), ("mass_cure_wounds", 5)),
          charges=10, regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of fire", "very rare", "half damage from fire; casts Burning Hands (1 charge), "
          "Fireball (3) or Wall of Fire (4)", attune=True,
          classes=("Druid", "Sorcerer", "Warlock", "Wizard"), resist=("fire",),
          spells=(("burning_hands", 1), ("fireball", 3), ("wall_of_fire", 4)), charges=10,
          regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of frost", "very rare", "half damage from cold; casts Fog Cloud (1 charge), Ice "
          "Storm (4), Wall of Ice (4) or Cone of Cold (5)", attune=True,
          classes=("Druid", "Sorcerer", "Warlock", "Wizard"), resist=("cold",),
          spells=(("fog_cloud", 1), ("ice_storm", 4), ("wall_of_ice", 4), ("cone_of_cold", 5)),
          charges=10, regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of power", "very rare", "+2 to hit and damage, AC, saving throws and spell attacks, "
          "and a store of great spells", attune=True, classes=("Sorcerer", "Warlock", "Wizard"),
          plus=2, ac=2, saves=2, spell_attack=2, spells=(
              ("magic_missile", 1), ("ray_of_enfeeblement", 1), ("levitate", 2),
              ("cone_of_cold", 5), ("fireball", 5), ("hold_monster", 5), ("lightning_bolt", 5),
              ("wall_of_force", 5), ("globe_of_invulnerability", 6), ("retributive_strike", 1)),
          at=(("fireball", 5), ("lightning_bolt", 5)), charges=20, regains="2d8+4", kind="staff",
          base="quarterstaff"),
    _worn("staff of the magi", "legendary", "+2 to hit and damage and to spell attacks, advantage on "
          "saves against spells, and it swallows a foe's spell aimed at you to feed its charges",
          attune=True, classes=("Sorcerer", "Warlock", "Wizard"), plus=2, spell_attack=2,
          save_advantage=("spells",), absorbs=9, spells=(
              ("arcane_lock", 0), ("detect_magic", 0), ("enlarge", 0), ("light", 0),
              ("mage_hand", 0), ("protection_from_evil", 0), ("flaming_sphere", 2),
              ("invisibility", 2), ("knock", 2), ("web", 2), ("dispel_magic", 3), ("ice_storm", 4),
              ("wall_of_fire", 4), ("passwall", 5), ("telekinesis", 5), ("conjure_elemental", 7),
              ("fireball", 7), ("lightning_bolt", 7), ("plane_shift", 7),
              ("retributive_strike", 1)),
          at=(("fireball", 7), ("lightning_bolt", 7)), charges=50, regains="4d6+2", kind="staff",
          base="quarterstaff"),
    _worn("staff of charming", "rare", "casts Charm Person, Command or Comprehend Languages, and "
          "turns charms aimed at you aside", attune=True,
          classes=("Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard"),
          spells=(("charm_person", 1), ("command", 1), ("comprehend_languages", 1)), charges=10,
          regains="1d8+2", kind="staff", base="quarterstaff"),
    _worn("staff of swarming insects", "rare", "calls a cloud of flies to hide you (1 charge), a "
          "Giant Insect (4) or an Insect Plague (5)", attune=True,
          classes=("Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard"),
          spells=(("fog_cloud", 1), ("giant_insect", 4), ("insect_plague", 5)), charges=10,
          regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of the woodlands", "rare", "+2 to hit and damage and to spell attacks, the voices of "
          "beasts and plants, and it can stand as a tree", attune=True, classes=("Druid",), plus=2,
          spell_attack=2, spells=(
              ("animal_friendship", 1), ("speak_with_animals", 1), ("barkskin", 2),
              ("locate_animals_or_plants", 2), ("pass_without_trace", 2), ("speak_with_plants", 3),
              ("awaken", 5), ("wall_of_thorns", 6)),
          charges=6, regains="1d6", kind="staff", base="quarterstaff"),
    _worn("staff of the python", "uncommon", "thrown down, it becomes a giant constrictor that fights "
          "for you", attune=True, spells=(("staff_serpent", 1),), charges=1, regains="1",
          kind="staff", base="quarterstaff"),
    _worn("staff of striking", "very rare", "+3 to hit and damage, and three charges can go into one "
          "blow for 3d6 force", attune=True, plus=3, spells=(("staff_strike", 3),), charges=10,
          regains="1d6+4", kind="staff", base="quarterstaff"),
    _worn("staff of withering", "rare", "a charge withers what it strikes: 2d10 necrotic, and saves "
          "of Strength and Constitution suffer (DC 15)", attune=True,
          spells=(("withering_blow", 1),), charges=3, regains="1d3", fixed_dc=15, kind="staff",
          base="quarterstaff"),
    _worn("staff of thunder and lightning", "very rare", "+2 to hit and damage, and five kinds of "
          "thunder and lightning, each once a day (DC 17)", attune=True, plus=2, pools=(
              ("staff_bolt", 1), ("staff_thunder", 1), ("thunder_and_lightning", 1),
              ("staff_lightning", 1), ("staff_thunderclap", 1)),
          regains="1", fixed_dc=17, kind="staff", base="quarterstaff"),
    _worn("rod of lordly might", "legendary", "a mace of +3 with a blade of fire, a ladder, a "
          "battering ram and a compass inside, that drains, paralyzes and terrifies once a day each",
          attune=True, plus=3, spells=(("rod_blade", 0),),
          pools=(("drain_life", 1), ("rod_paralysis", 1), ("rod_of_terror", 1)), regains="1",
          fixed_dc=17, kind="rod", base="mace"),
    _worn("rod of rulership", "rare", "once a day, everyone who sees it and fails (DC 15) takes you "
          "for their rightful leader", attune=True, spells=(("command_obedience", 1),), charges=1,
          regains="1", fixed_dc=15, kind="rod"),
    _worn("necklace of prayer beads", "rare", "beads that cast Bless, Cure Wounds (level 2), Greater "
          "Restoration and Shining Smite, each once a day", attune=True,
          classes=("Cleric", "Druid", "Paladin"), pools=(
              ("bless", 2), ("cure_wounds", 2), ("greater_restoration", 1), ("shining_smite", 1)),
          at=(("cure_wounds", 2),), regains="1", quick=True),
    _worn("cube of force", "rare", "press a face: Mage Armor (1 charge), Tiny Hut (3), Private "
          "Sanctum or Resilient Sphere (4), Wall of Force (5)", attune=True, spells=(
              ("mage_armor", 1), ("tiny_hut", 3), ("private_sanctum", 4), ("resilient_sphere", 4),
              ("wall_of_force", 5)), charges=10, regains="1d6", fixed_dc=17),
    _worn("helm of brilliance", "very rare", "half damage from fire, a light that burns the undead, a "
          "burning blade, and gems that hold Fireball, Prismatic Spray, Wall of Fire and Daylight "
          "(DC 18); the gems don't grow back", attune=True, resist=("fire",), undead_light=True,
          spells=(("burning_blade", 0),), pools=(
              ("prismatic_spray", 5), ("wall_of_fire", 11), ("fireball", 16), ("daylight", 22)),
          fixed_dc=18),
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
    Item("hammer of thunderbolts", "weapon", "legendary", "+1 to hit and damage; hurled, it lands "
         "with a thunderclap that stuns everyone near (DC 17). With a giant's belt or ogre's "
         "gauntlets on, your Strength is 4 higher and a natural 20 can kill a giant outright",
         attune=True, base="warhammer", plus=1, spells=(("thunderbolt_throw", 1),), charges=5,
         regains="1d4+1", fixed_dc=17),
    Item("javelin of lightning", "weapon", "uncommon", "once a day it turns to lightning in the air: "
         "4d6 along the line (Dexterity save, DC 13)", base="javelin",
         spells=(("lightning_throw", 1),), charges=1, regains="1", fixed_dc=13),
    Item("mace of terror", "weapon", "rare", "a wave of terror sends foes running (Wisdom save, DC "
         "15)", attune=True, base="mace", spells=(("wave_of_terror", 1),), charges=3, regains="1d3",
         fixed_dc=15),
    Item("scimitar of speed", "weapon", "very rare", "+2 to hit and damage, and one more attack with "
         "it as a bonus action every turn", attune=True, base="scimitar", plus=2,
         spells=(("quick_slash", 0),)),
    Item("oathbow", "weapon", "very rare", "swear an enemy, and until it dies your shots at it have "
         "advantage and deal 3d6 more", attune=True, base="longbow", oath=True),
    Item("trident of fish command", "weapon", "uncommon", "casts Dominate Beast (DC 15) on whatever "
         "swims", attune=True, base="trident", spells=(("dominate_beast", 1),), charges=3,
         regains="1d3", fixed_dc=15),
    # --- Named armour ------------------------------------------------------------------------------
    Item("armor of invulnerability", "armor", "legendary", "half damage from every weapon, and once a "
         "day none at all for ten minutes", attune=True, base="plate armor", half_weapons=True,
         spells=(("metal_shell", 1),), charges=1, regains="1"),
    Item("plate armor of etherealness", "armor", "legendary", "once a day you step out of the world "
         "(Etherealness)", attune=True, base="plate armor", spells=(("etherealness", 1),), charges=1,
         regains="1"),
    Item("arrow-catching shield", "shield", "rare", "+2 AC against arrows, bolts and spells that are "
         "aimed", attune=True, base="shield", ranged_ac=2),
    Item("shield of missile attraction", "shield", "rare", "half damage from arrows and bolts",
         attune=True, base="shield", ranged_half=True,
         curse="every shot fired at a friend beside you finds you instead"),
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
    _story("chime of opening", "rare", "strike it and it casts Knock; ten uses, and then it cracks",
           spells=(("knock", 1),), charges=10),
    _story("hat of disguise", "uncommon", "casts Disguise Self as often as you like", attune=True,
           spells=(("disguise_self", 0),)),
    _story("helm of comprehending languages", "uncommon", "casts Comprehend Languages as often as "
           "you like", spells=(("comprehend_languages", 0),)),
    _story("helm of telepathy", "uncommon", "you speak mind to mind within 30 feet; casts Detect "
           "Thoughts and Suggestion (DC 13), each once a day", attune=True,
           pools=(("detect_thoughts", 1), ("suggestion", 1)), regains="1", fixed_dc=13),
    _story("medallion of thoughts", "uncommon", "casts Detect Thoughts (DC 13)", attune=True,
           spells=(("detect_thoughts", 1),), charges=5, regains="1d4", fixed_dc=13),
    _story("lantern of revealing", "uncommon", "its light shows what is invisible"),
    _story("gem of seeing", "rare", "look through it to see things as they truly are, for ten "
           "minutes", attune=True, spells=(("true_seeing", 1),), charges=3, regains="1d3"),
    _story("wand of secrets", "uncommon", "pulses when a secret door or trap is within 60 feet",
           spells=(("find_traps", 1),), charges=3, regains="1d3", kind="wand"),
    _story("wand of magic detection", "uncommon", "casts Detect Magic",
           spells=(("detect_magic", 1),), charges=3, regains="1d3", kind="wand"),
    _story("ring of jumping", "uncommon", "casts Jump on you as often as you like", attune=True,
           spells=(("jump", 0),), kind="ring"),
    _story("ring of swimming", "uncommon", "you swim as fast as others run", kind="ring"),
    _story("ring of water walking", "uncommon", "you walk on water as if it were stone",
           spells=(("water_walk", 0),), kind="ring"),
    _story("ring of feather falling", "rare", "you drift down safely from any fall", attune=True,
           kind="ring"),
    _story("ring of mind shielding", "uncommon", "no one can read your thoughts or tell if you "
           "lie", attune=True, kind="ring"),
    _worn("ring of invisibility", "legendary", "you turn invisible at will, and stay so while you "
          "fight", attune=True, spells=(("vanish", 0), ("invisibility", 0)), kind="ring"),
    _story("ring of x-ray vision", "rare", "you see through a foot of stone or three of wood; more "
           "than once a day is tiring", attune=True, kind="ring"),
    _story("ring of telekinesis", "very rare", "casts Telekinesis as often as you like", attune=True,
           spells=(("telekinesis", 0),), kind="ring"),
    _worn("ring of animal influence", "rare", "casts Animal Friendship, Speak with Animals, or Fear "
          "on beasts (DC 13)", spells=(("animal_friendship", 1), ("speak_with_animals", 1),
                                       ("beast_fear", 1)),
          charges=3, regains="1d3", fixed_dc=13, kind="ring"),
    _story("ring of three wishes", "legendary", "three wishes, and then it's only a ring",
           spells=(("wish", 1),), charges=3, kind="ring"),
    _worn("ring of the ram", "rare", "a ghostly ram's head charges a foe: 2d10 force for each charge "
          "(+7 to hit)", attune=True, spells=(("rams_head", 1), ("rams_charge", 3)), charges=3,
          regains="1d3", fixed_attack=7, kind="ring"),
    _worn("ring of shooting stars", "very rare", "lights, Faerie Fire, spheres of lightning and "
          "falling stars (DC 15)", attune=True, spells=(
              ("light", 0), ("dancing_lights", 0), ("faerie_fire", 1), ("shooting_star", 1),
              ("ball_lightning", 2), ("lightning_spheres", 2), ("star_shower", 3)),
          charges=6, regains="1d6", fixed_dc=15, kind="ring"),
    _worn("ring of djinni summoning", "legendary", "calls a djinni to your side; it won't come twice "
          "in a day, and if it dies the ring is only a ring", attune=True,
          spells=(("call_djinni", 1),), charges=1, regains="1", kind="ring"),
    _worn("ring of air elemental command", "legendary", "you fly and speak with the air, take half "
          "damage from lightning, and command elementals (DC 18)", attune=True,
          resist=("lightning",), sworn=("elemental",), spells=(
              ("command_elemental", 0), ("spread_wings", 0), ("wind_wall", 1), ("gust_of_wind", 2),
              ("chain_lightning", 3)),
          charges=5, regains="1d4+1", fixed_dc=18, kind="ring"),
    _worn("ring of earth elemental command", "legendary", "you walk through stone, take half damage "
          "from acid, and command elementals (DC 18)", attune=True, resist=("acid",),
          sworn=("elemental",), spells=(
              ("command_elemental", 0), ("stone_shape", 2), ("stoneskin", 3), ("wall_of_stone", 3),
              ("earthquake", 5)),
          charges=5, regains="1d4+1", fixed_dc=18, kind="ring"),
    _worn("ring of fire elemental command", "legendary", "fire can't hurt you, and you command "
          "elementals (DC 18)", attune=True, immune=("fire",), sworn=("elemental",), spells=(
              ("command_elemental", 0), ("burning_hands", 1), ("fireball", 2), ("wall_of_fire", 3),
              ("fire_storm", 4)),
          charges=5, regains="1d4+1", fixed_dc=18, kind="ring"),
    _worn("ring of water elemental command", "legendary", "you breathe and swim in water as in air, "
          "and command elementals (DC 18)", attune=True, sworn=("elemental",), spells=(
              ("command_elemental", 0), ("create_or_destroy_water", 1), ("ice_storm", 2),
              ("water_walk", 2), ("wall_of_ice", 3), ("tsunami", 5)),
          charges=5, regains="1d4+1", fixed_dc=18, kind="ring"),
    _story("boots of levitation", "rare", "casts Levitate on you as often as you like", attune=True,
           spells=(("levitate", 0),)),
    _worn("winged boots", "uncommon", "they fly, an hour for each charge", attune=True,
          spells=(("spread_wings", 1), ("fly", 1)), charges=4, regains="1d4"),
    _worn("wings of flying", "rare", "a cloak that becomes a pair of wings for an hour", attune=True,
          spells=(("spread_wings", 1), ("fly", 1)), charges=1, regains="1"),
    _story("broom of flying", "uncommon", "carries you through the air as fast as a horse",
           attune=True),
    _story("carpet of flying", "very rare", "carries you and your friends through the air"),
    _story("cloak of the manta ray", "uncommon", "you breathe water and swim like a fish"),
    _worn("necklace of adaptation", "uncommon", "you breathe in any air, and have advantage on saves "
          "against poison", attune=True, save_advantage=("poison",)),
    _story("dust of disappearance", "uncommon", "a pinch thrown in the air hides everyone near "
           "you for a few minutes"),
    _story("folding boat", "rare", "a box that unfolds into a rowing boat or a small ship"),
    _story("crystal ball", "very rare", "shows you someone far away (Scrying, DC 17)", attune=True,
           spells=(("scrying", 0),), fixed_dc=17),
    _story("crystal ball of mind reading", "legendary", "casts Scrying (DC 17), and Detect Thoughts on "
           "whoever it shows you", attune=True, spells=(("scrying", 0), ("detect_thoughts", 0)),
           fixed_dc=17),
    _story("crystal ball of telepathy", "legendary", "casts Scrying (DC 17), lets you speak to whoever "
           "it shows, and once a day puts a Suggestion in their head", attune=True,
           spells=(("scrying", 0),), pools=(("suggestion", 1),), regains="1", fixed_dc=17),
    _story("crystal ball of true seeing", "legendary", "casts Scrying (DC 17), and shows you things as "
           "they truly are", attune=True, spells=(("scrying", 0), ("true_seeing", 0)), fixed_dc=17),
    _story("eversmoking bottle", "uncommon", "pours out thick smoke that hides everything"),
    _worn("pipes of haunting", "uncommon", "music that frightens everyone you mean it for (Wisdom "
          "save, DC 15)", spells=(("haunting_tune", 1),), charges=3, regains="1d3", fixed_dc=15),
    # --- Thrown, blown, broken and thrown down ------------------------------------------------
    _worn("horn of blasting", "rare", "5d8 thunder to everyone in front of you (Constitution save, DC "
          "15); one time in five it bursts in your hands for 10d6", spells=(("horn_blast", 0),),
          fixed_dc=15),
    _worn("bead of force", "rare", "bursts for 5d4 force, and shuts whoever fails (Dexterity, DC 15) "
          "in a sphere", spells=(("force_bead", 1),), charges=1, fixed_dc=15),
    _worn("iron bands", "rare", "a ball of iron that opens into bands and holds one foe (DC 20 to "
          "break)", spells=(("iron_bands", 1),), charges=1, regains="1", fixed_dc=20, aims=True),
    _worn("rope of entanglement", "rare", "thirty feet of rope that ties up a foe on command (DC 15)",
          spells=(("entangling_rope", 0),), fixed_dc=15),
    _worn("gem of brightness", "uncommon", "a lamp, a blinding beam (1 charge) and a blinding flare "
          "(5), DC 15; its fifty charges don't come back",
          spells=(("light", 0), ("blinding_beam", 1), ("blinding_flare", 5)), charges=50,
          fixed_dc=15),
    _worn("robe of scintillating colors", "very rare", "dazzles everyone who looks (Wisdom save, DC "
          "15) and spoils their aim", attune=True, spells=(("scintillation", 1),), charges=3,
          regains="1d3", fixed_dc=15),
    _worn("dust of dryness", "uncommon", "a pinch drinks a pool dry, and does 10d6 to a creature made "
          "of water (DC 13)", spells=(("drying_dust", 1),), charges=8, fixed_dc=13),
    _worn("dust of sneezing and choking", "uncommon", "looks like dust of disappearance. It isn't: "
          "everyone near chokes and sneezes, you too (Constitution save, DC 15)",
          spells=(("choking_dust", 1),), charges=1, fixed_dc=15),
    _worn("wind fan", "uncommon", "casts Gust of Wind (DC 13) once a day",
          spells=(("gust_of_wind", 1),), charges=1, regains="1", fixed_dc=13),
    _worn("talisman of pure good", "legendary", "+2 to spell attacks; opens a burning rift under a "
          "foe (Dexterity save, DC 20): it falls in and is gone", attune=True,
          classes=("Cleric", "Paladin"), spell_attack=2, spells=(("pure_rebuke", 1),), charges=7,
          fixed_dc=20),
    _worn("talisman of ultimate evil", "legendary", "+2 to spell attacks; opens a burning rift under "
          "a foe (Dexterity save, DC 20): it falls in and is gone. It burns whoever picks it up",
          attune=True, spell_attack=2, spells=(("ultimate_end", 1),), charges=6, fixed_dc=20),
    _worn("iron flask", "legendary", "traps a creature from another plane (Wisdom save, DC 17); let "
          "out, it serves you for an hour",
          spells=(("flask_trap", 0), ("flask_release", 0)), fixed_dc=17),
    _worn("cape of the mountebank", "rare", "casts Dimension Door once a day, in a puff of "
          "brimstone", spells=(("dimension_door", 1), ("misty_step", 1)), charges=1, regains="1"),
    # --- Whoever comes when they're called ----------------------------------------------------
    _worn("bowl of commanding water elementals", "rare", "calls a water elemental to serve you, once "
          "a day", spells=(("call_water", 1),), charges=1, regains="1"),
    _worn("brazier of commanding fire elementals", "rare", "calls a fire elemental to serve you, once "
          "a day", spells=(("call_fire", 1),), charges=1, regains="1"),
    _worn("censer of controlling air elementals", "rare", "calls an air elemental to serve you, once "
          "a day", spells=(("call_air", 1),), charges=1, regains="1"),
    _worn("stone of controlling earth elementals", "rare", "calls an earth elemental to serve you, "
          "once a day", spells=(("call_earth", 1),), charges=1, regains="1"),
    _worn("elemental gem of air", "uncommon", "a blue sapphire: break it, and an air elemental fights "
          "for you", spells=(("call_air", 1),), charges=1),
    _worn("elemental gem of earth", "uncommon", "a yellow diamond: break it, and an earth elemental "
          "fights for you", spells=(("call_earth", 1),), charges=1),
    _worn("elemental gem of fire", "uncommon", "a red corundum: break it, and a fire elemental fights "
          "for you", spells=(("call_fire", 1),), charges=1),
    _worn("elemental gem of water", "uncommon", "an emerald: break it, and a water elemental fights "
          "for you", spells=(("call_water", 1),), charges=1),
    _worn("efreeti bottle", "very rare", "an efreeti lives in it. It may serve you, grant a wish, or "
          "attack you", spells=(("call_efreeti", 1),), charges=1, regains="1"),
    *(_worn(f"{metal} horn of valhalla", rarity, f"{count} warriors out of legend answer it and fight "
            "for you; then it's silent for a week", spells=(("valhalla", 1),),
            at=(("valhalla", count),), charges=1, regains="1", nights=7)
      for metal, count, rarity in _HORNS),
    *(_worn(f"{colour} bag of tricks", "uncommon", "a small fuzzy thing, thrown, lands as a beast that "
            "fights for you; three a day", spells=(("fuzzy_beast", 1),), charges=3, regains="3")
      for colour in ("gray", "rust", "tan")),
    *(_worn(name, rarity, note, spells=((power, 1),), charges=1, regains="1", nights=nights)
      for name, rarity, note, power, nights in _FIGURINES),
    _story("silver raven figurine", "uncommon", "becomes a raven that carries messages (Animal "
           "Messenger); once every two days", spells=(("animal_messenger", 1),), charges=1,
           regains="1", nights=2),
    _worn("pipes of the sewers", "uncommon", "rats leave you be, and each charge calls a swarm of them "
          "to your side", attune=True, spells=(("rat_swarm", 1),), charges=3, regains="1d3"),
    # --- Doors, books, and things to open between fights --------------------------------------
    _story("amulet of the planes", "very rare", "casts Plane Shift, if you can master it "
           "(Intelligence check, DC 15); if not, it takes you somewhere", attune=True,
           spells=(("plane_shift", 0),)),
    _story("amulet of proof against detection and location", "uncommon", "no divination finds you, and "
           "no crystal ball shows you", attune=True),
    _story("cubic gate", "legendary", "each side is a door to another plane: Gate or Plane Shift",
           spells=(("gate", 1), ("plane_shift", 1)), charges=3, regains="1d3"),
    _story("well of many worlds", "legendary", "a black cloth that unfolds into a door to another "
           "world, never the same one twice"),
    _story("helm of teleportation", "rare", "casts Teleport", attune=True, spells=(("teleport", 1),),
           charges=3, regains="1d3"),
    _story("eyes of charming", "uncommon", "casts Charm Person (DC 13)", attune=True,
           spells=(("charm_person", 1),), charges=3, regains="3", fixed_dc=13),
    _story("instant fortress", "rare", "a tiny tower that grows to thirty feet of adamantine on a "
           "word: a long rest inside is safe", attune=True),
    _story("rod of security", "very rare", "carries everyone to a garden, a palace or whatever you "
           "like, for up to 200 days between you; then ten days before it works again"),
    _worn("candle of invocation", "very rare", "four hours of candlelight in which you have advantage "
          "on everything; or cast Gate from it, once", attune=True,
          spells=(("candlelight", 1), ("gate", 4)), charges=4),
    _story("deck of illusions", "uncommon", "thrown down, each card is a creature that looks alive and "
           "can harm nobody"),
    _worn("mysterious deck", "legendary", "draw a card, and your life changes. Not always for the "
          "better", story=True, use="Draw a card"),
    _worn("bag of beans", "rare", "plant one and see what comes up; or throw a handful, which bursts "
          "for 5d4 (Dexterity save, DC 15)", spells=(("bean_blast", 1),), charges=8, fixed_dc=15,
          use="Plant a bean"),
    _worn("robe of useful items", "uncommon", "covered in patches, and each one, torn off, is the "
          "thing it shows", charges=22, story=True, use="Tear off a patch"),
    _worn("rainbow egg", "rare", "eat it, and the weakest part of you is stronger for good, or it "
          "explodes inside you (Constitution save, DC 20)", story=True, use="Eat it"),
    _worn("manual of golems", "very rare", "how to build a golem that serves you for good, for a "
          "caster with two level 5 slots, a great deal of gold, and weeks of work", kind="book",
          story=True, use="Build the golem"),
    _story("mirror of life trapping", "very rare", "whoever sees themselves in it is trapped behind "
           "the glass, twelve at a time (Charisma save, DC 15)"),
    _story("marvelous pigments", "very rare", "what you paint with them becomes real, as long as it's "
           "worth no more than 25 gp"),
    _story("dimensional shackles", "rare", "whoever wears them can't teleport or leave this world"),
    _story("efficient quiver", "uncommon", "holds sixty arrows, eighteen javelins and six bows, and "
           "never weighs more than two pounds"),
    _story("bag of devouring", "very rare", "looks like a bag of holding. It's a mouth: whatever is "
           "alive in it is eaten, and the rest is gone by morning"),
    _story("sovereign glue", "legendary", "an ounce joins two things for good"),
    _story("universal solvent", "legendary", "an ounce undoes any glue, even sovereign glue"),
    _story("horseshoes of speed", "rare", "a horse shod with them is 30 feet a turn faster"),
    _story("horseshoes of a zephyr", "very rare", "a horse shod with them runs over water and leaves "
           "no tracks"),
    _story("apparatus of the crab", "legendary", "an iron barrel that unfolds into a lobster with "
           "room for two, that walks and swims under water"),
    _story("sphere of annihilation", "legendary", "a hole in the world that eats whatever touches it, "
           "for whoever can steer it (Intelligence check, DC 25)"),
    _story("talisman of the sphere", "legendary", "advantage on steering a sphere of annihilation, and "
           "it goes further", attune=True),
    _worn("dragon orb", "artifact", "a dragon's will in a crystal globe. It calls dragons, heals like "
          "nothing else, and shows you what is far off, if you can master it", attune=True, spells=(
              ("detect_magic", 0), ("daylight", 1), ("death_ward", 2), ("scrying", 3),
              ("cure_wounds", 4)), at=(("cure_wounds", 9),), charges=7, regains="1d4+3",
          fixed_dc=18),
    *(_worn(f"{kind} feather token", rarity, note, story=True) for kind, rarity, note in _TOKENS),
    _worn("whip feather token", "rare", "becomes a whip that fights by itself (+9 to hit)",
          spells=(("feather_whip", 1),), charges=1, fixed_attack=9),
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
    _potion("oil of slipperiness", "uncommon", "nothing can hold, paralyze or restrain you for eight "
            "hours", free_action=True),
    _potion("oil of etherealness", "rare", "you step out of the world for an hour (Etherealness)",
            story=True),
    _potion("potion of clairvoyance", "rare", "you see and hear a place you know, far away", story=True),
    _potion("philter of love", "uncommon", "whoever drinks it is charmed by the next creature they "
            "see, for an hour", story=True),
    _potion("potion of poison", "uncommon", "looks and smells like a healing potion, and does 4d6 "
            "poison to whoever drinks it (Constitution save, DC 13, or poisoned for an hour)"),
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

HARMFUL = frozenset({"potion of poison"})

# Supernatural gifts (2024 Dungeon Master's Guide): nothing that can be held, sold or lost. A charm is used up, a
# blessing stays.
GIFTS: tuple[Item, ...] = (
    Item("charm of vitality", "gift", "rare", "once, all exhaustion and poison leave you, and every wound closes", use="Call on it"),
    Item("charm of heroism", "gift", "rare", "once, 10 temporary HP, and you fight as if blessed for an hour", use="Call on it"),
    Item("charm of darkvision", "gift", "uncommon", "you see in the dark", dark_sight=True),
    Item("charm of restoration", "gift", "rare", "Lesser Restoration, three times", spells=(("lesser_restoration", 1),), charges=3),
    Item("charm of animal conjuring", "gift", "rare", "Conjure Animals, three times", spells=(("conjure_animals", 1),),
         at=(("conjure_animals", 3),), charges=3, fixed_dc=13, fixed_attack=5),
    Item("charm of feather falling", "gift", "uncommon", "you drift down safely from any fall", story=True),
    Item("blessing of health", "gift", "very rare", "+2 Constitution", raises=(("constitution", 2),)),
    Item("blessing of understanding", "gift", "very rare", "+2 Wisdom", raises=(("wisdom", 2),)),
    Item("blessing of protection", "gift", "very rare", "+1 to AC and saving throws", ac=1, saves=1),
    Item("blessing of magic resistance", "gift", "very rare", "advantage on saving throws against spells", save_advantage=("spells",)),
    Item("blessing of wound closure", "gift", "very rare", "you steady yourself when you're dying, and Hit Dice heal twice as much", steadies=True),
    Item("blessing of valhalla", "gift", "very rare", "warriors out of legend answer when you call, once a week", spells=(("valhalla", 1),),
         at=(("valhalla", 3),), charges=1, regains="1", nights=7),
)  # fmt: skip
BY_NAME: dict[str, Item] = {item.name: item for item in (*_ITEMS, *POTIONS, *GIFTS)}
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
    "deck of many things": "mysterious deck",
    "orb of dragonkind": "dragon orb",
    "orb of dragons": "dragon orb",
    "iron bands of bilarro": "iron bands",
    "horn of valhalla": "silver horn of valhalla",
    "bag of tricks": "gray bag of tricks",
    "bowl of commanding water elemental": "bowl of commanding water elementals",
    "beads of force": "bead of force",
    "potion of resistance": "potion of fire resistance",
    "philtre of love": "philter of love",
    "elemental gem": "elemental gem of fire",
    "ring of elemental command": "ring of fire elemental command",
    "golden lion figurine": "golden lions figurines",
    "goat of travail figurine": "ivory goat figurine",
    "goat of terror figurine": "ivory goat figurine",
    "berserker axe": "berserker battleaxe",
    "sword of wounding": "longsword of wounding",
    "sword of sharpness": "longsword of sharpness",
    "sword of life stealing": "longsword of life stealing",
    "weapon of warning": "longsword of warning",
    "demon armor": "demon plate armor",
    "wand of polymorphing": "wand of polymorph",
    "boots of flying": "winged boots",
    "cloak of flying": "wings of flying",
    "ring of djinn summoning": "ring of djinni summoning",
    "helm of teleport": "helm of teleportation",
    "ring of wishes": "ring of three wishes",
    "gloves of missile catching": "gloves of missile snaring",
}
# What storytellers call things the treasury has under another name.
_LIKE = (
    (r"(?:amulet|necklace|pendant|brooch|talisman|medallion|charm|locket|bracelet|circlet|sigil) of "
     r"(?:protection|warding|shielding|defen[cs]e|the shield)", "ring of protection"),
    (r"(?:cloak|cape|mantle) of (?:warding|shielding|defen[cs]e)", "cloak of protection"),
    (r"(?:cloak|cape|mantle|hood) of (?:the )?(?:shadows?|stealth|night|concealment)", "cloak of elvenkind"),
    (r"boots of (?:stealth|silence|silent steps?|the cat|sneaking|shadows?)", "boots of elvenkind"),
    (r"(?:ring|amulet|charm|coin|pendant|talisman|necklace) of (?:good )?(?:luck|fortune)", "stone of good luck"),
    (r"(?:amulet|pendant|necklace|ring) of (?:vitality|constitution|fortitude|endurance)", "amulet of health"),
    (r"(?:gauntlets|gloves|bracers|belt|ring|amulet) of (?:might|strength|the ogre)",
     "gauntlets of ogre power"),
    (r"(?:goggles|lenses|spectacles|glasses|mask) of (?:darkvision|night ?vision|the owl)", "goggles of night"),
    (r"(?:headband|circlet|crown|diadem) of (?:intelligence|wisdom|the mind|genius)", "headband of intellect"),
    (r"(?:boots|shoes|sandals) of (?:swiftness|haste|fleetness|the wind|quickness)", "boots of speed"),
    (r"(?:bag|satchel|pouch|sack|backpack) of (?:endless )?(?:holding|storage|space|carrying)", "bag of holding"),
    (r"(?:necklace|pendant|amulet) of (?:fire|flames?)", "necklace of fireballs"),
    (r"(?:ring|amulet|cloak) of (?:unseen|the unseen|vanishing)", "ring of invisibility"),
    (r"(?:eyes|monocle|lens) of the (?:eagle|hawk)", "eyes of the eagle"),
)  # fmt: skip
_GEMS = {
    "blue sapphire": "air",
    "yellow diamond": "earth",
    "red corundum": "fire",
    "emerald": "water",
}
# "Figurine of Wondrous Power (Onyx Dog)", "Quaal's Feather Token, Whip", "Bag of Tricks (tan)".
_KIND_OF = (
    (re.compile(r"^elemental gem ?(?:\(|of |, ?)?(?P<kind>[a-z ]+?)\)?$"), "elemental gem of {}"),
    (re.compile(r"^figurines? of wondrous power(?: ?\(|, | of (?:an? |the )?| - |: )(?P<kind>[a-z ]+?)\)?$"),
     "{} figurine"),
    (re.compile(r"^feather token(?: ?\(|, | of (?:an? |the )?| - |: )(?P<kind>[a-z ]+?)\)?$"), "{} feather token"),
    (re.compile(r"^bag of tricks(?: ?\(|, | - )(?P<kind>[a-z]+)\)?$"), "{} bag of tricks"),
    (re.compile(r"^horn of valhalla(?: ?\(|, | - )(?P<kind>[a-z]+)\)?$"), "{} horn of valhalla"),
    (re.compile(r"^ring of elemental command(?: ?\(|, | - )(?P<kind>[a-z]+)\)?$"), "ring of {} elemental command"),
    (re.compile(r"^crystal ball(?: ?\(|, | - )(?P<kind>[a-z ]+?)\)?$"), "crystal ball of {}"),
    (re.compile(r"^ioun stone(?: ?\(|, | - )(?P<kind>[a-z ]+?)\)?$"), "ioun stone of {}"),
)  # fmt: skip
_MAKER = re.compile(r"^(?:the )?[a-z]+['’]s (?P<rest>.+)$")


def _canonical(name: str) -> str:
    """The treasury's own name for an item called something else: by its kind in brackets, or after
    the wizard who made the first one."""
    name = _ALIASES.get(name, name)
    if name in BY_NAME:
        return name
    for pattern, made in _KIND_OF:
        if found := pattern.match(name):
            kind = found["kind"].strip()
            full = made.format(_GEMS.get(kind, kind))
            for one in (
                full,
                f"{full}s",
                _ALIASES.get(full, full),
                full.replace("lions figurine", "lions figurines"),
            ):
                if one in BY_NAME:
                    return one
    if found := _MAKER.match(name):
        inner = _canonical(found["rest"])
        if inner in BY_NAME:
            return inner
    for words, one in _LIKE:
        if one in BY_NAME and re.fullmatch(words, name):
            return one
    return name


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
    "of warning": (
        "uncommon",
        "wakes you when danger comes, and the whole party rolls initiative twice and keeps the better",
        {"attune": True, "warns": True},
    ),
    "berserker": (
        "rare",
        "+1 to hit and damage, and one more hit point for every level you have",
        {
            "attune": True, "plus": 1, "more_hp": 1,
            "curse": "whenever a foe hurts you, a Wisdom save (DC 15) or you go berserk and strike at "
            "whoever is nearest; you won't part with it, and fight worse with anything else",
        },
    ),
    "dancing": (
        "very rare",
        "tossed in the air, it fights by itself for four attacks",
        {"attune": True, "spells": (("dancing_blade", 0),)},
    ),
    "defender": (
        "legendary",
        "+3 to hit and damage, or to your AC instead, as you choose",
        {"attune": True, "plus": 3, "spells": (("guarding_stance", 0),)},
    ),
    "nine lives stealer": (
        "very rare",
        "+2 to hit and damage, and a natural 20 can take the life of anything with fewer than 100 HP "
        "(Constitution save, DC 15)",
        {"attune": True, "plus": 2, "slays": True, "charges": 5},
    ),
    "luck blade": (
        "legendary",
        "+1 to hit and damage and to saving throws, a second chance at one roll a day, and a wish or two",
        {"attune": True, "plus": 1, "saves": 1, "luck": True, "pools": (("wish", 2),)},
    ),
}  # fmt: skip
_PLUS_RARITY = {
    "weapon": ("", "uncommon", "rare", "very rare"),
    "shield": ("", "uncommon", "rare", "very rare"),
    "armor": ("", "rare", "very rare", "legendary"),
}
_LEAD = re.compile(
    r"^(?:\+(?P<plus>[1-3])\s+|(?P<silver>silver(?:ed)?)\s+|(?P<metal>adamantine|mithral)\s+"
    r"|(?P<magic>flame tongue|frost brand|dragon slayer|giant slayer|vicious|vorpal|berserker|dancing"
    r"|defender|nine lives stealer|luck blade)(?:\s+|$))"
)
_TAIL = re.compile(r"\s+(?P<magic>of (?:sharpness|life stealing|wounding|warning))$")
_DEMON = re.compile(r"^demon (?P<what>.+)$")
_VULNERABLE = re.compile(r"^(?P<what>.+) of vulnerability$")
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


_CALLED = re.compile(r"^(?P<what>.+?) called (?P<own>[a-z].*)$")  # spirits.py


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
    if called := _CALLED.match(name):
        return base_name(called["what"])
    name = _canonical(name)
    known = BY_NAME.get(name)
    if known and known.base:
        return known.base
    if cursed := _DEMON.match(name) or _VULNERABLE.match(name):
        inner = {"armor": "plate armor", "armour": "plate armor"}.get(
            cursed["what"], cursed["what"]
        )
        if inner in _armor_bases():
            return inner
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
            elif key in {"hit", "resist", "spells", "pools"}:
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
    """The magic item this name stands for, or None for ordinary gear. Weapons and armour keep the
    name they go by in the pack; the rest answer to the treasury's."""
    asked = " ".join(name.casefold().split())
    if called := _CALLED.match(asked):
        inner = identify(called["what"])
        return inner and replace(
            inner, name=asked, note=f"{inner.note}; it has a mind of its own (see the Journal)"
        )
    name = _canonical(asked)
    item = _identify(name)
    if item is not None and name != asked and item.kind in {"weapon", "armor", "shield"}:
        return replace(item, name=asked)
    return item


def _identify(name: str) -> Item | None:
    if name in BY_NAME:
        return BY_NAME[name]
    if _DEMON.match(name) and base_name(name) in _armor_bases():
        return Item(name, "armor", "very rare", "+1 AC, and claws of iron", attune=True, plus=1,
                    base=base_name(name), curse="you can't take it off, and demons strike true at "
                    "you: you have disadvantage against them")  # fmt: skip
    if _VULNERABLE.match(name) and base_name(name) in _armor_bases():
        return Item(name, "armor", "rare", "half damage from one kind of weapon", attune=True,
                    base=base_name(name), brittle=True, curse="the other two kinds of weapon hurt "
                    "you twice as much, with the armour on or off")  # fmt: skip
    from dndllm26.game.ammunition import missile

    if shot := missile(name):
        _what, plus, kind = shot
        if kind:
            return Item(name, "ammunition", "very rare", f"6d10 force to {kind} foes it hits "
                        "(Constitution save for half, DC 17)")  # fmt: skip
        return Item(name, "ammunition", _PLUS_RARITY["weapon"][plus],
                    f"+{plus} to hit and damage; the magic goes with a hit")  # fmt: skip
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


def pack_name(character: Character, name: str) -> str:
    """What the pack calls the thing asked for: the hero card says "mysterious deck", the pack "deck of
    many things". '' if it isn't there."""
    wanted = " ".join(name.casefold().split())
    names = [entry for entry, _count in carried(character)]
    if wanted in names:
        return wanted
    return next((entry for entry in names if (item := identify(entry)) and item.name == wanted), "")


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


def aloft_now(character: Character) -> str:
    """The name of a sword tossed up to dance, while it dances; or ''."""
    if '"dancing_blade"' not in (character.resources_json or ""):
        return ""
    standing = json.loads(character.resources_json or "{}").get("standing") or {}
    if "dancing_blade" not in standing:
        return ""
    return next(
        (name for name, _count in carried(character)
         if (item := identify(name)) and ("dancing_blade", 0) in item.spells),
        "",
    )  # fmt: skip


def weapon_in_hand(character: Character) -> Item | None:
    """The magic on the weapon the hero fights with, if it has any and it answers to them."""
    from dndllm26.game.attunement import attuned
    from dndllm26.game.weapons import WEAPON_DICE, holds_blade

    if holds_blade(character):
        return None
    up = aloft_now(character)
    for name, _count in carried(character):
        if base_name(name) in WEAPON_DICE and name != up:
            item = identify(name)
            if item is None:
                return None
            if item.attune and name not in attuned(character):
                # Not attuned: only the plain +N on it counts, not the magic.
                return replace(item, hit=(), bane=None, nat20=None, beheads=False, plus=0,
                               resist=(), save_advantage=(), spells=(), pools=(), oath=False,
                               slays=False)  # fmt: skip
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
    if item.kind == "gift":
        return 0  # nobody can buy it off you
    worth = VALUE_GP[item.rarity]
    if item.kind == "ammunition":  # ten are worth a potion
        return worth // 20 if item.plus or name.startswith("+") else worth // 2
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
    if item.charges and (item.spells or item.kind == "wand"):
        text += f". {item.charges} charge{'s' if item.charges != 1 else ''}"
        if item.regains:
            text += (
                ", back with a long rest" if item.regains == "1" else f", {item.regains} back a day"
            )
    return text + "."

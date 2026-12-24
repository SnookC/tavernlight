"""The spells, by the 2024 rules (the wording is our own). One line of data each.

This module only says what each spell is. spell_lists.py says who has which prepared,
spell_effects.py makes them happen in a fight, and spell_states.py says what each lasting state
does. It imports nothing from the game, so everything else can use it.
"""

from __future__ import annotations

from dataclasses import dataclass

CLASS_LETTERS = {
    "Bard": "B", "Cleric": "C", "Druid": "D", "Paladin": "P", "Ranger": "R", "Sorcerer": "S",
    "Warlock": "K", "Wizard": "W",
}  # fmt: skip
PEOPLE_ONLY = "people"
ANY_ELEMENT = ("acid", "cold", "fire", "lightning", "poison", "thunder")


@dataclass(frozen=True)
class Spell:
    name: str
    level: int  # 0 for a cantrip
    classes: str  # letters from CLASS_LETTERS
    does: str  # attack, save, bolt, heal, vigor (temporary HP), ward, smite, word, summon
    text: str  # what it does, for the player
    dice: str = ""
    types: tuple[str, ...] = ()
    choose: bool = False  # the caster picks one of the types
    save: str = ""  # the ability a foe saves with
    half: bool = True  # a made save halves the damage (else there is none)
    state: str = ""  # the condition it lays on whoever it takes hold of
    lasts: str = ""  # "turn": to the end of the next turn; "save": saves again each turn;
    # "tear": it can spend its turn tearing free;
    # "" with focus: as long as it's held; "" without: until the fight ends
    focus: bool = False  # concentration
    bonus: bool = False  # a bonus action
    reaction: bool = False  # cast by itself when it helps
    far: bool = True  # reaches the back lane
    catches: int = 1  # how many it can take in
    rays: int = 1  # separate attack rolls
    up: str = ""  # more dice for each slot level above its own
    more: int = 0  # more targets or rays for each slot level above its own
    mod: bool = False  # add the caster's ability modifier
    again: str = ""  # "action" or "bonus": it strikes again on later turns
    again_dice: str = ""
    field: str = ""  # "aura": burns foes in the front lane each turn; "lingers": once more
    prick: str = ""  # damage each turn while the state lasts
    only: str = ""  # who it works on: people, living, armed or caster
    who: str = "self"  # wards: self, ally or party


def _s(*args, **more) -> Spell:
    return Spell(*args, **more)


DEX, CON, WIS, INT, CHA, STR = (
    "dexterity", "constitution", "wisdom", "intelligence", "charisma", "strength",
)  # fmt: skip
FIRE, COLD, ACID, THUNDER, FORCE = ("fire",), ("cold",), ("acid",), ("thunder",), ("force",)
SHOCK, POISON, HOLY, ROT, MIND = (
    ("lightning",), ("poison",), ("radiant",), ("necrotic",), ("psychic",),
)  # fmt: skip
PIERCE, SLASH, BLUNT = ("piercing",), ("slashing",), ("bludgeoning",)

SPELLS: dict[str, Spell] = {
    # --- Cantrips -----------------------------------------------------------------------------
    "acid_splash": _s("Acid Splash", 0, "SW", "save", "A bubble of acid bursts over two foes.",
                      "1d6", ACID, save=DEX, half=False, catches=2),
    "blade_ward": _s("Blade Ward", 0, "BSKW", "ward", "Foes take 1d4 off their attack rolls "
                     "against you.", state="warded", focus=True),
    "chill_touch": _s("Chill Touch", 0, "SKW", "attack", "A grave-cold hand: the foe can't be "
                      "healed until your next turn ends.", "1d10", ROT, state="blighted",
                      lasts="turn", far=False),
    "eldritch_blast": _s("Eldritch Blast", 0, "K", "attack", "A beam of force; more beams, each "
                         "with its own roll, from levels 5, 11 and 17.", "1d10", FORCE),
    "fire_bolt": _s("Fire Bolt", 0, "SW", "attack", "A streak of fire.", "1d10", FIRE),
    "mind_sliver": _s("Mind Sliver", 0, "SKW", "save", "A spike of pain; the foe takes 1d4 off "
                      "its next save.", "1d6", MIND, save=INT, half=False, state="rattled"),
    "poison_spray": _s("Poison Spray", 0, "DSKW", "attack", "A puff of toxic mist.", "1d12",
                       POISON),
    "produce_flame": _s("Produce Flame", 0, "D", "attack", "A flame flung from your palm.", "1d8",
                        FIRE),
    "ray_of_frost": _s("Ray of Frost", 0, "SW", "attack", "A beam of cold that hobbles the foe.",
                       "1d8", COLD, state="slowed"),
    "sacred_flame": _s("Sacred Flame", 0, "C", "save", "Light falls on a foe; armour is no help.",
                       "1d8", HOLY, save=DEX, half=False),
    "shocking_grasp": _s("Shocking Grasp", 0, "SW", "attack", "A jolt by touch: the foe can't "
                         "take a parting swing until its next turn.", "1d8", SHOCK,
                         state="jolted", lasts="turn", far=False),
    "sorcerous_burst": _s("Sorcerous Burst", 0, "S", "attack", "Raw magic of the kind that suits "
                          "the foe worst, once you know it.", "1d8", ANY_ELEMENT, choose=True),
    "starry_wisp": _s("Starry Wisp", 0, "BD", "attack", "A mote of starlight.", "1d8", HOLY),
    "thorn_whip": _s("Thorn Whip", 0, "D", "attack", "A vine that drags the foe into the front "
                     "lane.", "1d6", PIERCE, state="pulled"),
    "thunderclap": _s("Thunderclap", 0, "BDSKW", "save", "A burst of sound all around you.",
                      "1d6", THUNDER, save=CON, half=False, catches=2, far=False),
    "toll_the_dead": _s("Toll the Dead", 0, "CKW", "save", "A dolorous bell: d12s instead if the "
                        "foe is already hurt.", "1d8", ROT, save=WIS, half=False),
    "vicious_mockery": _s("Vicious Mockery", 0, "B", "save", "An insult that hurts, and spoils "
                          "the foe's next attack.", "1d6", MIND, save=WIS, half=False,
                          state="hindered", lasts="turn"),
    "word_of_radiance": _s("Word of Radiance", 0, "C", "save", "Holy light burns the foes beside "
                           "you.", "1d6", HOLY, save=CON, half=False, catches=2, far=False),
    # --- 1st level ----------------------------------------------------------------------------
    "armor_of_agathys": _s("Armor of Agathys", 1, "K", "vigor", "Frost gives you 5 temporary HP "
                           "for each slot level, and as much cold damage to whoever hits you up "
                           "close while it lasts.", "=5", state="frost_armor", bonus=True, up="=5"),
    "arms_of_hadar": _s("Arms of Hadar", 1, "K", "save", "Dark tendrils batter the foes near you.",
                        "2d6", ROT, save=STR, catches=2, up="1d6", far=False),
    "bane": _s("Bane", 1, "BCK", "save", "Up to three foes take 1d4 off attacks and saves.",
               save=CHA, state="baned", focus=True, catches=3, more=1),
    "bless": _s("Bless", 1, "CP", "ward", "Up to three friends add 1d4 to attacks and saves.",
                state="blessed", focus=True, catches=3, more=1, who="party"),
    "burning_hands": _s("Burning Hands", 1, "SW", "save", "A sheet of flame from your fingers.",
                        "3d6", FIRE, save=DEX, catches=2, up="1d6", far=False),
    "chromatic_orb": _s("Chromatic Orb", 1, "SW", "attack", "An orb of whichever element suits "
                        "the foe worst, once you know it.", "3d8", ANY_ELEMENT, choose=True,
                        up="1d8"),
    "color_spray": _s("Color Spray", 1, "BSW", "save", "Dazzling colours blind the foes near you "
                      "for a turn.", save=CON, state="blinded", lasts="turn", catches=2,
                      far=False),
    "command": _s("Command", 1, "BCKP", "save", "One word: Grovel. The foe drops prone and loses "
                  "its turn.", save=WIS, state="commanded", lasts="turn", more=1),
    "compelled_duel": _s("Compelled Duel", 1, "P", "save", "The foe must fight you: it has "
                         "disadvantage against anyone else.", save=WIS, state="challenged",
                         focus=True, bonus=True),
    "cure_wounds": _s("Cure Wounds", 1, "BCDPR", "heal", "A healing touch.", "2d8", mod=True,
                      up="2d8", who="ally"),
    "dissonant_whispers": _s("Dissonant Whispers", 1, "B", "save", "A tune only one foe hears: it "
                             "reels away to the back lane.", "3d6", MIND, save=WIS, state="driven",
                             up="1d6"),
    "divine_favor": _s("Divine Favor", 1, "P", "ward", "Your weapon hits deal 1d4 radiant more.",
                       state="favored", bonus=True),
    "divine_smite": _s("Divine Smite", 1, "P", "smite", "A weapon attack that burns with holy "
                       "light: a die more against fiends and the undead. The slot is spent only "
                       "on a hit.", "2d8", HOLY, up="1d8"),
    "ensnaring_strike": _s("Ensnaring Strike", 1, "R", "smite", "Your weapon hit sprouts thorny "
                           "vines that hold the foe and prick it for 1d6 each turn.", "", PIERCE,
                           save=STR, state="restrained", lasts="tear", focus=True, prick="1d6"),
    "entangle": _s("Entangle", 1, "DR", "save", "Grasping weeds hold up to four foes.", save=STR,
                   state="restrained", lasts="tear", focus=True, catches=4),
    "faerie_fire": _s("Faerie Fire", 1, "BD", "save", "Outlined in light: attacks against them "
                      "have advantage.", save=DEX, state="exposed", focus=True, catches=4),
    "false_life": _s("False Life", 1, "SW", "vigor", "Borrowed vitality: temporary HP.", "2d4+4",
                     up="=5"),
    "grease": _s("Grease", 1, "SW", "save", "Two foes lose their footing and fall prone.",
                 save=DEX, state="prone", catches=2),
    "guiding_bolt": _s("Guiding Bolt", 1, "C", "attack", "A flash of light; the next attack on "
                       "the foe has advantage.", "4d6", HOLY, state="lit", up="1d6"),
    "hail_of_thorns": _s("Hail of Thorns", 1, "R", "smite", "Your arrow bursts into thorns that "
                         "catch the foe and one beside it.", "", PIERCE, up="1d10"),
    "healing_word": _s("Healing Word", 1, "BCD", "heal", "A word that heals from afar.", "2d4",
                       mod=True, bonus=True, up="2d4", who="ally"),
    "hellish_rebuke": _s("Hellish Rebuke", 1, "K", "save", "Whoever hurts you is wreathed in "
                         "flame.", "2d10", FIRE, save=DEX, up="1d10", reaction=True),
    "heroism": _s("Heroism", 1, "BP", "ward", "No fear, and fresh temporary HP each turn.",
                  state="heroic", focus=True, more=1, who="ally"),
    "hex": _s("Hex", 1, "K", "ward", "Each of your attacks on the foe deals 1d6 necrotic more.",
              state="marked", focus=True, bonus=True, who="enemy"),
    "hideous_laughter": _s("Hideous Laughter", 1, "BKW", "save", "The foe falls down laughing and "
                           "can't act until it saves.", save=WIS, state="laughing", lasts="save",
                           focus=True, more=1),
    "hunters_mark": _s("Hunter's Mark", 1, "R", "ward", "Each of your attacks on the foe deals "
                       "1d6 force more.", state="marked", focus=True, bonus=True, who="enemy"),
    "ice_knife": _s("Ice Knife", 1, "DSW", "attack", "A shard of ice that bursts, hit or miss: "
                    "2d6 cold to the foe and one beside it.", "1d10", PIERCE, up="1d6"),
    "inflict_wounds": _s("Inflict Wounds", 1, "C", "save", "Flesh withers at your touch.", "2d10",
                         ROT, save=CON, up="1d10", far=False),
    "mage_armor": _s("Mage Armor", 1, "SW", "ward", "Without armour, your AC is at least 13 + "
                     "Dex.", state="mage_armor"),
    "magic_missile": _s("Magic Missile", 1, "SW", "bolt", "Three darts that never miss.",
                        "3d4+3", FORCE, up="1d4+1"),
    "protection_from_evil": _s("Protection from Evil and Good", 1, "CDPKW", "ward", "Fiends, fey, "
                               "the undead and their like have disadvantage against the one you "
                               "guard, and can't frighten them.", state="good_ward", focus=True,
                               who="ally"),
    "ray_of_sickness": _s("Ray of Sickness", 1, "SW", "attack", "A sickly green ray that poisons "
                          "for a turn.", "2d8", POISON, state="poisoned", lasts="turn", up="1d8"),
    "sanctuary": _s("Sanctuary", 1, "C", "ward", "Foes must make a Wisdom save to attack the one "
                    "you guard. It ends if they attack or cast at a foe.", state="sanctuary",
                    bonus=True, who="ally"),
    "searing_smite": _s("Searing Smite", 1, "P", "smite", "A weapon attack that sets the foe "
                        "alight: 1d6 fire each turn until it saves.", "1d6", FIRE, save=CON,
                        state="searing", lasts="save", prick="1d6", up="1d6"),
    "shield": _s("Shield", 1, "SW", "ward", "+5 AC until your next turn, when that turns a hit "
                 "aside.", state="shielded", reaction=True),
    "shield_of_faith": _s("Shield of Faith", 1, "CP", "ward", "+2 AC.", state="aegis", focus=True,
                          bonus=True, who="ally"),
    "sleep": _s("Sleep", 1, "BSW", "save", "Two foes grow drowsy and lose their turn; if they "
                "fail again they fall fast asleep. The undead, constructs and elves don't sleep.",
                save=WIS, state="drowsy", lasts="save", focus=True, catches=2),
    "thunderous_smite": _s("Thunderous Smite", 1, "P", "smite", "A weapon attack with a "
                           "thunderclap that can knock the foe down.", "2d6", THUNDER, save=STR,
                           state="prone", up="1d6"),
    "thunderwave": _s("Thunderwave", 1, "BDSW", "save", "A wave of thunder that hurls foes back.",
                      "2d8", THUNDER, save=CON, state="driven", catches=3, up="1d8", far=False),
    "witch_bolt": _s("Witch Bolt", 1, "SKW", "attack", "A crackling line of lightning that keeps "
                     "burning: 1d12 as a bonus action on later turns.", "2d12", SHOCK, focus=True,
                     again="bonus", again_dice="1d12", up="1d12"),
    "wrathful_smite": _s("Wrathful Smite", 1, "P", "smite", "A weapon attack that can fill the "
                         "foe with dread.", "1d6", ROT, save=WIS, state="frightened",
                         lasts="save", up="1d6"),
    # --- 2nd level ----------------------------------------------------------------------------
    "acid_arrow": _s("Acid Arrow", 2, "W", "attack", "Acid that keeps eating: 2d4 more a turn "
                     "later, and half even on a miss.", "4d4", ACID, state="corroding",
                     lasts="turn", prick="2d4", up="1d4"),
    "aid": _s("Aid", 2, "BCDPR", "vigor", "Three friends have 5 more HP until a long rest, 5 "
              "more for each slot level above 2nd.", "=5", up="=5", catches=3, who="party"),
    "barkskin": _s("Barkskin", 2, "DR", "ward", "Their AC is at least 17.", state="barkskin",
                   bonus=True, who="ally"),
    "blindness": _s("Blindness", 2, "BCSW", "save", "The foe goes blind until it saves.", save=CON,
                    state="blinded", lasts="save", more=1),
    "blur": _s("Blur", 2, "SW", "ward", "Your outline swims: attacks against you have "
               "disadvantage.", state="blurry", focus=True),
    "cloud_of_daggers": _s("Cloud of Daggers", 2, "BSKW", "bolt", "Spinning blades: 4d4 now, and "
                           "again on its next turn.", "4d4", SLASH, focus=True, field="lingers",
                           up="2d4"),
    "crown_of_madness": _s("Crown of Madness", 2, "BSKW", "save", "The foe turns on its friends.",
                           save=WIS, state="maddened", lasts="save", focus=True,
                           only=PEOPLE_ONLY),
    "enlarge": _s("Enlarge", 2, "BDSW", "ward", "They grow: weapon hits deal 1d4 more.",
                  state="enlarged", focus=True, who="ally"),
    "flame_blade": _s("Flame Blade", 2, "DS", "attack", "A blade of fire in your hand, to strike "
                      "with again each turn.", "3d6", FIRE, focus=True, again="action",
                      again_dice="3d6", mod=True, up="1d6", far=False),
    "flaming_sphere": _s("Flaming Sphere", 2, "DSW", "save", "A rolling ball of fire you can ram "
                         "into a foe as a bonus action each turn.", "2d6", FIRE, save=DEX,
                         focus=True, again="bonus", again_dice="2d6", up="1d6"),
    "heat_metal": _s("Heat Metal", 2, "BD", "bolt", "The foe's own metal glows red. Burn it again "
                     "as a bonus action each turn, and its attacks suffer.", "2d8", FIRE,
                     state="scalded", focus=True, again="bonus", again_dice="2d8", up="1d8",
                     only="armed"),
    "hold_person": _s("Hold Person", 2, "BCDSKW", "save", "A person is held fast: they can't act, "
                      "and blows up close are critical.", save=WIS, state="paralyzed",
                      lasts="save", focus=True, more=1, only=PEOPLE_ONLY),
    "invisibility": _s("Invisibility", 2, "BSKW", "ward", "Unseen until they attack or cast.",
                       state="invisible", focus=True, more=1, who="ally"),
    "lesser_restoration": _s("Lesser Restoration", 2, "BCDPR", "word", "Ends blindness, poison or "
                             "paralysis on a friend.", bonus=True, who="ally"),
    "magic_weapon": _s("Magic Weapon", 2, "PRSW", "ward", "+1 to attack and damage, +2 with a "
                       "3rd-level slot, +3 with a 6th.", state="keen", bonus=True, who="ally"),
    "mind_spike": _s("Mind Spike", 2, "SKW", "save", "A spike of thought.", "3d8", MIND, save=WIS,
                     up="1d8"),
    "mirror_image": _s("Mirror Image", 2, "BSKW", "ward", "Three copies of you: each hit may "
                       "strike one of them instead.", state="mirrored"),
    "misty_step": _s("Misty Step", 2, "SKW", "word", "Vanish and step out in the other lane.",
                     bonus=True),
    "moonbeam": _s("Moonbeam", 2, "D", "save", "A shaft of pale light you can move onto a foe "
                   "each turn.", "2d10", HOLY, save=CON, focus=True, again="action",
                   again_dice="2d10", up="1d10"),
    "phantasmal_force": _s("Phantasmal Force", 2, "BSW", "save", "A nightmare only it can see "
                           "claws at it: 2d8 each turn until it sees through it.", save=INT,
                           state="phantom", lasts="save", focus=True, prick="2d8"),
    "ray_of_enfeeblement": _s("Ray of Enfeeblement", 2, "KW", "save", "Its blows deal 1d8 less "
                              "until it saves.", save=CON, state="weakened", lasts="save",
                              focus=True),
    "scorching_ray": _s("Scorching Ray", 2, "SW", "attack", "Three rays, each with its own roll.",
                        "2d6", FIRE, rays=3, more=1),
    "shatter": _s("Shatter", 2, "BSW", "save", "A painfully loud ringing.", "3d8", THUNDER,
                  save=CON, catches=2, up="1d8"),
    "shining_smite": _s("Shining Smite", 2, "P", "smite", "A weapon attack that leaves the foe "
                        "glowing: attacks against it have advantage.", "2d6", HOLY,
                        state="exposed", focus=True, up="1d6"),
    "silence": _s("Silence", 2, "BCR", "save", "No sound, no spells: a caster can't cast.",
                  state="silenced", focus=True, only="caster"),
    "spike_growth": _s("Spike Growth", 2, "DR", "bolt", "Thorns underfoot: up to four foes are "
                       "torn as they move, now and on their next turn.", "2d4", PIERCE, focus=True,
                       field="lingers", catches=4),
    "spiritual_weapon": _s("Spiritual Weapon", 2, "C", "attack", "A floating weapon that strikes, "
                           "and strikes again as a bonus action each turn.", "1d8", FORCE,
                           mod=True, focus=True, bonus=True, again="bonus", again_dice="1d8",
                           up="1d8"),
    "suggestion": _s("Suggestion", 2, "BSKW", "save", "A reasonable word: the foe stops fighting "
                     "until it's hurt.", save=WIS, state="swayed", focus=True),
    "web": _s("Web", 2, "SW", "save", "Sticky strands hold up to four foes until they tear "
              "free.", save=DEX, state="restrained", lasts="tear", focus=True, catches=4),
    # --- 3rd level ----------------------------------------------------------------------------
    "aura_of_vitality": _s("Aura of Vitality", 3, "CDP", "heal", "Heal 2d6 now, and again as a "
                           "bonus action each turn.", "2d6", focus=True, again="bonus",
                           again_dice="2d6", who="ally"),
    "bestow_curse": _s("Bestow Curse", 3, "BCW", "save", "The cursed foe loses its nerve: "
                       "disadvantage on its attacks.", save=WIS, state="cursed", focus=True,
                       far=False),
    "blinding_smite": _s("Blinding Smite", 3, "P", "smite", "A weapon attack bright enough to "
                         "blind.", "3d8", HOLY, save=CON, state="blinded", lasts="save", up="1d8"),
    "blink": _s("Blink", 3, "SW", "ward", "Half the time, you're somewhere else when foes "
                "attack.", state="blinking"),
    "call_lightning": _s("Call Lightning", 3, "D", "save", "A storm cloud: call down another bolt "
                         "each turn.", "3d10", SHOCK, save=DEX, focus=True, again="action",
                         again_dice="3d10", up="1d10"),
    "conjure_animals": _s("Conjure Animals", 3, "DR", "save", "A pack of spirit beasts tears at "
                          "foes in the front lane every turn.", "3d10", SLASH, save=DEX,
                          half=False, focus=True, field="aura", up="1d10"),
    "conjure_barrage": _s("Conjure Barrage", 3, "R", "save", "Your weapon becomes a volley of "
                          "them.", "5d8", FORCE, save=DEX, catches=6, up="1d8"),
    "counterspell": _s("Counterspell", 3, "SKW", "word", "Snuffs out a foe's spell as it's cast.",
                       reaction=True),
    "crusaders_mantle": _s("Crusader's Mantle", 3, "P", "ward", "The party's weapon hits deal 1d4 "
                           "radiant more.", state="favored", focus=True, catches=9, who="party"),
    "elemental_weapon": _s("Elemental Weapon", 3, "DPR", "ward", "+1 to hit and 1d4 more damage; "
                           "stronger from a 5th-level slot.", state="keen", focus=True,
                           who="ally"),
    "fear": _s("Fear", 3, "BSKW", "save", "Up to three foes drop what they hold and run.",
               save=WIS, state="fleeing", lasts="save", focus=True, catches=3),
    "fireball": _s("Fireball", 3, "SW", "save", "A roar of flame.", "8d6", FIRE, save=DEX,
                   catches=4, up="1d6"),
    "haste": _s("Haste", 3, "SW", "ward", "+2 AC and one more weapon attack each turn.",
                state="hasted", focus=True, who="ally"),
    "hunger_of_hadar": _s("Hunger of Hadar", 3, "K", "bolt", "A void of cold and whispering "
                          "tentacles.", "2d6", COLD, state="blinded", lasts="turn", focus=True,
                          field="lingers", catches=4, up="1d6"),
    "hypnotic_pattern": _s("Hypnotic Pattern", 3, "BSKW", "save", "Swirling colours daze up to "
                           "six foes until they're hurt or shaken.", save=WIS, state="sleeping",
                           focus=True, catches=6),
    "lightning_arrow": _s("Lightning Arrow", 3, "R", "smite", "Your arrow turns to lightning: 4d8 "
                          "instead of its own damage, half on a miss, and 2d8 to two beside it.",
                          "4d8", SHOCK, up="1d8"),
    "lightning_bolt": _s("Lightning Bolt", 3, "SW", "save", "A line of lightning.", "8d6", SHOCK,
                         save=DEX, catches=4, up="1d6"),
    "mass_healing_word": _s("Mass Healing Word", 3, "BC", "heal", "A word that heals the whole "
                            "party.", "2d4", mod=True, bonus=True, up="1d4", catches=6,
                            who="party"),
    "protection_from_energy": _s("Protection from Energy", 3, "CDRSW", "ward", "Half damage from "
                                 "breath and spells.", state="insulated", focus=True, who="ally"),
    "slow": _s("Slow", 3, "BSW", "save", "Up to six foes drag through treacle: -2 AC, and one "
               "attack a turn.", save=WIS, state="sluggish", lasts="save", focus=True, catches=6),
    "spirit_guardians": _s("Spirit Guardians", 3, "C", "save", "Spirits circle you and burn every "
                           "foe in the front lane each turn.", "3d8", HOLY, save=WIS, focus=True,
                           field="aura", up="1d8"),
    "stinking_cloud": _s("Stinking Cloud", 3, "BSW", "save", "Up to four foes retch and lose "
                         "their turn.", save=CON, state="retching", lasts="turn", focus=True,
                         catches=4),
    "vampiric_touch": _s("Vampiric Touch", 3, "SKW", "attack", "Steal life: you heal half of what "
                         "it takes. Touch again each turn.", "3d6", ROT, focus=True,
                         again="action", again_dice="3d6", up="1d6", far=False),
    # --- 4th level ----------------------------------------------------------------------------
    "banishment": _s("Banishment", 4, "CPSKW", "save", "The foe is gone while you hold the "
                     "spell; fiends and their like never come back.", save=CHA, state="banished",
                     focus=True, more=1),
    "black_tentacles": _s("Black Tentacles", 4, "W", "save", "Rubbery tentacles crush and hold "
                          "up to four foes.", "3d6", BLUNT, save=STR, half=False,
                          state="restrained", lasts="tear", focus=True, field="lingers",
                          catches=4),
    "blight": _s("Blight", 4, "DSKW", "save", "Life drains out of the foe.", "8d8", ROT, save=CON,
                 up="1d8"),
    "confusion": _s("Confusion", 4, "BDSW", "save", "Up to four foes lose their wits: they "
                    "wander, freeze or strike each other.", save=WIS, state="confused",
                    lasts="save", focus=True, catches=4),
    "conjure_woodland_beings": _s("Conjure Woodland Beings", 4, "DR", "save", "Nature spirits "
                                  "swirl about you and sting foes in the front lane each turn.",
                                  "5d8", FORCE, save=WIS, focus=True, field="aura", up="1d8"),
    "death_ward": _s("Death Ward", 4, "CP", "ward", "The first blow that would drop them leaves "
                     "them on 1 HP.", state="death_ward", who="ally"),
    "fire_shield": _s("Fire Shield", 4, "DSW", "ward", "Half damage from fire and cold, and 2d8 "
                      "fire to whoever hits you up close.", state="fire_shield"),
    "greater_invisibility": _s("Greater Invisibility", 4, "BSW", "ward", "Unseen, even while they "
                               "fight.", state="unseen", focus=True, who="ally"),
    "guardian_of_faith": _s("Guardian of Faith", 4, "C", "save", "A spectral guardian: 20 radiant "
                            "damage, and again on its next turn.", "=20", HOLY, save=DEX,
                            catches=2, field="lingers"),
    "ice_storm": _s("Ice Storm", 4, "DSW", "save", "A hail of ice.", "2d10+4d6",
                    ("bludgeoning", "cold"), save=DEX, catches=4, up="1d10"),
    "phantasmal_killer": _s("Phantasmal Killer", 4, "BW", "save", "Its worst fear: 4d10, and "
                            "again each turn until it saves.", "4d10", MIND, save=WIS,
                            state="nightmare", lasts="save", focus=True, prick="4d10", up="1d10"),
    "polymorph": _s("Polymorph", 4, "BDSW", "save", "The foe is a sheep, until something hurts "
                    "it.", save=WIS, state="sheep", focus=True),
    "staggering_smite": _s("Staggering Smite", 4, "P", "smite", "A weapon attack that can stun "
                           "for a turn.", "4d6", MIND, save=WIS, state="stunned", lasts="turn",
                           up="1d6"),
    "stoneskin": _s("Stoneskin", 4, "DRSW", "ward", "Half damage from weapons, claws and fangs.",
                    state="stoneskin", focus=True, who="ally"),
    "vitriolic_sphere": _s("Vitriolic Sphere", 4, "SW", "save", "An orb of acid that goes on "
                           "burning.", "10d4", ACID, save=DEX, state="corroding", lasts="turn",
                           prick="5d4", catches=4, up="2d4"),
    "wall_of_fire": _s("Wall of Fire", 4, "DSW", "save", "A curtain of flame, still burning on "
                       "their next turn.", "5d8", FIRE, save=DEX, focus=True, field="lingers",
                       catches=4, up="1d8"),
    # --- 5th level ----------------------------------------------------------------------------
    "arcane_hand": _s("Arcane Hand", 5, "SW", "attack", "A great hand of force that punches, and "
                      "again as a bonus action each turn.", "5d8", FORCE, focus=True,
                      again="bonus", again_dice="5d8", up="2d8"),
    "banishing_smite": _s("Banishing Smite", 5, "P", "smite", "A weapon attack that sends a foe "
                          "left with 50 HP or less elsewhere.", "5d10", FORCE, save=CHA,
                          state="banished", focus=True),
    "cloudkill": _s("Cloudkill", 5, "SW", "save", "A rolling yellow fog.", "5d8", POISON, save=CON,
                    focus=True, field="lingers", catches=4, up="1d8"),
    "cone_of_cold": _s("Cone of Cold", 5, "DSW", "save", "A blast of bitter cold.", "8d8", COLD,
                       save=CON, catches=6, up="1d8"),
    "conjure_volley": _s("Conjure Volley", 5, "R", "save", "Arrows fall like rain.", "8d8", FORCE,
                         save=DEX, catches=8),
    "contagion": _s("Contagion", 5, "CD", "save", "A foul sickness.", "11d8", ROT, save=CON,
                    state="poisoned", lasts="save", far=False),
    "destructive_wave": _s("Destructive Wave", 5, "P", "save", "The ground bursts with thunder "
                           "and light; foes are thrown down.", "10d6", ("thunder", "radiant"),
                           save=CON, state="prone", catches=6, far=False),
    "dominate_person": _s("Dominate Person", 5, "BSW", "save", "The foe fights for you until it "
                          "shakes you off.", save=WIS, state="maddened", focus=True,
                          only=PEOPLE_ONLY),
    "flame_strike": _s("Flame Strike", 5, "C", "save", "A column of divine fire.", "10d6",
                       ("fire", "radiant"), save=DEX, catches=2, up="2d6"),
    "hold_monster": _s("Hold Monster", 5, "BSKW", "save", "Any foe but the undead is held fast.",
                       save=WIS, state="paralyzed", lasts="save", focus=True, more=1,
                       only="living"),
    "insect_plague": _s("Insect Plague", 5, "CDS", "save", "Swarming locusts.", "4d10", PIERCE,
                        save=CON, focus=True, field="lingers", catches=4, up="1d10"),
    "mass_cure_wounds": _s("Mass Cure Wounds", 5, "BCD", "heal", "Healing for the whole party.",
                           "5d8", mod=True, up="1d8", catches=6, who="party"),
    "steel_wind_strike": _s("Steel Wind Strike", 5, "RW", "attack", "You flicker between up to "
                            "five foes, with a roll for each.", "6d10", FORCE, rays=5),
    "swift_quiver": _s("Swift Quiver", 5, "R", "ward", "An endless quiver: two more weapon "
                       "attacks each turn.", state="swift", focus=True, bonus=True),
    "synaptic_static": _s("Synaptic Static", 5, "BSKW", "save", "Psychic noise: foes who fail "
                          "take 1d6 off their attacks.", "8d6", MIND, save=INT, state="muddled",
                          lasts="save", catches=4),
    # --- 6th level ----------------------------------------------------------------------------
    "blade_barrier": _s("Blade Barrier", 6, "C", "save", "A wall of whirling blades.", "6d10",
                        FORCE, save=DEX, focus=True, field="lingers", catches=4),
    "chain_lightning": _s("Chain Lightning", 6, "SW", "save", "Lightning that leaps to three "
                          "more.", "10d8", SHOCK, save=DEX, catches=4, more=1),
    "circle_of_death": _s("Circle of Death", 6, "SKW", "save", "A sphere of dying light.", "8d8",
                          ROT, save=CON, catches=12, up="2d8"),
    "disintegrate": _s("Disintegrate", 6, "SW", "save", "A thin green ray: dust, or nothing at "
                       "all.", "10d6+40", FORCE, save=DEX, half=False, up="3d6"),
    "eyebite": _s("Eyebite", 6, "BSKW", "save", "Your eyes turn black: a foe falls asleep, and "
                  "another each turn you spend on it.", save=WIS, state="sleeping", focus=True,
                  again="action"),
    "flesh_to_stone": _s("Flesh to Stone", 6, "DSW", "save", "The foe stiffens; after three "
                         "failed saves it is a statue.", save=CON, state="petrifying",
                         lasts="save", focus=True),
    "freezing_sphere": _s("Freezing Sphere", 6, "SW", "save", "A globe of cold that bursts.",
                          "10d6", COLD, save=CON, catches=12, up="1d6"),
    "harm": _s("Harm", 6, "C", "save", "A virulent sickness.", "14d6", ROT, save=CON),
    "heal": _s("Heal", 6, "CD", "heal", "70 HP, and blindness and disease are gone.", "=70",
               up="=10", who="ally"),
    "irresistible_dance": _s("Irresistible Dance", 6, "BW", "save", "The foe dances: its attacks "
                             "suffer and yours don't.", save=WIS, state="dancing", lasts="save",
                             focus=True),
    "mass_suggestion": _s("Mass Suggestion", 6, "BSKW", "save", "Up to twelve foes stop fighting "
                          "until they're hurt.", save=WIS, state="swayed", catches=12),
    "sunbeam": _s("Sunbeam", 6, "CDSW", "save", "A blinding beam, and another each turn.", "6d8",
                  HOLY, save=CON, state="blinded", lasts="turn", catches=2, focus=True,
                  again="action", again_dice="6d8"),
    "wall_of_thorns": _s("Wall of Thorns", 6, "D", "save", "A wall of tangled thorns.", "7d8",
                         PIERCE, save=DEX, focus=True, field="lingers", catches=4, up="1d8"),
    # --- 7th level ----------------------------------------------------------------------------
    "arcane_sword": _s("Arcane Sword", 7, "BW", "attack", "A sword of force that fights beside "
                       "you.", "4d12", FORCE, mod=True, focus=True, again="bonus",
                       again_dice="4d12"),
    "delayed_blast_fireball": _s("Delayed Blast Fireball", 7, "SW", "save", "A bead of light, and "
                                 "then the roar.", "12d6", FIRE, save=DEX, catches=4, up="1d6"),
    "divine_word": _s("Divine Word", 7, "C", "word", "Foes hear the word that shaped the world: "
                      "at 20 HP or less they die, at 30 they're stunned, at 40 blinded.", save=CHA,
                      bonus=True, catches=9),
    "finger_of_death": _s("Finger of Death", 7, "SKW", "save", "Pain like nothing else.",
                          "7d8+30", ROT, save=CON),
    "fire_storm": _s("Fire Storm", 7, "CDS", "save", "Sheets of roaring flame.", "7d10", FIRE,
                     save=DEX, catches=10),
    "prismatic_spray": _s("Prismatic Spray", 7, "BSW", "save", "Rays of every colour.", "12d6",
                          ANY_ELEMENT, choose=True, save=DEX, catches=6),
    "regenerate": _s("Regenerate", 7, "BCD", "heal", "Even lost limbs grow back.", "4d8+15",
                     who="ally"),
    # --- 8th level ----------------------------------------------------------------------------
    "befuddlement": _s("Befuddlement", 8, "BDKW", "save", "The foe's mind comes apart.", "10d12",
                       MIND, save=INT, state="silenced"),
    "holy_aura": _s("Holy Aura", 8, "C", "ward", "Attacks against the party have disadvantage, "
                    "and its saves have advantage.", state="holy_aura", focus=True, catches=9,
                    who="party"),
    "incendiary_cloud": _s("Incendiary Cloud", 8, "DSW", "save", "A cloud of white-hot embers.",
                           "10d8", FIRE, save=DEX, focus=True, field="lingers", catches=4),
    "maze": _s("Maze", 8, "W", "ward", "The foe is lost in a labyrinth while you hold the spell. "
               "No save.", state="banished", focus=True, who="enemy"),
    "power_word_stun": _s("Power Word Stun", 8, "BSKW", "word", "A foe with 150 HP or less is "
                          "stunned until it saves.", save=CON, who="enemy"),
    "sunburst": _s("Sunburst", 8, "CDSW", "save", "Sunlight that blinds.", "12d6", HOLY, save=CON,
                   state="blinded", lasts="save", catches=12),
    # --- 9th level ----------------------------------------------------------------------------
    "foresight": _s("Foresight", 9, "BDKW", "ward", "They can't be surprised: advantage on "
                    "everything, and attacks against them have disadvantage.", state="foresight",
                    who="ally"),
    "mass_heal": _s("Mass Heal", 9, "C", "heal", "700 HP, shared where it's needed.", "=700",
                    catches=9, who="party"),
    "meteor_swarm": _s("Meteor Swarm", 9, "SW", "save", "The sky falls.", "40d6",
                       ("fire", "bludgeoning"), save=DEX, catches=20),
    "power_word_heal": _s("Power Word Heal", 9, "BC", "word", "A friend is whole again.",
                          who="ally"),
    "power_word_kill": _s("Power Word Kill", 9, "BSKW", "word", "A foe with 100 HP or less dies; "
                          "any other takes 12d12.", "12d12", MIND, who="enemy"),
    "psychic_scream": _s("Psychic Scream", 9, "BSKW", "save", "Minds shatter: foes who fail are "
                         "stunned until they save.", "14d6", MIND, save=INT, state="stunned_long",
                         lasts="save", catches=10),
    "weird": _s("Weird", 9, "KW", "save", "Everyone's worst fear at once.", "10d10", MIND,
                save=WIS, state="frightened", lasts="save", focus=True, catches=12),
}  # fmt: skip

AGAIN_PREFIX = "again_"
# Struck by hand, or by a floating hand or blade, rather than aimed from afar.
HAND_SPELLS = frozenset({"spiritual_weapon", "arcane_hand", "arcane_sword", "flame_blade"})
# Wards that last eight hours: they outlive a fight and go with a long rest.
LASTING_STATES = frozenset({"mage_armor", "death_ward"})
MARKS = frozenset({"hex", "hunters_mark"})  # they move to a new foe when the marked one falls
AGAIN_LABELS = {
    "hex": "Move Hex", "hunters_mark": "Move Hunter's Mark", "flaming_sphere": "Roll the Sphere",
    "call_lightning": "Call Another Bolt", "moonbeam": "Move the Moonbeam",
    "spiritual_weapon": "Strike with the Spiritual Weapon", "witch_bolt": "Witch Bolt Burns On",
    "heat_metal": "Heat the Metal Again", "flame_blade": "Strike with the Flame Blade",
    "arcane_hand": "Punch with the Arcane Hand", "arcane_sword": "Strike with the Arcane Sword",
    "aura_of_vitality": "Heal with the Aura",
}  # fmt: skip
CANTRIPS = frozenset(key for key, spell in SPELLS.items() if spell.level == 0)


def cantrip_steps(level: int) -> int:
    """How many times over a cantrip's dice roll: more at levels 5, 11 and 17."""
    return 1 + (level >= 5) + (level >= 11) + (level >= 17)


def on_list(key: str, character_class: str) -> bool:
    return CLASS_LETTERS.get(character_class, "-") in SPELLS[key].classes


def _target(spell: Spell) -> str:
    if spell.does == "heal" or spell.does == "vigor" or spell.does == "ward":
        return spell.who
    if spell.does == "word":
        return spell.who if spell.who != "self" or not spell.save else "enemies"
    return "enemy"


_KINDS = {
    "attack": "attack", "smite": "attack", "bolt": "auto_damage", "heal": "heal",
    "vigor": "vigor", "ward": "condition", "word": "word",
}  # fmt: skip


def spell_actions() -> dict[str, dict[str, object]]:
    """The spells as the fight engine's action entries."""
    actions: dict[str, dict[str, object]] = {}
    for key, spell in SPELLS.items():
        kind = _KINDS.get(spell.does) or ("area_damage" if spell.dice else "condition")
        entry: dict[str, object] = {
            "label": spell.name, "kind": kind, "target": _target(spell), "blurb": spell.text,
            "spell": True,
        }  # fmt: skip
        if spell.level:
            entry["spell_level"] = spell.level
        if spell.far:
            entry["range"] = "any"
        if spell.does == "heal":
            entry["effect"] = spell.dice
        elif spell.dice and spell.does != "vigor":
            entry["damage"] = spell.dice
        if spell.state:
            entry["condition"] = spell.state
        if spell.save:
            entry["save"] = spell.save
        actions[key] = entry
        if spell.again or key in MARKS:
            again = {name: value for name, value in entry.items() if name != "spell_level"}
            again |= {"label": AGAIN_LABELS.get(key, f"{spell.name}, again"), "again": key}
            if spell.again_dice:
                again["effect" if spell.does == "heal" else "damage"] = spell.again_dice
            if key in {"witch_bolt"}:
                again["kind"] = "auto_damage"
            actions[f"{AGAIN_PREFIX}{key}"] = again
    return actions


def again_action(action_id: str) -> str | None:
    """The standing spell an 'again_<spell>' action strikes with, or None."""
    key = action_id.removeprefix(AGAIN_PREFIX)
    return key if key != action_id and key in SPELLS else None


def is_bonus(action_id: str) -> bool:
    """Whether a spell, or striking with one again, is a bonus action."""
    if key := again_action(action_id):
        return SPELLS[key].again == "bonus" or key in MARKS
    return action_id in SPELLS and SPELLS[action_id].bonus

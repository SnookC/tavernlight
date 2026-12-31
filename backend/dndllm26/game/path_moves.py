"""The moves paths add to the fight panel: what they're called, who they're aimed at, what they
cost. What they do is in path_fights.py. Like spells.py, this is data the catalogue is built from,
so it imports nothing from the game.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    path: str  # the path that teaches it, or the class
    level: int
    label: str
    blurb: str
    target: str = "self"  # self, ally, party, enemy, enemies
    pace: str = "bonus"  # bonus, action, free, or strike: a weapon attack with something extra
    cost: tuple[tuple[str, int], ...] = ()  # (pool, how much), see path_pools.py
    or_else: tuple[tuple[str, int], ...] = ()  # what it costs once that pool is empty
    far: bool = True
    also: tuple[str, ...] = ()  # other paths that teach the same


def _m(*args, **more) -> Move:
    return Move(*args, **more)


DIE = (("superiority", 1),)
PSI = (("psi", 1),)
RAGE = (("rage", 1),)
OATH = (("channel", 1),)
SONG = (("inspiration", 1),)
FAITH = (("divinity", 1),)
SHAPE = (("shape", 1),)


def _points(count: int) -> tuple[tuple[str, int], ...]:
    return (("sorcery", count),)


MOVES: dict[str, Move] = {
    # --- In a shape that a spell has lent -------------------------------------------------------
    "shape_strike": _m("shape", 1, "Strike", "With everything this body has", "enemy", "action",
                       far=False),
    "shape_breath": _m("shape", 1, "Breath", "Breathe on the foes", "enemies", "action"),
    "shape_off": _m("shape", 1, "Back to Your Own Shape", "The spell ends for you", pace="free"),
    # --- Feats --------------------------------------------------------------------------------
    "battle_medic": _m("healer", 1, "Battle Medic", "With a healer's kit: a friend spends a hit die "
                       "and recovers it plus your proficiency bonus", "ally", "action"),
    "ill_luck": _m("lucky", 1, "Ill Luck", "A foe's next attack on you before your next turn has "
                   "disadvantage", pace="free"),
    "telekinetic_shove": _m("telekinetic", 1, "Telekinetic Shove", "Your mind shoves a foe to the "
                            "other lane, unless it makes a Strength save", "enemy"),
    "blink_steps": _m("boon_dimensional_travel", 1, "Blink Steps", "Right after your attack or "
                      "spell this turn you'll be in the other lane, with no parting swing",
                      pace="free"),
    "escape_artist": _m("boon_speed", 1, "Escape Artist", "Out of any grip and back from the front "
                        "line, with no parting swing"),
    "recover_vitality": _m("boon_recovery", 1, "Recover Vitality", "Heal yourself with your d10s",
                           cost=(("vitality", 1),)),
    "merge_with_shadows": _m("boon_night_spirit", 1, "Merge with Shadows", "Invisible, until you "
                             "attack or cast"),
    # --- Folk ---------------------------------------------------------------------------------
    "fires_burn": _m("Goliath", 1, "Fire's Burn", "A weapon attack; a hit deals 1d10 fire more",
                     "enemy", "strike"),
    "frosts_chill": _m("Goliath", 1, "Frost's Chill", "A weapon attack; a hit deals 1d6 cold more "
                       "and the foe can neither run nor step away", "enemy", "strike"),
    "hills_tumble": _m("Goliath", 1, "Hill's Tumble", "A weapon attack; a hit knocks the foe "
                       "prone", "enemy", "strike"),
    "clouds_jaunt": _m("Goliath", 1, "Cloud's Jaunt", "You are in the other lane at once, with no "
                       "parting swing", cost=(("giant", 1),)),
    "large_form": _m("Goliath", 5, "Large Form", "Large for the rest of the fight: advantage on "
                     "shoves and grapples", cost=(("large_form", 1),)),
    "adrenaline_rush": _m("Orc", 1, "Adrenaline Rush", "Your proficiency bonus in temporary HP, "
                          "and you can change lanes at once", cost=(("rush", 1),)),
    "orcish_charge": _m("Orc", 1, "Rush to the Other Lane", "Adrenaline carries you there, with "
                        "no parting swing", pace="free"),
    "draconic_flight": _m("Dragonborn", 5, "Draconic Flight", "Spectral wings until the fight "
                          "ends: no parting swings, and you can change lanes freely",
                          cost=(("flight", 1),)),
    "healing_hands": _m("Aasimar", 1, "Healing Hands", "Heal a friend, or yourself", "ally",
                        "action", (("hands", 1),)),
    "heavenly_wings": _m("Aasimar", 3, "Heavenly Wings", "Fly, and deal your proficiency bonus "
                         "more once a turn, until the fight ends", cost=(("celestial", 1),)),
    "inner_radiance": _m("Aasimar", 3, "Inner Radiance", "Foes in the front line with you burn "
                         "each turn, and you deal your proficiency bonus more once a turn",
                         cost=(("celestial", 1),)),
    "necrotic_shroud": _m("Aasimar", 3, "Necrotic Shroud", "Foes in the front line may be "
                          "frightened for a turn, and you deal your proficiency bonus more once a "
                          "turn", cost=(("celestial", 1),)),
    # --- Whole classes ------------------------------------------------------------------------
    "instinctive_pounce": _m("Barbarian", 7, "Instinctive Pounce", "The rage carries you to the "
                             "other lane, with no parting swing", pace="free"),
    "brutal_drive": _m("Barbarian", 9, "Brutal Strike: Drive Back", "Reckless, but without the "
                       "advantage: more damage, and the foe is driven to the back lane", "enemy",
                       "strike"),
    "brutal_hobble": _m("Barbarian", 9, "Brutal Strike: Hobble", "Reckless, but without the "
                        "advantage: more damage, and the foe can neither run nor step away",
                        "enemy", "strike"),
    "brutal_stagger": _m("Barbarian", 13, "Brutal Strike: Stagger", "Reckless, but without the "
                         "advantage: more damage, and disadvantage on the foe's next save",
                         "enemy", "strike"),
    "brutal_sunder": _m("Barbarian", 13, "Brutal Strike: Sunder", "Reckless, but without the "
                        "advantage: more damage, and +5 to a friend's next attack on the foe",
                        "enemy", "strike"),
    "font_of_inspiration": _m("Bard", 5, "Font of Inspiration", "Turn your lowest spell slot into "
                              "one more use of Bardic Inspiration", pace="free"),
    "divine_spark_burn": _m("Cleric", 2, "Divine Spark: Burn", "A foe takes radiant or necrotic "
                            "damage, half on a Constitution save", "enemy", "action", FAITH),
    "divine_intervention": _m("Cleric", 10, "Divine Intervention", "The next cleric spell you cast "
                              "costs no slot, whether you had it ready or not", pace="free",
                              cost=(("intervention", 1),)),
    "wild_resurgence": _m("Druid", 5, "Wild Resurgence", "Turn your lowest spell slot into a use "
                          "of Wild Shape", pace="free"),
    "resurgent_slot": _m("Druid", 5, "Wild Resurgence: a Slot", "Turn a use of Wild Shape into a "
                         "level 1 slot", pace="free", cost=(("resurgence", 1), ("shape", 1))),
    "tactical_shift": _m("Fighter", 5, "Tactical Shift", "Second Wind carries you to the other "
                         "lane, with no parting swing", pace="free"),
    "stunning_strike": _m("Monk", 5, "Stunning Strike", "A weapon attack. The first hit this turn "
                          "costs a Focus point, and the foe makes a Constitution save or is "
                          "stunned", "enemy", "strike", (("focus", 1),)),
    "superior_defense": _m("Monk", 18, "Superior Defense", "Half damage from everything for the "
                           "fight", pace="free", cost=(("focus", 3),)),
    "abjure_foes": _m("Paladin", 9, "Abjure Foes", "Foes make a Wisdom save or cower until they're "
                      "hurt: disadvantage, and a single attack", "enemies", "action", OATH),
    "tireless": _m("Ranger", 10, "Tireless", "Temporary HP", pace="action",
                   cost=(("tireless", 1),)),
    "natures_veil": _m("Ranger", 14, "Nature's Veil", "Invisible until your next turn ends",
                       cost=(("natures_veil", 1),)),
    "cunning_daze": _m("Rogue", 14, "Devious Strike: Daze", "Sneak Attack with 2d6 less, and a "
                       "Constitution save or the foe gets a single, clumsy attack", "enemy",
                       "strike"),
    "cunning_obscure": _m("Rogue", 14, "Devious Strike: Obscure", "Sneak Attack with 3d6 less, and "
                          "a Dexterity save or the foe is blinded until its next turn ends",
                          "enemy", "strike"),
    "cunning_knock_out": _m("Rogue", 14, "Devious Strike: Knock Out", "Sneak Attack with 6d6 less, "
                            "and a Constitution save or the foe is out cold until it's hurt",
                            "enemy", "strike"),
    "quickened_spell": _m("Sorcerer", 2, "Quickened Spell", "Your next spell takes only a bonus "
                          "action", pace="free", cost=(("sorcery", 2),)),
    "heightened_spell": _m("Sorcerer", 2, "Heightened Spell", "Disadvantage on the next save "
                           "against your magic", pace="free", cost=(("sorcery", 2),)),
    "twinned_spell": _m("Sorcerer", 2, "Twinned Spell", "Your next spell takes in one more, if a "
                        "higher slot would let it", pace="free", cost=(("sorcery", 1),)),
    "empowered_spell": _m("Sorcerer", 2, "Empowered Spell", "Roll the poorest dice of your next "
                          "damage spell again", pace="free", cost=(("sorcery", 1),)),
    "sorcery_incarnate": _m("Sorcerer", 7, "Innate Sorcery (Sorcery Incarnate)", "Your spell "
                            "attacks have advantage for the rest of the fight",
                            cost=(("sorcery", 2),)),
    "slot_to_points": _m("Sorcerer", 2, "Slot into Sorcery Points", "As many points as the slot's "
                         "level", pace="free"),
    "points_to_slot": _m("Sorcerer", 2, "Sorcery Points into a Slot", "2 points for a level 1 slot, "
                         "3 for level 2, 5, 6 and 7 for levels 3 to 5"),
    "eldritch_smite": _m("Warlock", 5, "Eldritch Smite", "A weapon attack. A hit costs a pact slot, "
                         "deals 1d8 force and 1d8 more a slot level, and knocks the foe down",
                         "enemy", "strike"),
    "one_with_shadows": _m("Warlock", 5, "One with Shadows", "Invisible, as long as you don't "
                           "attack or cast", pace="action"),
    # --- Barbarian ----------------------------------------------------------------------------
    "rage_wolf": _m("bear", 3, "Rage: Wolf", "Rage, and your friends have advantage against foes "
                    "in the front line", cost=RAGE),
    "intimidating_presence": _m("berserker", 14, "Intimidating Presence", "Foes make a Wisdom "
                                "save or are frightened", "enemies", cost=(("presence", 1),),
                                or_else=RAGE),
    "tree_step": _m("world_tree", 14, "Travel Along the Tree", "Step to the other lane with no "
                    "parting swing"),
    "warrior_of_the_gods": _m("zealot", 3, "Warrior of the Gods", "Heal yourself with your d12s",
                              cost=(("gods_dice", 1),)),
    "zealous_presence": _m("zealot", 10, "Zealous Presence", "The party has advantage on attacks "
                           "and saves until your next turn", "party",
                           cost=(("war_cry", 1),), or_else=RAGE),
    # --- Fighter ------------------------------------------------------------------------------
    "trip_attack": _m("battle_master", 3, "Trip Attack", "A superiority die more damage, and the "
                      "foe falls prone unless it makes a Strength save", "enemy", "strike", DIE),
    "menacing_attack": _m("battle_master", 3, "Menacing Attack", "A superiority die more damage, "
                          "and the foe is frightened unless it makes a Wisdom save", "enemy",
                          "strike", DIE),
    "goading_attack": _m("battle_master", 3, "Goading Attack", "A superiority die more damage, "
                         "and unless it makes a Wisdom save the foe goes for you", "enemy",
                         "strike", DIE),
    "pushing_attack": _m("battle_master", 3, "Pushing Attack", "A superiority die more damage, "
                         "and the foe is thrown to the back lane unless it makes a Strength save",
                         "enemy", "strike", DIE),
    "distracting_strike": _m("battle_master", 3, "Distracting Strike", "A superiority die more "
                             "damage, and a friend's next attack on it has advantage", "enemy",
                             "strike", DIE),
    "sweeping_attack": _m("battle_master", 3, "Sweeping Attack", "If the blow would hit the foe "
                          "beside it too, that one takes a superiority die", "enemy", "strike",
                          DIE),
    "commanders_strike": _m("battle_master", 3, "Commander's Strike", "In place of one attack, a "
                            "friend strikes this foe with a superiority die more damage", "enemy",
                            "action", DIE),
    "feinting_attack": _m("battle_master", 3, "Feinting Attack", "Your next attack on this foe "
                          "this turn has advantage, and a superiority die more damage", "enemy",
                          "bonus", DIE),
    "evasive_footwork": _m("battle_master", 3, "Evasive Footwork", "Add a superiority die to your "
                           "AC until your next turn", cost=DIE),
    "rally": _m("battle_master", 3, "Rally", "A friend gains a superiority die + half your level "
                "in temporary HP", "ally", cost=DIE),
    "know_your_enemy": _m("battle_master", 7, "Know Your Enemy", "Learn what a foe can do, with "
                          "no roll", "enemy", cost=(("insight", 1),), or_else=DIE),
    "arcane_charge": _m("eldritch_knight", 15, "Arcane Charge", "Step to the other lane with no "
                        "parting swing", pace="free"),
    "bulwark_of_force": _m("psi_warrior", 15, "Bulwark of Force", "The party has +2 AC for the "
                           "fight", "party", cost=(("bulwark", 1),), or_else=PSI),
    "telekinetic_hold": _m("psi_warrior", 18, "Telekinetic Hold", "Seize a foe: a Strength save "
                           "or it's held fast", "enemy", cost=(("telekinesis", 1),), or_else=PSI),
    # --- Monk ---------------------------------------------------------------------------------
    "wholeness_of_body": _m("open_hand", 6, "Wholeness of Body", "Heal yourself",
                            cost=(("wholeness", 1),)),
    "quivering_palm": _m("open_hand", 17, "Quivering Palm", "End the vibrations in a foe your "
                         "Flurry hit: 10d12 force, half on a Constitution save", "enemy", "action",
                         (("focus", 4),)),
    "shadow_arts": _m("shadow", 3, "Shadow Arts", "Darkness only you see through: foes can't see "
                      "you, and you have advantage on them", pace="action", cost=(("focus", 1),)),
    "shadow_step": _m("shadow", 6, "Shadow Step", "Change lanes through the dark, with advantage "
                      "on your next attack"),
    "cloak_of_shadows": _m("shadow", 17, "Cloak of Shadows", "Invisible for the rest of the "
                           "fight", pace="action", cost=(("focus", 3),)),
    "hand_of_healing": _m("mercy", 3, "Hand of Healing", "Heal a friend in place of a Flurry of "
                          "Blows", "ally", cost=(("mercy", 1),), or_else=(("focus", 1),)),
    "ultimate_mercy": _m("mercy", 17, "Hand of Ultimate Mercy", "A friend at 0 HP is back on "
                         "their feet", "ally", "action", (("last_mercy", 1), ("focus", 5))),
    "elemental_attunement": _m("elements", 3, "Elemental Attunement", "For the fight, your fists "
                               "reach the back lane and strike with an element", pace="free",
                               cost=(("focus", 1),)),
    "elemental_burst": _m("elements", 6, "Elemental Burst", "A blast of three martial arts dice, "
                          "half on a Dexterity save", "enemy", "action", (("focus", 2),)),
    # --- Paladin ------------------------------------------------------------------------------
    "sacred_weapon": _m("devotion", 3, "Sacred Weapon", "Add your Charisma bonus to your attack "
                        "rolls for the fight", pace="free", cost=OATH),
    "holy_nimbus": _m("devotion", 20, "Holy Nimbus", "Foes in the front line burn in your light "
                      "each turn", cost=(("glory", 1),)),
    "vow_of_enmity": _m("vengeance", 3, "Vow of Enmity", "Advantage on your attacks against this "
                        "foe for the fight", "enemy", "free", OATH),
    "avenging_angel": _m("vengeance", 20, "Avenging Angel", "Wings and dread: foes in the front "
                         "line may be frightened each turn", cost=(("glory", 1),)),
    "natures_wrath": _m("ancients", 3, "Nature's Wrath", "Vines hold the foes in the front line "
                        "unless they make a Strength save", "enemies", "action", OATH),
    "elder_champion": _m("ancients", 20, "Elder Champion", "Regain 10 HP each turn, and foes "
                         "have disadvantage on saves against your spells", cost=(("glory", 1),)),
    "living_legend": _m("glory", 20, "Living Legend", "Once a turn a weapon miss hits after all",
                        cost=(("glory", 1),)),
    # --- Ranger -------------------------------------------------------------------------------
    "command_beast": _m("beast_master", 3, "Command Your Beast", "Your beast strikes this foe",
                        "enemy"),
    "fey_reinforcements": _m("fey_wanderer", 11, "Fey Reinforcements", "A fey spirit joins the "
                             "fight", pace="action", cost=(("fey_friend", 1),)),
    "misty_wanderer": _m("fey_wanderer", 15, "Misty Step (Misty Wanderer)", "Step through the "
                         "mist to the other lane, without a spell slot",
                         cost=(("misty", 1),)),
    # --- Rogue --------------------------------------------------------------------------------
    "cunning_stealth": _m("thief", 9, "Cunning Strike: Stealth", "Sneak Attack with 1d6 less, and "
                          "you stay hidden", "enemy", "strike"),
    "mind_step": _m("soulknife", 9, "Psychic Teleportation", "Throw a blade and step to where it "
                    "lands: the other lane", cost=PSI),
    "psychic_veil": _m("soulknife", 13, "Psychic Veil", "Turn invisible until you attack or cast",
                       pace="action", cost=(("veil", 1),), or_else=PSI),
    # --- Bard ---------------------------------------------------------------------------------
    "inspiring_movement": _m("dance", 6, "Inspiring Movement", "Dance to the other lane with no "
                             "parting swing", pace="free", cost=SONG),
    "mantle_of_inspiration": _m("glamour", 3, "Mantle of Inspiration", "Friends gain twice an "
                                "Inspiration die in temporary HP", "party", cost=SONG),
    "mantle_of_majesty": _m("glamour", 6, "Mantle of Majesty", "Command a foe now, and again each "
                            "turn of the fight, without a slot", "enemy",
                            cost=(("majesty", 1),)),
    "majestic_command": _m("glamour", 6, "Command (Mantle of Majesty)", "Command a foe without a "
                           "slot", "enemy"),
    "unbreakable_majesty": _m("glamour", 14, "Unbreakable Majesty", "For the fight, the first foe "
                              "to hit you each turn makes a Charisma save or misses",
                              cost=(("unbreakable", 1),)),
    # --- Cleric -------------------------------------------------------------------------------
    "preserve_life": _m("life", 3, "Preserve Life", "Share out five times your level in HP among "
                        "friends at half HP or less, up to half their HP", "party", "action",
                        FAITH),
    "war_priest": _m("war", 3, "War Priest", "Strike with your weapon", "enemy",
                     cost=(("war_priest", 1),), far=False),
    "blessing_of_the_blade": _m("war", 6, "War God's Blessing: Spiritual Weapon", "Cast it without "
                                "a slot and without having to concentrate", "enemy", cost=FAITH),
    "blessing_of_the_shield": _m("war", 6, "War God's Blessing: Shield of Faith", "+2 AC for a "
                                 "friend, without a slot or concentration", "ally", cost=FAITH),
    "radiance_of_the_dawn": _m("light", 3, "Radiance of the Dawn", "Every foe takes radiant "
                               "damage, half on a Constitution save, and darkness lifts",
                               "enemies", "action", FAITH),
    "corona_of_light": _m("light", 17, "Corona of Light", "Foes have disadvantage on saves against "
                          "your fire and radiant magic for the fight", pace="action",
                          cost=(("corona", 1),)),
    "invoke_duplicity": _m("trickery", 3, "Invoke Duplicity", "A perfect double fights beside you: "
                           "advantage against foes in the front line", cost=FAITH),
    "transposition": _m("trickery", 6, "Swap Places with Your Double", "Step to the other lane "
                        "with no parting swing"),
    # --- Druid --------------------------------------------------------------------------------
    "leave_shape": _m("Druid", 2, "Back to Your Own Shape", "Leave your beast form"),
    "moonlight_step": _m("moon", 10, "Moonlight Step", "Step to the other lane with no parting "
                         "swing, with advantage on your next attack", cost=(("moon_step", 1),)),
    "lands_aid": _m("land", 3, "Land's Aid", "Thorns and flowers: two foes take necrotic damage, "
                    "half on a Constitution save, and a friend heals as much", "enemy", "action",
                    SHAPE),
    "natures_sanctuary": _m("land", 14, "Nature's Sanctuary", "Spectral trees shelter the party: "
                            "+2 AC for the fight, and your land's resistance", "party", "action",
                            SHAPE),
    "wrath_of_the_sea": _m("sea", 3, "Wrath of the Sea", "Spray and wind surround you for the "
                           "fight and strike a foe", "enemy", cost=SHAPE),
    "sea_wave": _m("sea", 3, "The Sea Strikes Again", "A foe makes a Constitution save, or takes "
                   "cold damage and is thrown to the back lane", "enemy"),
    "starry_archer": _m("stars", 3, "Starry Form: Archer", "Shoot a bolt of starlight now, and as "
                        "a bonus action each turn", "enemy", cost=SHAPE),
    "starry_chalice": _m("stars", 3, "Starry Form: Chalice", "Your healing with a slot heals "
                         "someone else as well", cost=SHAPE),
    "starry_dragon": _m("stars", 3, "Starry Form: Dragon", "Your hold on spells hardly ever "
                        "breaks", cost=SHAPE),
    "starry_arrow": _m("stars", 3, "Bolt of Starlight", "The Archer shoots again", "enemy"),
    "turn_archer": _m("stars", 10, "Turn to the Archer", "Change your constellation", pace="free"),
    "turn_chalice": _m("stars", 10, "Turn to the Chalice", "Change your constellation",
                       pace="free"),
    "turn_dragon": _m("stars", 10, "Turn to the Dragon", "Change your constellation, and fly",
                      pace="free"),
    # --- Sorcerer -----------------------------------------------------------------------------
    "take_wing": _m("draconic", 3, "Fly to the Other Lane", "No parting swing, and it costs no "
                    "action", pace="free", also=("aberrant", "sea", "stars", "wild_magic")),
    "dragon_wings": _m("draconic", 14, "Dragon Wings", "Fly for the fight: no parting swings, and "
                       "you change lanes for free", cost=(("wings", 1),), or_else=_points(3)),
    "dragon_companion": _m("draconic", 18, "Dragon Companion", "A dragon spirit joins the fight",
                           pace="action", cost=(("dragon", 1),)),
    "tides_of_chaos": _m("wild_magic", 3, "Tides of Chaos", "Advantage on your next attack. The "
                         "next spell you cast with a slot then surges for certain", pace="free",
                         cost=(("tides", 1),)),
    "tamed_surge": _m("wild_magic", 18, "Tamed Surge", "Call the surge that helps most",
                      cost=(("tamed", 1),)),
    "revelation": _m("aberrant", 14, "Revelation in Flesh", "Change your body for the fight: no "
                     "parting swings, and you change lanes for free", cost=_points(1)),
    "implosion": _m("aberrant", 18, "Warping Implosion", "Space folds: foes in the front line take "
                    "3d10 force, half on a Strength save, and you're in the back lane", "enemies",
                    "action", (("implosion", 1),), _points(5)),
    "bastion_of_law": _m("clockwork", 6, "Bastion of Law", "Up to 5 sorcery points: a friend gets "
                         "a ward of as many d8s that soaks up damage", "ally", "action",
                         _points(1)),
    "trance_of_order": _m("clockwork", 14, "Trance of Order", "For the fight, nobody has advantage "
                          "against you, and your spell attacks never roll under 10",
                          cost=(("trance", 1),), or_else=_points(5)),
    "cavalcade": _m("clockwork", 18, "Clockwork Cavalcade", "Spirits of order share out 100 HP "
                    "and end poison, fear and paralysis", "party", "action",
                    (("cavalcade", 1),), _points(7)),
    # --- Warlock ------------------------------------------------------------------------------
    "hurl_through_hell": _m("fiend", 14, "Hurl Through Hell", "Your next hit sends the foe through "
                            "the lower planes: a Charisma save or 8d10 psychic, and it loses its "
                            "turn", pace="free", cost=(("hurl", 1),)),
    "refreshing_step": _m("archfey", 3, "Refreshing Step", "Misty Step without a slot, and 1d10 "
                          "temporary HP", cost=(("fey_steps", 1),)),
    "taunting_step": _m("archfey", 3, "Taunting Step", "Misty Step without a slot, and foes in "
                        "the front line make a Wisdom save or have disadvantage against anyone "
                        "but you until your next turn", cost=(("fey_steps", 1),)),
    "disappearing_step": _m("archfey", 6, "Disappearing Step", "Misty Step without a slot, and "
                            "nobody sees you until your next turn or your next attack",
                            cost=(("fey_steps", 1),)),
    "dreadful_step": _m("archfey", 6, "Dreadful Step", "Misty Step without a slot, and foes in the "
                        "front line make a Wisdom save or take 2d10 psychic damage",
                        cost=(("fey_steps", 1),)),
    "healing_light": _m("celestial", 3, "Healing Light", "Heal a friend with your d6s", "ally",
                        cost=(("healing_light", 1),)),
    "clairvoyant_combatant": _m("great_old_one", 6, "Clairvoyant Combatant", "Reach into a foe's "
                                "mind: a Wisdom save, or for the fight it has disadvantage against "
                                "you and you have advantage against it", "enemy",
                                cost=(("clairvoyant", 1),)),
    "create_thrall": _m("great_old_one", 14, "Create Thrall", "An aberrant spirit joins the fight",
                        pace="action", cost=(("thrall", 1),)),
    # --- Wizard -------------------------------------------------------------------------------
    "overchannel": _m("evocation", 14, "Overchannel", "Your next damage spell from a slot of level "
                      "5 or lower does the most it can", pace="free"),
    "portent": _m("divination", 3, "Portent", "You've seen this foe's next save", "enemy", "free"),
    "phantasmal_creature": _m("illusion", 6, "Phantasmal Creature", "A phantom beast joins the "
                              "fight", pace="action", cost=(("phantasm", 1),)),
}  # fmt: skip

# Maneuvers a Battle Master chooses from. The last three go off by themselves when they help.
MANEUVERS: dict[str, tuple[str, str]] = {
    **{
        key: (move.label, move.blurb)
        for key, move in MOVES.items()
        if move.path == "battle_master" and move.level == 3
    },
    "precision_attack": ("Precision Attack", "By itself: a superiority die on an attack roll that "
                         "only just misses"),
    "parry": ("Parry", "By itself, once a round: a superiority die + your Strength or Dexterity "
              "bonus off a melee blow"),
    "riposte": ("Riposte", "By itself, once a round: strike back at a foe whose melee attack "
                "misses you, with a superiority die more damage"),
}  # fmt: skip
BRUTAL = frozenset(key for key in MOVES if key.startswith("brutal_"))
METAMAGIC = frozenset(
    {"quickened_spell", "heightened_spell", "twinned_spell", "empowered_spell"}
)  # fmt: skip
# What each effect of a Cunning Strike costs in Sneak Attack dice.
CUNNING: dict[str, tuple[str, int]] = {
    "cunning_trip": ("Trip", 1), "cunning_poison": ("Poison", 1), "cunning_withdraw":
    ("Withdraw", 1), "cunning_stealth": ("Stay hidden", 1), "cunning_daze": ("Daze", 2),
    "cunning_obscure": ("Obscure", 3), "cunning_knock_out": ("Knock Out", 6),
}  # fmt: skip
CLASS_NAMES = frozenset(
    {"Barbarian", "Bard", "Cleric", "Druid", "Fighter", "Monk", "Paladin", "Ranger", "Rogue",
     "Sorcerer", "Warlock", "Wizard"}
)  # fmt: skip
STRIKES = frozenset(key for key, move in MOVES.items() if move.pace == "strike")
FREE_MOVES = frozenset(key for key, move in MOVES.items() if move.pace == "free")
BONUS_MOVES = frozenset(key for key, move in MOVES.items() if move.pace == "bonus")


def move_actions() -> dict[str, dict[str, object]]:
    """The moves as entries for the catalogue of fight actions."""
    return {
        key: {
            "label": move.label,
            "kind": "attack" if move.pace == "strike" else "path",
            "target": move.target,
            "blurb": move.blurb,
            "min_level": move.level,
            **({"range": "any"} if move.far and move.pace != "strike" else {}),
        }
        for key, move in MOVES.items()
    }


def moves_of(
    path: str | None, level: int, klass: str = "", folk: str = "", feats: Iterable[str] = ()
) -> list[str]:  # fmt: skip
    """What a path teaches by this level, and what the class, the folk and feats do the same way."""
    owners = {path, klass, folk or None, *feats}
    return [
        key for key, move in MOVES.items()
        if level >= move.level and owners & {move.path, *move.also}
    ]  # fmt: skip

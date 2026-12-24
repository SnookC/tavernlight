"""The moves paths add to the fight panel: what they're called, who they're aimed at, what they
cost. What they do is in path_fights.py. Like spells.py, this is data the catalogue is built from,
so it imports nothing from the game.
"""

from __future__ import annotations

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


def moves_of(path: str | None, level: int, klass: str = "") -> list[str]:
    """What a path teaches by this level, and what the class itself does the same way."""
    return [
        key for key, move in MOVES.items()
        if level >= move.level and {path, klass} & {move.path, *move.also}
    ]  # fmt: skip

"""The moves paths add to the fight panel: what they're called, who they're aimed at, what they
cost. What they do is in path_fights.py. Like spells.py, this is data the catalogue is built from,
so it imports nothing from the game.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    path: str
    level: int
    label: str
    blurb: str
    target: str = "self"  # self, ally, party, enemy, enemies
    pace: str = "bonus"  # bonus, action, free, or strike: a weapon attack with something extra
    cost: tuple[tuple[str, int], ...] = ()  # (pool, how much), see path_pools.py
    or_else: tuple[tuple[str, int], ...] = ()  # what it costs once that pool is empty
    far: bool = True


def _m(*args, **more) -> Move:
    return Move(*args, **more)


DIE = (("superiority", 1),)
PSI = (("psi", 1),)
RAGE = (("rage", 1),)
OATH = (("channel", 1),)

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


def moves_of(path: str | None, level: int) -> list[str]:
    return [key for key, move in MOVES.items() if move.path == path and level >= move.level]

"""Plain-words descriptions of actions and spells, built from the engine's own definitions."""

from __future__ import annotations

from dndllm26.game.catalog import COMBAT_ACTIONS
from dndllm26.game.flasks import FLASKS
from dndllm26.game.spells import CLASS_LETTERS, SPELLS, again_action

_ORDINAL = {1: "1st", 2: "2nd", 3: "3rd"}
_CONDITIONS = {
    "dodging": "dodging (attacks against you have disadvantage)",
    "blessed": "blessed (+1d4 to attacks and saving throws)",
    "inspired": "inspired (a die to add when a roll falls short)",
    "shielded": "shielded (+5 defense)",
    "mage_armor": "protected by mage armor (defense at least 13 + Dex)",
    "surging": "surging (an extra action this turn)",
    "hindered": "hindered (disadvantage on its attacks)",
    "exposed": "outlined in light (attacks against it have advantage)",
    "marked": "marked (takes extra damage from you)",
    "restrained": "restrained (its attacks have disadvantage, attacks against it advantage)",
    "asleep": "asleep",
    "sleeping": "asleep (loses its turns until hurt)",
    "entranced": "lost in a pattern of colours (loses its turns until hurt or shaken)",
    "confused": "confused (may waste its turn or strike a friend)",
    "hasted": "quickened (+2 defense and one more weapon attack a turn)",
}
_NOTES = {
    "reckless_attack": " Rolled with advantage, but foes have advantage against you until your next turn.",
    "fey_presence": " Recharges on a short rest.",
    "action_surge": " Costs nothing itself: you then take two actions this turn.",
    "move_lane": " Stepping back out of the front line lets a foe there take a parting swing.",
    "cunning_action": " Slips away without drawing a parting swing.",
    "wild_shape": " A wolf, then a black bear from level 4 and a brown bear from level 8.",
}
_TARGETS = {
    "enemy": "an enemy",
    "ally": "an ally",
    "self": "yourself",
    "party": "the whole party",
    "enemies": "every enemy",
}


def describe_spell(key: str) -> str:
    """A spell in plain words: its level, what it does, its numbers and who can learn it."""
    from dndllm26.game.spell_effects import spell_line

    spell = SPELLS[key]
    rank = (
        "Cantrip"
        if not spell.level
        else f"{_ORDINAL.get(spell.level, f'{spell.level}th')}-level spell"
    )
    speed = " · bonus action" if spell.bonus else " · reaction" if spell.reaction else ""
    grows = ""
    if spell.up or spell.more:
        grows = " Stronger from a higher slot."
    elif not spell.level and spell.dice:
        grows = " Stronger at levels 5, 11 and 17."
    lists = ", ".join(name for name, letter in CLASS_LETTERS.items() if letter in spell.classes)
    return f"{rank}{speed}. {spell_line(key, 1)}.{grows} ({lists})"


def describe_action(key: str) -> str:
    entry = COMBAT_ACTIONS.get(key)
    if entry is None:
        return ""
    if key in SPELLS or again_action(key):
        return describe_spell(again_action(key) or key)
    kind = entry["kind"]
    target = _TARGETS.get(str(entry.get("target")), "")
    reach = " at any range" if entry.get("range") == "any" else ""
    if kind == "attack":
        effect = f"Attack {target}{reach}: {entry.get('damage', '?')} damage."
        if entry.get("condition"):
            state = _CONDITIONS.get(str(entry["condition"]), str(entry["condition"]))
            effect = effect.rstrip(".") + f", and the target is {state}."
    elif kind == "auto_damage" and key in FLASKS:
        effect = f"{target.capitalize()}{reach} makes a Dexterity save or takes {entry['damage']} damage."
        if entry.get("condition"):
            state = _CONDITIONS.get(str(entry["condition"]), str(entry["condition"]))
            effect = effect.rstrip(".") + f" and is {state}."
    elif kind == "auto_damage":
        effect = f"Never misses {target}{reach}: {entry['damage']} damage."
    elif kind == "area_damage":
        effect = f"Damage every enemy{reach}: {entry['damage']}."
    elif kind == "heal":
        effect = f"Heal {target}: {str(entry['effect']).lstrip('=')} HP."
    elif kind == "condition":
        state = _CONDITIONS.get(str(entry.get("condition")), str(entry.get("condition")))
        if entry.get("target") == "party":
            effect = f"The whole party is {state}."
        elif entry.get("target") == "self":
            effect = f"You become {state}."
        else:
            effect = f"Make {target}{reach} {state}."
    elif kind == "move":
        effect = "Move to the other lane."
    elif kind == "check":
        effect = "Try to get away; a dice check decides."
    elif kind == "turn_undead":
        effect = "Undead foes that fail a Wisdom save flee the fight."
    elif kind == "hide":
        effect = (
            "Roll Stealth against 13. If you slip out of sight, foes look for someone else and "
            "your next attack has advantage."
        )
    elif kind == "death_save":
        effect = "At 0 HP: roll to cling to life."
    else:
        effect = str(entry.get("label", key))
    if key == "breath_weapon":
        effect = effect.rstrip(".") + " (a foe that makes its save takes half)."
    if int(entry.get("min_level") or 1) > 1:
        effect = effect.rstrip(".") + f" (from level {entry['min_level']})."
    from dndllm26.game.catalog import USES_BY_LEVEL

    grows = key in USES_BY_LEVEL or key == "flurry_of_blows" or bool(entry.get("uses_pool"))
    from dndllm26.game.catalog import uses_at

    pool = str(entry.get("uses_pool") or key)
    first = uses_at(pool, int(entry.get("min_level") or 1)) or 0
    shared = f" (shared with {COMBAT_ACTIONS[pool]['label']})" if entry.get("uses_pool") else ""
    uses = (
        f" {first} use{'s' if first > 1 else ''} per rest{shared}"
        + (", more as you level." if grows else ".")
        if entry.get("uses")
        else ""
    )
    if key == "shove":
        return (
            "Athletics check to knock a foe prone (DC 10 + its toughness): until it gets up on its "
            "turn, everyone hits it more easily and a rogue gets a Sneak Attack opening. Too-big "
            "foes like giants, trolls and dragons can't be shoved."
        )
    if key == "offhand_attack":
        return (
            "With a light weapon in each hand, swing the second one as a bonus action: you still "
            "get your action. Its damage gets no ability bonus. Needs two light melee weapons, "
            "like a shortsword and a dagger, or two daggers."
        )
    if key == "patient_defense":
        return "Dodge as a bonus action: attacks against you are harder until your next turn."
    if key == "step_of_the_wind":
        return (
            "Change lane as a bonus action, quick enough that no foe gets a parting swing at you."
        )
    if key == "steady_aim":
        return (
            "Take careful aim as a bonus action: your next weapon attack this fight has advantage, "
            "which also opens up a Sneak Attack."
        )
    if key == "surrender":
        return (
            "Against people (not beasts or monsters), yield instead of fighting on: the fight ends "
            "and the party is taken captive, unhurt. What happens next is up to your captors, and "
            "to you: talk, bargain, wait or escape."
        )
    if key == "study":
        return (
            "Spend your action recalling what you know of a foe (Religion for the undead, History "
            "for people, Nature for beasts, Arcana for the rest; DC 12, or 15 for great foes). "
            "Success tells you its toughness, armour, how hard it hits and its tricks, and it goes "
            "into your Foes faced notes."
        )
    if key == "help":
        return (
            "Spend your action distracting a foe you're fighting: the next attack a companion "
            "makes against it has advantage."
        )
    if key == "hide":
        return (
            "From the back lane, spend your action on a Stealth check (DC 15) to slip out of "
            "sight: foes find it hard to target you, and your next attack strikes from hiding "
            "(a rogue's Sneak Attack opening). Attacking or casting gives you away."
        )
    if key == "disengage":
        return (
            "Spend your action backing carefully out of the front line to the back lane: foes "
            "there don't get a parting swing at you, as they would if you just Changed Lane."
        )
    if key == "grapple":
        return (
            "Athletics check to grab a foe (DC 10 + its toughness). While you hold it, it has to "
            "fight you and can't run: if its side breaks, it is taken captive. It pulls against "
            "your grip each turn, and lets go if you fall or step back. Huge foes can't be held."
        )
    if key == "lay_on_hands":
        return (
            "Heal an ally from a pool of 5 HP per paladin level: it gives exactly what's needed "
            "and the rest stays in the pool until a long rest."
        )
    if key == "sneak_attack":
        return (
            "Attack an enemy with your weapon and add 1d6 sneak damage (1d6 more every two "
            "levels). Only when you have advantage (hidden, a Vex set-up, a foe that's down or "
            "held) or another hero stands in the front line beside the foe."
        )
    if key in {"cunning_trip", "cunning_withdraw", "cunning_poison"}:
        trade = {
            "cunning_trip": "the foe makes a Dexterity save or falls prone (not huge foes)",
            "cunning_withdraw": "you slip back to the back lane afterwards, with no parting swing",
            "cunning_poison": "the foe makes a Constitution save or is poisoned, disadvantage on its "
            "attacks for the rest of the fight (you need a poisoner's kit)",
        }[key]
        return (
            "A Sneak Attack that trades 1d6 of the sneak damage for a trick: "
            f"{trade}. Needs the same opening as a Sneak Attack."
        )
    return f"{effect}{uses}{_NOTES.get(key, '')}"


def all_action_help() -> dict[str, dict[str, str]]:
    return {
        key: {"label": str(entry.get("label", key)), "summary": describe_action(key)}
        for key, entry in COMBAT_ACTIONS.items()
    }

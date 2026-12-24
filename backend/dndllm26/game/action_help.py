"""Plain-words descriptions of actions and spells, built from the engine's own definitions."""

from __future__ import annotations

from dndllm26.game.catalog import COMBAT_ACTIONS
from dndllm26.game.spellcasting import CANTRIPS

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
    "sleeping": "asleep or dazed (loses its turns until hurt)",
    "confused": "confused (may waste its turn or strike a friend)",
    "hasted": "quickened (+2 defense and one more weapon attack a turn)",
}
_NOTES = {
    "reckless_attack": " Rolled with advantage, but foes have advantage against you until your next turn.",
    "hypnotic_pattern": " Each foe may shake it off with a save; a hit wakes it.",
    "fey_presence": " Recharges on a short rest.",
    "action_surge": " Costs nothing itself: you then take two actions this turn.",
    "move_lane": " Stepping back out of the front line lets a foe there take a parting swing.",
    "cunning_action": " Slips away without drawing a parting swing.",
    "sleep": " Only works on a foe with about 22 HP or less left (5d8). It sleeps until it is hurt or a friend shakes it awake, and a blow struck up close at a sleeper is a critical hit.",
    "web": " The foe may jump clear with a save. Once stuck, it can spend its turn tearing free.",
    "confusion": " Each foe rolls a d10 on its turn: 1 to 6 it does nothing, 7 or 8 it swings at whoever is nearest. A save each turn clears its head.",
    "faerie_fire": " Each foe may dodge it with a save.",
    "hold_person": " People only (not beasts or monsters); a held foe loses its turns, is hit "
    "with advantage (and critically up close), and tries to break free each turn.",
    "wild_shape": " A wolf, then a black bear from level 4 and a brown bear from level 8.",
}
_TARGETS = {
    "enemy": "an enemy",
    "ally": "an ally",
    "self": "yourself",
    "party": "the whole party",
    "enemies": "every enemy",
}


def _save_negates() -> frozenset[str]:
    from dndllm26.game.combat import SAVE_NEGATES

    return SAVE_NEGATES


def _half_on_save() -> frozenset[str]:
    from dndllm26.game.combat import HALF_ON_SAVE

    return HALF_ON_SAVE


def describe_action(key: str) -> str:
    entry = COMBAT_ACTIONS.get(key)
    if entry is None:
        return ""
    kind = entry["kind"]
    target = _TARGETS.get(str(entry.get("target")), "")
    reach = " at any range" if entry.get("range") == "any" else ""
    if kind == "attack":
        effect = f"Attack {target}{reach}: {entry.get('damage', '?')} damage."
        if entry.get("condition"):
            state = _CONDITIONS.get(str(entry["condition"]), str(entry["condition"]))
            effect = effect.rstrip(".") + f", and the target is {state}."
    elif kind == "auto_damage" and key in _save_negates():
        ability = "Wisdom" if key == "vicious_mockery" else "Dexterity"
        effect = f"{target.capitalize()}{reach} makes a {ability} save or takes {entry['damage']} damage."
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
    if key in _half_on_save():
        effect = effect.rstrip(".") + " (a foe that makes its save takes half)."
    level = int(entry.get("spell_level") or 0)
    prefix = (
        "Cantrip. "
        if key in CANTRIPS
        else f"{_ORDINAL.get(level, f'{level}th')}-level spell"
        + (f" (from level {entry['min_level']})" if int(entry.get("min_level") or 1) > 1 else "")
        + ". "
        if level
        else ""
    )
    if not level and int(entry.get("min_level") or 1) > 1:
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
    scaling = (
        " Two damage dice from level 5."
        if key in CANTRIPS and kind in {"attack", "auto_damage"}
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
    scaling += _NOTES.get(key, "")
    return f"{prefix}{effect}{uses}{scaling}"


def all_action_help() -> dict[str, dict[str, str]]:
    return {
        key: {"label": str(entry.get("label", key)), "summary": describe_action(key)}
        for key, entry in COMBAT_ACTIONS.items()
    }

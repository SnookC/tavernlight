"""What happens to a party that loses a fight: decided by who beat them, never a free rescue."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from typing import Literal

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Encounter, WorldState
from dndllm26.game.dice import roll_formula
from dndllm26.game.monsters import MONSTERS

Fate = Literal["killed", "captured", "robbed"]
FATE_BY_ENEMY: dict[str, Fate] = {
    "wolf": "killed",
    "skeleton": "killed",
    "ogre": "killed",
    "goblin": "captured",
    "cultist": "captured",
    "bandit": "robbed",
    "thug": "robbed",
    "guard": "captured",
    "hobgoblin": "captured",
    "bugbear": "captured",
    "kobold": "robbed",
    "orc": "killed",
    "zombie": "killed",
    "giant_spider": "killed",
    "specter": "killed",
    "shadow": "killed",
    "brown_bear": "killed",
    "boar": "killed",
    "lizardfolk": "captured",
    "hell_hound": "killed",
    "manticore": "killed",
    "wyvern": "killed",
    "gelatinous_cube": "killed",
    "basilisk": "killed",
    "giant_scorpion": "killed",
    "giant_rat": "killed",
    "dire_wolf": "killed",
    "owlbear": "killed",
    "wight": "killed",
    "troll": "killed",
    "hill_giant": "robbed",
    "young_dragon": "killed",
    "adult_dragon": "killed",
    "fire_giant": "killed",
    "gnoll": "killed",
    "ghoul": "killed",
    "harpy": "killed",
    "veteran": "captured",
    "gargoyle": "killed",
    "mimic": "killed",
    "minotaur": "killed",
    "mage": "captured",
    "priest": "captured",
    "werewolf": "killed",
    "vampire_spawn": "killed",
    "bandit_captain": "robbed",
    "ettin": "killed",
    "young_white_dragon": "killed",
    "young_blue_dragon": "killed",
    "young_green_dragon": "killed",
    "young_black_dragon": "killed",
    **{key: monster.fate for key, monster in MONSTERS.items()},
}
_SEVERITY = {"killed": 3, "captured": 2, "robbed": 1}
PLURAL = {
    "wolf": "wolves",
    "skeleton": "skeletons",
    "ogre": "ogres",
    "goblin": "goblins",
    "cultist": "cultists",
    "bandit": "bandits",
    "thug": "thugs",
    "guard": "guards",
    "hobgoblin": "hobgoblins",
    "bugbear": "bugbears",
    "kobold": "kobolds",
    "orc": "orcs",
    "zombie": "zombies",
    "giant_spider": "giant spiders",
    "specter": "specters",
    "shadow": "shadows",
    "brown_bear": "bears",
    "boar": "boars",
    "lizardfolk": "lizardfolk",
    "hell_hound": "hell hounds",
    "manticore": "manticores",
    "wyvern": "wyverns",
    "gelatinous_cube": "gelatinous cubes",
    "basilisk": "basilisks",
    "giant_scorpion": "giant scorpions",
    "giant_rat": "giant rats",
    "dire_wolf": "dire wolves",
    "owlbear": "owlbears",
    "wight": "wights",
    "troll": "trolls",
    "hill_giant": "hill giants",
    "young_dragon": "young dragons",
    "adult_dragon": "adult dragons",
    "fire_giant": "fire giants",
    "gnoll": "gnolls",
    "ghoul": "ghouls",
    "harpy": "harpies",
    "veteran": "veterans",
    "gargoyle": "gargoyles",
    "mimic": "mimics",
    "minotaur": "minotaurs",
    "mage": "mages",
    "priest": "priests",
    "werewolf": "werewolves",
    "vampire_spawn": "vampire spawn",
    "bandit_captain": "bandit captains",
    "ettin": "ettins",
    "young_white_dragon": "young white dragons",
    "young_blue_dragon": "young blue dragons",
    "young_green_dragon": "young green dragons",
    "young_black_dragon": "young black dragons",
    **{key: monster.plural for key, monster in MONSTERS.items()},
}


def _deadliest(keys: Iterable[str]) -> str:
    known = [key for key in keys if key in FATE_BY_ENEMY] or ["bandit"]
    return max(known, key=lambda key: _SEVERITY[FATE_BY_ENEMY[key]])


def fate_for(enemy_keys: Iterable[str]) -> Fate:
    return FATE_BY_ENEMY[_deadliest(enemy_keys)]


def survives_death_saves(combatant: Combatant) -> bool:
    """Roll the remaining death saves for someone left dying. True if they live."""
    if combatant.current_hp > 0 or combatant.death_successes >= 3:
        return True
    while combatant.death_successes < 3 and combatant.death_failures < 3:
        natural = roll_formula("1d20").rolls[0]
        if natural == 20:
            return True
        if natural == 1:
            combatant.death_failures += 2
        elif natural >= 10:
            combatant.death_successes += 1
        else:
            combatant.death_failures += 1
    return combatant.death_successes >= 3


def _carried_out(session: Session, combatants: Sequence[Combatant], events: list[str]) -> list[int]:
    """In one's own land there's always somebody who takes one by the feet: no captivity, and nothing stolen."""
    events.append("Your own people come and get you. Nobody's robbed, and nobody's left behind.")
    for combatant in combatants:
        character = (
            session.get(Character, combatant.character_id) if combatant.character_id else None
        )
        if combatant.side != "party" or character is None:
            continue
        hurt = sorted({*json.loads(character.conditions_json), "wounded"} - {"unconscious"})
        character.current_hp = combatant.current_hp = max(1, combatant.current_hp)
        character.conditions_json = combatant.conditions_json = json.dumps(hurt)
        combatant.death_successes = combatant.death_failures = 0
        session.add_all([character, combatant])
        events.append(f"{character.name} comes round on {character.current_hp} HP.")
    return []


def apply_defeat(session: Session, encounter: Encounter, events: list[str]) -> list[int]:
    """The party lost. Returns the ids of characters who died."""
    from dndllm26.game.combat import _clear_encounter_conditions, enemy_key
    from dndllm26.game.history import record_fallen

    combatants = list(
        session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    )
    key = _deadliest(enemy_key(item) for item in combatants if item.side == "enemy")
    fate = FATE_BY_ENEMY[key]
    from dndllm26.game.combat import ENEMIES

    lone = sum(1 for item in combatants if item.side == "enemy" and enemy_key(item) == key) == 1
    foes = str(ENEMIES.get(key, {}).get("name", key)).lower() if lone else PLURAL[key]
    some = (f"an {foes}" if foes[0] in "aeiou" else f"a {foes}") if lone else foes
    band = PLURAL[key]  # captors take you back to the rest of their kind
    encounter.status = "defeat"
    _clear_encounter_conditions(session, encounter)
    from dndllm26.game.realm.rule import among_their_own

    if among_their_own(session, encounter):
        return _carried_out(session, combatants, events)
    events.append(
        {
            "killed": f"The {foes} {'finishes' if lone else 'finish'} off the fallen.",
            "captured": f"The {foes} {'drags' if lone else 'drag'} the fallen away as captives.",
            "robbed": f"The {foes} {'strips' if lone else 'strip'} the fallen of everything and "
            f"{'leaves' if lone else 'leave'} them for dead.",
        }[fate]
    )
    dead: list[int] = []
    for combatant in combatants:
        if combatant.side != "party" or not combatant.character_id:
            continue
        character = session.get(Character, combatant.character_id)
        if character is None:
            continue
        if fate == "killed" or not survives_death_saves(combatant):
            cause = {
                "killed": f"Killed by {some}.",
                "captured": f"Died of wounds as a captive of the {band}.",
                "robbed": f"Robbed and left for dead by {some}.",
            }[fate]
            dead.append(character.id or 0)
            combatant.defeated = True
            session.add(combatant)
            record_fallen(session, character, cause)
            events.append(f"{character.name} dies.")
            continue
        conditions = set(json.loads(character.conditions_json))
        conditions.add("wounded")
        character.current_hp = combatant.current_hp = max(1, combatant.current_hp)
        character.conditions_json = combatant.conditions_json = json.dumps(sorted(conditions))
        character.inventory_json = "[]"
        combatant.death_successes = combatant.death_failures = 0
        session.add_all([character, combatant])
        events.append(f"{character.name} survives, wounded and stripped of their gear.")
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == encounter.campaign_id)
    ).first()
    if state and fate != "killed":
        if fate == "captured":
            state.current_location = f"Captive of the {band}"
            state.active_objective = f"Escape the {band}."
        else:
            state.active_objective = f"Recover from the ambush and track down the {band}."
        facts = list(json.loads(state.facts_json))
        facts.append(events[-1] if fate == "captured" else f"The {band} took everything we had.")
        state.facts_json = json.dumps(facts[-20:])
        session.add(state)
    session.add(encounter)
    session.flush()
    return dead

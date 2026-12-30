"""Creatures that serve a spellcaster: summoned for one fight while the spell is held, or raised and
bound beforehand and walking along until the magic runs out (2024 rules).

Whoever is raised is written down with the spell that keeps them (story_magic's list of what is at
work) and joins each fight. The ones that fall stay down."""

from __future__ import annotations

import json
from collections.abc import Sequence

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.allies import SPIRITS, _join, call_spirit, sheet_of
from dndllm26.game.casting import spell_numbers
from dndllm26.game.monsters import MONSTERS

# spell -> (what comes, how many from its own level, how many more for each level above).
RAISED = {"animate_dead": ("skeleton", 1, 2), "create_undead": ("ghoul", 3, 1)}
MOST_IN_A_FIGHT = 4  # more than this can't get at the foe, and nobody wants to wait for them
STEED = "find_steed"
SUMMONS = {
    "find_steed": "steed", "giant_insect": "insect", "animate_objects": "objects",
    "summon_dragon": "draconic_spirit",
}  # fmt: skip


def raised_by(key: str, slot: int, level: int) -> int:
    """How many the casting makes: two more skeletons for each slot above the 3rd, a ghoul more
    for each above the 6th."""
    if key == STEED:
        return 1
    _kind, first, more = RAISED[key]
    return first + more * max(0, slot - level)


def summon(
    session: Session, caster: Combatant, character: Character, key: str, slot: int
) -> Combatant:
    """The spirit or the swarm steps out and fights. It goes when the spell does."""
    encounter = session.get(Encounter, caster.encounter_id)
    assert encounter is not None
    ally = call_spirit(session, encounter, character, caster, SUMMONS[key], slot=slot)
    sheet = sheet_of(ally)
    sheet["called_by"] = key
    if key == "animate_objects":
        many = max(1, spell_numbers(character)[2])
        sheet["swings"] = many
        ally.max_hp = ally.current_hp = 10 * many
    ally.resources_json = json.dumps(sheet)
    session.add(ally)
    return ally


def dismiss(caster: Combatant, key: str, everyone: Sequence[Combatant], events: list[str]) -> None:
    """The spell is no longer held, and what it brought goes back where it came from."""
    for item in everyone:
        sheet = sheet_of(item)
        if (
            item.character_id is None and sheet.get("called_by") == key
            and sheet.get("of") == caster.id and not item.defeated
        ):  # fmt: skip
            item.current_hp, item.defeated = 0, True
            events.append(f"{item.name} is gone with the spell.")


def bring_servants(
    session: Session, campaign_id: int, encounter: Encounter, fighters: Sequence[Combatant]
) -> None:
    """The steed, the raised dead, a golem or a sworn knight walk into the fight beside whoever keeps
    them."""
    from dndllm26.game.combat import ENEMIES
    from dndllm26.game.curios import retinue
    from dndllm26.game.story_magic import at_work
    from dndllm26.game.upcast import merge_dice

    by_hero = {item.character_id: item for item in fighters if item.character_id}
    for character_id, master in by_hero.items():
        character = session.get(Character, character_id)
        for one in retinue(character) if character is not None else []:
            facts, more = ENEMIES[one["creature"]], MONSTERS[one["creature"]].rider
            hp, damage = int(facts["hp"]), str(facts["damage"])
            _join(
                session, encounter, master, name=one["name"], hp=hp, most=hp, ac=int(facts["ac"]),
                attack=int(facts["attack"]), damage=merge_dice(damage, more[0]) if more else damage,
                sheet={
                    "creature": one["creature"], "swings": int(facts.get("attacks", 1)),
                    "deals": more[1] if more else "slashing", "serves": one["name"],
                },
            )  # fmt: skip
    for entry in at_work(session, campaign_id):
        key, master = entry["key"], by_hero.get(entry["caster"].id)
        if master is None or key not in {STEED, *RAISED}:
            continue
        if key == STEED:
            ally = call_spirit(
                session, encounter, entry["caster"], master, "steed", slot=entry.get("slot", 2)
            )
            ally.resources_json = json.dumps({**sheet_of(ally), "servant": key})
            session.add(ally)
            continue
        facts = ENEMIES[RAISED[key][0]]
        count = min(MOST_IN_A_FIGHT, int(entry.get("count", 1)))
        for number in range(1, count + 1):
            name = f"{entry['caster'].name}'s {str(facts['name']).lower()}"
            _join(
                session, encounter, master, name=f"{name} {number}" if count > 1 else name,
                hp=int(facts["hp"]), most=int(facts["hp"]), ac=int(facts["ac"]),
                attack=int(facts["attack"]), damage=str(facts["damage"]),
                sheet={"creature": RAISED[key][0], "swings": 1, "deals": "slashing", "servant": key},
            )  # fmt: skip


def count_servants(session: Session, everyone: Sequence[Combatant]) -> None:
    """After a fight: whoever fell in it is no longer in anybody's service."""
    from dndllm26.game.story_magic import AT_WORK

    lost: dict[tuple[int, str], int] = {}
    for item in everyone:
        sheet = sheet_of(item)
        if sheet.get("servant") and (item.defeated or item.current_hp <= 0):
            place = (int(sheet.get("of") or 0), str(sheet["servant"]))
            lost[place] = lost.get(place, 0) + 1
    for (master_id, key), gone in lost.items():
        master = next((one for one in everyone if one.id == master_id), None)
        character = session.get(Character, master.character_id) if master else None
        if master is None or character is None:
            continue
        for holder in (master, character):
            own = json.loads(holder.resources_json or "{}")
            kept = []
            for entry in own.get(AT_WORK, []):
                if entry.get("key") == key:
                    left = int(entry.get("count", 1)) - gone
                    if left <= 0:
                        continue
                    entry = {**entry, "count": left}
                kept.append(entry)
            own[AT_WORK] = kept
            holder.resources_json = json.dumps(own)
            session.add(holder)


__all__ = ["RAISED", "SPIRITS", "STEED", "SUMMONS", "bring_servants", "count_servants", "dismiss",
           "raised_by", "summon"]  # fmt: skip

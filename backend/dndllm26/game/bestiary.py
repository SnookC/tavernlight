"""Foes faced: what the party has fought, and what they've learned by beating it twice."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, Encounter, GameEvent
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.monsters import MONSTERS, defence_line

KILLS_TO_KNOW = 2
TRAITS = {
    "troll": "Regenerates each turn unless burned by fire.",
    "zombie": "Hard to put down: only a critical hit is sure to finish one.",
    "wolf": "Hunts in packs, and drags down whatever it bites.",
    "dire_wolf": "Hunts in packs, bites deep, and drags down whatever it bites.",
    "giant_spider": "Its bite burns with 2d6 venom, every time.",
    "specter": "Its touch drains life (lowers max HP until a long rest). Weapons of any kind do half.",
    "shadow": "Its touch chills (−2 to attacks this fight). Radiant light burns it twice over.",
    "brown_bear": "Two blows a turn, and whatever it claws goes down.",
    "boar": "Its first hit is a tusk charge for extra damage.",
    "lizardfolk": "Tough scales and a heavy club.",
    "hell_hound": "Breathes fire over the party now and then.",
    "manticore": "Hangs back and hurls tail spikes.",
    "wyvern": "Its sting is the killer: 7d6 venom once a turn, and you're sick with it until its next turn.",
    "gelatinous_cube": "Engulfs what it hits (restrained), and fears nothing.",
    "basilisk": "Its gaze can stiffen you into stone (restrained) unless you resist, and its bite carries 2d6 venom.",
    "giant_scorpion": "Two claws and a sting a turn, with 2d10 venom in the sting.",
    "wight": "Two blows a turn, and the grave cold in them (1d8) takes your maximum HP until a long rest.",
    "kobold": "Fights in packs and slings stones past your front line at the weakest.",
    "goblin": "Shoots past your front line at whoever looks weakest.",
    "hill_giant": "Hurls rocks past your front line at whoever looks weakest.",
    "young_dragon": "Breathes fire over the whole party; a quick dodge halves it.",
    "adult_dragon": "A torrent of fire over the whole party, three blows a turn, and it shrugs off three spells.",
    "fire_giant": "Two greatsword blows a turn, each enough to fell a lesser hero.",
    "ghoul": "Its claws can paralyse (Constitution DC 10; elves are immune): you lose your turns until you shake it off.",
    "harpy": "Swoops past your front line at whoever looks weakest.",
    "gargoyle": "Two raking blows a turn from something that looked like a statue. Poison does nothing to it.",
    "mimic": "Whatever it hits sticks fast to it until they act.",
    "minotaur": "Its first hit of a fight is a charging gore for 2d6 extra damage, and its glaive burns with grave cold (3d6).",
    "mage": "Opens with a fireball over the whole party (a quick dodge halves it), then three bursts of magic a turn.",
    "priest": "Heals its hurt allies, twice a fight. Strike it first.",
    "werewolf": "Two savage blows a turn. In the light of day it's somebody's neighbour.",
    "vampire_spawn": "Two clawing blows a turn, and a bite that drinks your life (Constitution DC 14) and heals it.",
    "bandit_captain": "A seasoned leader who hits hard, and may surrender when the band breaks.",
    "ettin": "Two heads keep watch, so it can't be caught off guard, and its blows knock you flat.",
    "young_white_dragon": "Breathes freezing cold over the whole party (Constitution DC 15 for half).",
    "young_blue_dragon": "Breathes a line of lightning down your front rank.",
    "young_green_dragon": "Breathes poison over the whole party (Constitution DC 14 for half), and there's more in its bite.",
    "young_black_dragon": "Breathes a line of acid down your front rank.",
    **{key: monster.trait for key, monster in MONSTERS.items()},
}


def foes_faced(session: Session, campaign_id: int) -> list[dict[str, object]]:
    encounter_ids = session.exec(
        select(Encounter.id).where(Encounter.campaign_id == campaign_id)
    ).all()
    if not encounter_ids:
        return []
    tally: dict[str, dict[str, int]] = {}
    for foe in session.exec(
        select(Combatant).where(
            col(Combatant.encounter_id).in_(encounter_ids), Combatant.side == "enemy"
        )
    ).all():
        resources = json.loads(foe.resources_json or "{}")
        key = str(resources.get("enemy_key") or "")
        if key not in ENEMIES:
            continue
        row = tally.setdefault(key, {"met": 0, "defeated": 0, "fled": 0, "surrendered": 0})
        row["met"] += 1
        if resources.get("fled"):
            row["fled"] += 1
        elif resources.get("surrendered"):
            row["surrendered"] += 1
        elif foe.defeated:
            row["defeated"] += 1
    studied = {
        str(json.loads(payload).get("enemy_key"))
        for payload in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == "foe_studied"
            )
        ).all()
    }
    rows: list[dict[str, object]] = []
    for key, row in sorted(tally.items(), key=lambda item: (-item[1]["met"], item[0])):
        stats = ENEMIES[key]
        known = (
            f"About {stats['hp']} HP, AC {stats['ac']}, hits for {stats['damage']}"
            if row["defeated"] >= KILLS_TO_KNOW or key in studied
            else ""
        )
        if key in TRAITS and row["met"]:
            known = f"{known}. {TRAITS[key]}".lstrip(". ")
        if known and (row["defeated"] >= KILLS_TO_KNOW or key in studied):
            known = f"{known.rstrip('.')}. {defence_line(key)}".strip()
        rows.append({"name": stats["name"], **row, "known": known})
    return rows

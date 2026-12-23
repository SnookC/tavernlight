"""Expertise (rogue 1/6, bard 3/10) doubles proficiency in two skills; a bard's Jack of All Trades
adds half proficiency to everything else."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.skills import expertise_skills, skill_bonus


def _hero(klass: str, level: int, skills: list[str], **scores: int) -> Character:
    base = {"strength": 10, "dexterity": 16, "constitution": 10, "intelligence": 12,
            "wisdom": 14, "charisma": 14, **scores}  # fmt: skip
    return Character(campaign_id=1, name="H", ancestry="Human", character_class=klass, level=level,
                     skills_json=json.dumps(skills), **base)  # fmt: skip


def test_rogues_pick_stealth_and_perception_first() -> None:
    rogue = _hero("Rogue", 1, ["Investigation", "Perception", "Stealth"])
    assert expertise_skills(rogue) == ["Stealth", "Perception"]
    assert skill_bonus(rogue, "Stealth") == 3 + 2 * 2
    assert skill_bonus(rogue, "Investigation") == 1 + 2
    assert skill_bonus(rogue, "Athletics") == 0
    assert (
        len(expertise_skills(_hero("Rogue", 6, ["Stealth", "Perception", "Acrobatics", "Insight"])))
        == 4
    )


def test_bards_get_expertise_at_three_and_jack_of_all_trades_at_two() -> None:
    bard = _hero("Bard", 2, ["Persuasion", "Performance", "Insight"])
    assert expertise_skills(bard) == []
    assert skill_bonus(bard, "Athletics") == 0 + 1  # half of +2
    bard3 = _hero("Bard", 3, ["Persuasion", "Performance", "Insight"])
    assert expertise_skills(bard3) == ["Persuasion", "Performance"]
    assert skill_bonus(bard3, "Persuasion") == 2 + 4


def test_others_are_unchanged() -> None:
    fighter = _hero("Fighter", 5, ["Athletics"], strength=16)
    assert expertise_skills(fighter) == []
    assert skill_bonus(fighter, "Athletics") == 3 + 3


def test_thieves_tools_count_for_rogues_picking_locks() -> None:
    from dndllm26.game.skills import tool_bonus

    rogue = _hero("Rogue", 1, ["Stealth"])
    rogue.inventory_json = json.dumps(["shortbow", "lockpicks"])
    assert tool_bonus(rogue, "Sleight of Hand", "I pick the lock on the door.") == 2
    assert tool_bonus(rogue, "Thieves' Tools", "I disarm the trap.") == 2
    assert tool_bonus(rogue, "Stealth", "I sneak past.") == 0
    rogue.inventory_json = json.dumps(["shortbow"])
    assert tool_bonus(rogue, "Sleight of Hand", "I pick the lock on the door.") == 0  # no tools
    fighter = _hero("Fighter", 1, [])
    fighter.inventory_json = json.dumps(["thieves' tools"])
    assert tool_bonus(fighter, "Sleight of Hand", "I pick the lock.") == 0  # not trained

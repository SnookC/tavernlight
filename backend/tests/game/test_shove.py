"""Shove: an Athletics check to knock a foe prone, opening it up for everyone."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    shove_dc,
)
from tests.game.test_barbarian_paladin import _fight


def _foe(key: str) -> Combatant:
    return Combatant(encounter_id=1, name=key, side="enemy", initiative=1, max_hp=10, current_hp=10,
                     armor_class=12, resources_json=json.dumps({"enemy_key": key}))  # fmt: skip


def test_the_dc_follows_the_foes_toughness() -> None:
    """10 + the better of the foe's Strength and Dexterity saves: it slips or braces, its choice."""
    assert shove_dc(_foe("goblin")) == 12  # nimble: Dex +2
    assert shove_dc(_foe("veteran")) == 13  # strong: Str +3
    assert shove_dc(_foe("zombie")) == 11  # Str +1, clumsy Dex -2
    assert shove_dc(_foe("ogre")) == 14  # one size larger than a hero: it can be done
    assert shove_dc(_foe("hill_giant")) is None  # far too big to shove


def test_a_fighter_shoves_a_bandit_down(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=1)
        detail = encounter_detail(session, encounter.campaign_id)
        shove = next(a for a in detail["legal_actions"] if a["id"] == "shove")
        assert shove["requires_target"] is True
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="shove-it",
            action_id="shove",
            target_id=foe["id"],
            destination_lane=None,
        )
        assert pending.dc == 11 and pending.formula.startswith("1d20")
        roll = DiceRoll(
            campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
            rolls_json="[15]", total=18, dc=pending.dc, outcome="success", reason=pending.reason,
        )  # fmt: skip
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
    assert any("knocks" in e and "prone" in e for e in events)

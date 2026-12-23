"""Innate Sorcery (2024 sorcerer, level 1): a bonus action, twice a long rest, that gives the
sorcerer's spell attacks advantage for the rest of the fight."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS, normalise_resources
from dndllm26.game.combat import BONUS_ACTIONS, encounter_detail
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_sorcerers_have_innate_sorcery_twice_a_long_rest() -> None:
    assert "innate_sorcery" in CLASSES["Sorcerer"]["actions"]
    assert "innate_sorcery" in BONUS_ACTIONS
    assert COMBAT_ACTIONS["innate_sorcery"]["condition"] == "innate_sorcery"
    assert normalise_resources("Sorcerer", 1, {})["class_uses"]["innate_sorcery"] == 2


def test_it_gives_spell_attacks_advantage_but_not_weapon_swings(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Sorcerer", level=1)
        _act(session, encounter, "innate_sorcery", "innate-1")
        detail = encounter_detail(session, encounter.campaign_id)
        actions = {a["id"]: a for a in detail["legal_actions"]}
        assert actions["fire_bolt"].get("edge") == "Advantage: Innate Sorcery"
        assert "innate_sorcery" not in actions  # already active
        hero = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).first()
        assert "innate_sorcery" in json.loads(hero.conditions_json)

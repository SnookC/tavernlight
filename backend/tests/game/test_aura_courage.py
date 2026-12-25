"""Aura of Courage (paladin 10): the party can't be frightened while the paladin stands.
Empowered Strikes (monk 6): unarmed blows count as magical against stony hides."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.game.harm import apply_harm
from tests.game.test_harm import _party, _update


def test_a_high_level_paladin_keeps_fear_away(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.character_class, hero.level = "Paladin", 10
        session.add(hero)
        session.commit()
        apply_harm(session, campaign_id, _update(conditions_gained=("Ash: frightened",)))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == []
        hero.level = 9
        session.add(hero)
        session.commit()
        apply_harm(session, campaign_id, _update(conditions_gained=("Ash: frightened",)))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == ["frightened"]


def test_a_level_six_monk_strikes_with_force_where_flesh_wont_do(engine) -> None:
    from dndllm26.db.models import Character, Combatant
    from dndllm26.game.combat import _finest_edge

    ghost = Combatant(encounter_id=1, name="Ghost", side="enemy", initiative=1, max_hp=45,
                      current_hp=45, armor_class=11, resources_json='{"enemy_key": "ghost"}')  # fmt: skip
    monk = Character(campaign_id=1, name="Suri", character_class="Monk", level=5)
    fists = ("bludgeoning",)
    assert _finest_edge(monk, "flurry_of_blows", fists, ghost) == fists
    monk.level = 6
    assert _finest_edge(monk, "flurry_of_blows", fists, ghost) == ("force",)
    fighter = Character(campaign_id=1, name="Bo", character_class="Fighter", level=9)
    assert _finest_edge(fighter, "weapon_attack", fists, ghost) == fists

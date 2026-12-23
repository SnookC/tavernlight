"""Fighting in the dark: heroes without darkvision or a light take -2 to hit."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, WorldState
from dndllm26.game.combat import start_encounter
from dndllm26.game.darkness import is_dark, party_has_light
from tests.game.party import make_party, protagonist


def test_where_and_when_it_is_dark() -> None:
    assert is_dark("Wave Echo Cave", "morning")
    assert is_dark("The King's Road", "night")
    assert not is_dark("The King's Road", "afternoon")
    assert not is_dark("The Stonehill Inn", "night")


def test_a_torch_or_lantern_is_enough() -> None:
    assert party_has_light([["rope", "torch"]])
    assert party_has_light([["hooded lantern"], []])
    assert not party_has_light([["rope"], ["dagger"]])


def _dark_fight(session, inventory, ancestry="Human"):
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps(inventory)
    hero.ancestry = ancestry
    session.add(hero)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state.current_location = "The Old Mine"
    session.add(state)
    session.commit()
    encounter = start_encounter(session, campaign_id, ["bandit"])
    session.commit()
    me = session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).one()
    return json.loads(me.conditions_json)


def test_heroes_in_the_dark_without_light_fight_half_blind(engine) -> None:
    with Session(engine) as session:
        assert "in_darkness" in _dark_fight(session, ["rope"])
    with Session(engine) as session:
        assert "in_darkness" not in _dark_fight(session, ["torch"])
    with Session(engine) as session:
        assert "in_darkness" not in _dark_fight(session, ["rope"], ancestry="Dwarf")

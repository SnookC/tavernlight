"""A party of one's own: the player can be any of them, one at a time."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, Encounter, FallenHero
from dndllm26.game import one_life
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.combat import encounter_detail, start_encounter
from dndllm26.game.history import record_fallen
from dndllm26.game.lead import take_over
from dndllm26.game.prompts import protagonist_name


@pytest.fixture
def party(engine):
    with Session(engine) as session:
        campaign = Campaign(title="Rain", setting="A town.", tone="quiet")
        session.add(campaign)
        session.commit()
        cid = campaign.id or 0
        for name, role, klass in (("Mira", "protagonist", "Rogue"), ("Odo", "companion", "Cleric"), ("Sable", "companion", "Wizard")):  # fmt: skip
            session.add(Character(campaign_id=cid, name=name, role=role, ancestry="Human", character_class=klass, level=1, max_hp=9, current_hp=9))  # fmt: skip
        session.commit()
        yield session, cid


def who(session: Session, name: str) -> Character:
    return session.exec(select(Character).where(Character.name == name)).one()


def test_the_lead_goes_from_one_to_the_other_and_back(party) -> None:
    session, cid = party
    take_over(session, cid, who(session, "Odo").id or 0)
    roles = {one.name: one.role for one in session.exec(select(Character)).all()}
    assert roles == {"Mira": "companion", "Odo": "protagonist", "Sable": "companion"}
    context = build_campaign_context(session, cid, turn_limit=10)
    assert protagonist_name(context) == "Odo"
    assert any(
        "You're Odo from here on. Mira comes along." in turn.content for turn in context.turns
    )
    assert campaign_detail(session, cid, turn_limit=10)["needs_successor"] is False
    take_over(session, cid, who(session, "Mira").id or 0)
    assert protagonist_name(build_campaign_context(session, cid, turn_limit=10)) == "Mira"


def test_the_new_one_fights_as_who_they_are(party) -> None:
    session, cid = party
    take_over(session, cid, who(session, "Sable").id or 0)
    start_encounter(session, cid, ("goblin",), ("Goblin",), [])
    session.commit()
    detail = encounter_detail(session, cid)
    acts = {one["id"] for one in detail["legal_actions"]}
    assert {"fire_bolt", "mage_armor"} <= acts, "a wizard has spells"
    with pytest.raises(ConflictError, match="fight"):
        take_over(session, cid, who(session, "Mira").id or 0)
    session.exec(select(Encounter)).one()


def test_who_cant_be_played(party) -> None:
    session, cid = party
    with pytest.raises(ConflictError, match="already"):
        take_over(session, cid, who(session, "Mira").id or 0)
    with pytest.raises(NotFoundError):
        take_over(session, cid, 99)
    down = who(session, "Odo")
    down.current_hp = 0
    session.add(down)
    session.commit()
    with pytest.raises(ConflictError, match="on their feet"):
        take_over(session, cid, down.id or 0)
    one_life.vow(session, cid)
    with pytest.raises(ConflictError, match="one hero"):
        take_over(session, cid, who(session, "Sable").id or 0)


def test_a_friend_goes_on_when_the_hero_is_gone(party) -> None:
    session, cid = party
    mira = who(session, "Mira")
    mira.inventory_json = json.dumps(["rope", "12 gp"])
    record_fallen(session, mira, "Fell to a goblin.")
    session.commit()
    assert campaign_detail(session, cid, turn_limit=10)["needs_successor"] is True
    take_over(session, cid, who(session, "Odo").id or 0)
    detail = campaign_detail(session, cid, turn_limit=10)
    assert detail["needs_successor"] is False
    assert protagonist_name(build_campaign_context(session, cid, turn_limit=10)) == "Odo"
    assert {"rope", "12 gp"} <= set(json.loads(who(session, "Odo").inventory_json))
    assert json.loads(session.exec(select(FallenHero)).one().sheet_json)["inventory"] == []

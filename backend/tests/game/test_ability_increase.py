"""At level 4 the player chooses their ability increase; GM-run companions still get one."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Campaign, Character
from dndllm26.game.progression import apply_levels, spend_ability_increase
from tests.game.party import make_party


def _to_level_four(
    session: Session, companions: int = 1
) -> tuple[int, Character, Character | None]:
    campaign_id = make_party(session, companions=companions)
    campaign = session.get(Campaign, campaign_id)
    campaign.milestone_points = 4
    session.add(campaign)
    apply_levels(session, campaign)
    session.commit()
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    hero = next(c for c in party if c.role == "protagonist")
    ally = next((c for c in party if c.role == "companion"), None)
    return campaign_id, hero, ally


def _pending(character: Character) -> int:
    return int(json.loads(character.resources_json).get("ability_increase_pending", 0))


def test_the_hero_gets_two_points_to_spend_and_nothing_is_picked_for_them(engine) -> None:
    with Session(engine) as session:
        before = make_party(session, companions=0)
        start = session.exec(select(Character).where(Character.campaign_id == before)).one()
        scores = {name: getattr(start, name) for name in ("strength", "dexterity", "wisdom")}
        campaign = session.get(Campaign, before)
        campaign.milestone_points = 4
        apply_levels(session, campaign)
        session.commit()
        session.refresh(start)
        assert start.level == 4 and _pending(start) == 2
        assert {name: getattr(start, name) for name in scores} == scores


def test_companions_still_improve_their_main_ability(engine) -> None:
    with Session(engine) as session:
        _cid, _hero, ally = _to_level_four(session)
        assert ally is not None and _pending(ally) == 0 and ally.wisdom >= 16


def test_plus_two_to_one_ability(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero, _ally = _to_level_four(session)
        strength = hero.strength
        spend_ability_increase(session, campaign_id, hero.id, ["strength", "strength"])
        session.refresh(hero)
        assert hero.strength == strength + 2 and _pending(hero) == 0


def test_plus_one_to_two_abilities(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero, _ally = _to_level_four(session)
        dex, con = hero.dexterity, hero.constitution
        spend_ability_increase(session, campaign_id, hero.id, ["dexterity", "constitution"])
        session.refresh(hero)
        assert (hero.dexterity, hero.constitution) == (dex + 1, con + 1)


def test_no_points_no_spending_and_twenty_is_the_ceiling(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero, _ally = _to_level_four(session)
        hero.charisma = 20
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError):
            spend_ability_increase(session, campaign_id, hero.id, ["charisma", "charisma"])
        with pytest.raises(ValueError):
            spend_ability_increase(session, campaign_id, hero.id, ["luck", "luck"])
        spend_ability_increase(session, campaign_id, hero.id, ["strength", "strength"])
        with pytest.raises(ConflictError):
            spend_ability_increase(session, campaign_id, hero.id, ["strength", "strength"])


def test_the_api_spends_the_points(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            campaign_id, hero, _ally = _to_level_four(session)
            hero_id, strength = hero.id, hero.strength
        bad = client.post(
            f"/api/campaigns/{campaign_id}/characters/{hero_id}/ability-increase",
            json={"abilities": ["luck", "luck"]},
        )
        assert bad.status_code == 422
        good = client.post(
            f"/api/campaigns/{campaign_id}/characters/{hero_id}/ability-increase",
            json={"abilities": ["strength", "strength"]},
        )
        assert good.status_code == 200
        again = client.post(
            f"/api/campaigns/{campaign_id}/characters/{hero_id}/ability-increase",
            json={"abilities": ["strength", "strength"]},
        )
        assert again.status_code == 409
        with Session(engine) as session:
            assert session.get(Character, hero_id).strength == strength + 2


def _level_hero_to(session: Session, klass: str, milestones: int) -> Character:
    campaign_id = make_party(session, companions=0)
    hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
    hero.character_class = klass
    session.add(hero)
    campaign = session.get(Campaign, campaign_id)
    campaign.milestone_points = milestones
    apply_levels(session, campaign)
    session.commit()
    session.refresh(hero)
    return hero


def test_fighters_get_an_extra_increase_at_six_and_rogues_at_ten(engine) -> None:
    with Session(engine) as session:
        fighter = _level_hero_to(session, "Fighter", 8)  # level 6
        assert fighter.level == 6 and _pending(fighter) == 4  # levels 4 and 6
        rogue = _level_hero_to(session, "Rogue", 16)  # level 10
        assert rogue.level == 10 and _pending(rogue) == 6  # levels 4, 8 and 10
        cleric = _level_hero_to(session, "Cleric", 16)
        assert _pending(cleric) == 4  # levels 4 and 8 only

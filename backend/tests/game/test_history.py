from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, FallenHero, WorldState
from dndllm26.game.history import needs_successor, record_fallen
from tests.game.party import make_party, protagonist


def test_record_fallen_keeps_the_sheet_and_removes_the_hero(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
        state.current_location = "Wolf Hollow"
        session.add(state)
        hero = protagonist(session, campaign_id)
        assert hero is not None and not needs_successor(session, campaign_id)

        fallen = record_fallen(session, hero, "Torn apart by wolves.")
        session.commit()

        assert fallen.name == "Ash" and fallen.place == "Wolf Hollow"
        assert fallen.cause == "Torn apart by wolves."
        sheet = json.loads(fallen.sheet_json)
        assert sheet["character_class"] == "Fighter" and "strength" in sheet
        assert protagonist(session, campaign_id) is None
        assert needs_successor(session, campaign_id)
        assert session.exec(select(FallenHero)).one().campaign_id == campaign_id
        companions = session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
        assert [c.role for c in companions] == ["companion"]


def test_successor_joins_after_encounter_closed(engine) -> None:
    import pytest

    from dndllm26.core.errors import ConflictError
    from dndllm26.db.models import Encounter, Turn
    from dndllm26.game.history import add_successor
    from tests.game.party import roster_hero

    with Session(engine) as session:
        campaign_id = make_party(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
        state.current_location = "Wolf Hollow"
        session.add(state)
        session.add(Encounter(campaign_id=campaign_id, status="active"))
        newcomer = roster_hero(session, "Brin", "Elf", "Rogue")
        with pytest.raises(ConflictError, match="still alive"):
            add_successor(session, campaign_id, newcomer.id or 0)

        record_fallen(session, protagonist(session, campaign_id), "Slain.")
        session.commit()
        hero = add_successor(session, campaign_id, newcomer.id or 0)
        session.commit()

        assert hero.role == "protagonist" and hero.name == "Brin"
        assert hero.current_hp == hero.max_hp
        assert not needs_successor(session, campaign_id)
        assert (
            session.exec(
                select(Encounter).where(
                    Encounter.campaign_id == campaign_id, Encounter.status == "active"
                )
            ).first()
            is None
        )
        last = session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id.desc())
        ).first()
        assert last.speaker == "System" and last.content == "Brin arrives in Wolf Hollow."
        # Companions stay with the story.
        roles = sorted(
            c.role
            for c in session.exec(
                select(Character).where(Character.campaign_id == campaign_id)
            ).all()
        )
        assert roles == ["companion", "protagonist"]


def test_successor_cannot_duplicate_a_companion(engine) -> None:
    import pytest

    from dndllm26.core.errors import ConflictError
    from dndllm26.db.models import Hero
    from dndllm26.game.history import add_successor

    with Session(engine) as session:
        campaign_id = make_party(session)
        record_fallen(session, protagonist(session, campaign_id), "Slain.")
        ally_template = session.exec(select(Hero).where(Hero.name == "Ally0")).one()
        with pytest.raises(ConflictError, match="already in the party"):
            add_successor(session, campaign_id, ally_template.id or 0)


def test_a_successor_arrives_at_the_level_the_party_has_earned(engine) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.history import add_successor
    from tests.game.party import roster_hero

    with Session(engine) as session:
        campaign_id = make_party(session)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 6  # level 5 earned
        session.add(campaign)
        record_fallen(session, protagonist(session, campaign_id), "Slain.")
        newcomer = roster_hero(session, "Brin", "Elf", "Rogue")
        session.commit()
        hero = add_successor(session, campaign_id, newcomer.id or 0)
        session.commit()
        session.refresh(hero)
        assert hero.level == 5
        assert hero.current_hp == hero.max_hp > newcomer.max_hp
        resources = json.loads(hero.resources_json)
        assert resources.get("ability_increase_pending") == 2  # their level-4 choice waits

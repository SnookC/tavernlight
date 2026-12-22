"""NPCs who like the hero can join the party; companions can also leave."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, CampaignOpening, Character, NpcMemory, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_world_update_messages
from dndllm26.game.recruits import apply_recruits
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def _ready(session: Session, companions: int = 0) -> int:
    campaign_id = make_party(session, companions=companions)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _feels(session: Session, campaign_id: int, name: str, attitude: str) -> None:
    session.add(NpcMemory(campaign_id=campaign_id, name=name, attitude=attitude))
    session.commit()


def _update(joined: str = "", left: str = "") -> WorldUpdate:
    return WorldUpdate(
        location="Gate",
        objective="Go",
        summary="Talk.",
        choices=(),
        companion_joined=joined,
        companion_left=left,
    )


def _party(session: Session, campaign_id: int) -> list[tuple[str, str, str]]:
    return [
        (c.name, c.character_class, c.role)
        for c in session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    ]


def test_a_friendly_npc_joins_at_the_partys_level(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 1  # the party has reached level 2
        session.add(campaign)
        for character in session.exec(select(Character)).all():
            character.level = 2
            session.add(character)
        _feels(session, campaign_id, "Mara", "friendly")
        apply_recruits(session, campaign_id, _update(joined="Mara: Human Cleric"))
        session.commit()
        assert ("Mara", "Cleric", "companion") in _party(session, campaign_id)
        mara = session.exec(select(Character).where(Character.name == "Mara")).one()
        assert mara.level == 2 and mara.current_hp == mara.max_hp
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert "Mara (Human Cleric) joins the party." in notes


def test_strangers_and_enemies_cannot_join(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _feels(session, campaign_id, "Holt", "hostile")
        apply_recruits(session, campaign_id, _update(joined="Holt: Human Fighter"))
        apply_recruits(session, campaign_id, _update(joined="Nobody: Elf Wizard"))
        assert [name for name, _c, _r in _party(session, campaign_id)] == ["Ash"]


def test_the_party_tops_out_at_four(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session, companions=3)
        _feels(session, campaign_id, "Mara", "loyal")
        apply_recruits(session, campaign_id, _update(joined="Mara: Human Cleric"))
        assert "Mara" not in [name for name, _c, _r in _party(session, campaign_id)]


def test_unknown_classes_and_ancestries_fall_back_sensibly(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _feels(session, campaign_id, "Grum", "friendly")
        apply_recruits(session, campaign_id, _update(joined="Grum: lizardfolk barbarian"))
        grum = session.exec(select(Character).where(Character.name == "Grum")).one()
        assert (grum.ancestry, grum.character_class) == ("Human", "Fighter")


def test_a_companion_can_leave_but_the_hero_never_does(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _feels(session, campaign_id, "Mara", "friendly")
        apply_recruits(session, campaign_id, _update(joined="Mara: Human Cleric"))
        apply_recruits(session, campaign_id, _update(left="Mara"))
        apply_recruits(session, campaign_id, _update(left="Ash"))
        session.commit()
        assert [name for name, _c, _r in _party(session, campaign_id)] == ["Ash"]
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert "Mara leaves the party." in notes


def test_the_helper_is_asked_about_joining_and_leaving(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, helper = build_world_update_messages("Story.", context.world)
        assert "companion_joined" in helper and "companion_left" in helper


def test_a_companion_is_no_longer_listed_as_an_outside_npc(engine) -> None:
    from dndllm26.game.npc_memory import npc_feelings, npc_journal

    with Session(engine) as session:
        campaign_id = _ready(session)
        _feels(session, campaign_id, "Mara", "friendly")
        _feels(session, campaign_id, "Holt", "wary")
        apply_recruits(session, campaign_id, _update(joined="Mara: Human Cleric"))
        assert [entry["name"] for entry in npc_journal(session, campaign_id)] == ["Holt"]
        assert all(not line.startswith("Mara") for line in npc_feelings(session, campaign_id))

"""Resting in the wild is a risk: one time in six, something comes in the night."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, Turn, WorldState
from dndllm26.game.clock import current_time
from dndllm26.game.progression import rest_party
from tests.game.party import make_party


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


def _camp(session: Session, location: str) -> tuple[int, Character]:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state = state or WorldState(campaign_id=campaign_id)
    state.current_location = location
    hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
    hero.current_hp = 2
    session.add_all([opening, state, hero])
    session.commit()
    return campaign_id, hero


def _notes(session: Session, campaign_id: int) -> str:
    return " ".join(
        turn.content
        for turn in session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id, Turn.speaker == "System")
        ).all()
    )


def test_a_rest_in_the_wild_can_be_broken(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _camp(session, "Wolf-haunted forest")
        rest_party(session, campaign_id, "long", 0, dice=Die(1))
        session.refresh(hero)
        assert hero.current_hp == 2
        assert current_time(session, campaign_id) == (1, "night")
        assert "Rest check: 1 on a d6" in _notes(session, campaign_id)
        assert "rest is broken" in _notes(session, campaign_id)


def test_most_rests_in_the_wild_go_fine(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _camp(session, "Wolf-haunted forest")
        hero.inventory_json = '["rations (2)"]'  # out here, a full night's recovery takes food
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Die(4))
        session.refresh(hero)
        assert hero.current_hp == hero.max_hp
        assert current_time(session, campaign_id) == (2, "morning")


def test_an_inn_is_safe(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _camp(session, "The Stonehill Inn")
        rest_party(session, campaign_id, "long", 0, dice=Die(1))
        session.refresh(hero)
        assert hero.current_hp == hero.max_hp
        assert "Rest check" not in _notes(session, campaign_id)


def test_short_rests_are_never_interrupted(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _camp(session, "Wolf-haunted forest")
        rest_party(session, campaign_id, "short", 1, dice=Die(1))
        assert "Rest check" not in _notes(session, campaign_id)


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_the_sharpest_eyes_keep_watch_and_can_spot_trouble_in_time(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _camp(session, "Wolf-haunted forest")
        hero.wisdom = 14
        hero.skills_json = '["Perception"]'
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Rolls(1, 11))
        notes = _notes(session, campaign_id)
        assert f"{hero.name} keeps watch" in notes
        assert "Perception 11 + 4 = 15 vs DC 13" in notes
        assert "spots it in time" in notes


def test_a_missed_watch_means_trouble_reaches_the_camp_first(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _camp(session, "Wolf-haunted forest")
        rest_party(session, campaign_id, "long", 0, dice=Rolls(1, 3))
        notes = _notes(session, campaign_id)
        assert f"{hero.name} keeps watch" in notes
        assert "misses it" in notes and "before anyone is awake" in notes

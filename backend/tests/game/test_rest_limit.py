"""One long rest a day: you can't sleep again right after waking up."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import WorldState
from dndllm26.game.clock import advance_clock, current_time
from dndllm26.game.progression import rest_party
from tests.game.test_gm_quests import _ready


def _safe_place(session: Session, cid: int) -> None:
    from sqlmodel import select

    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "The Stonehill Inn"
    session.add(state)
    session.commit()


def test_resting_again_straight_after_waking_is_refused(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _safe_place(session, cid)
        rest_party(session, cid, "long", 0)
        day, time = current_time(session, cid)
        assert time == "morning"
        with pytest.raises(ConflictError):
            rest_party(session, cid, "long", 0)
        rest_party(session, cid, "short", 0)  # a short rest is still fine
        advance_clock(session, cid, "night")
        session.commit()
        rest_party(session, cid, "long", 0)  # a night's sleep after a full day is fine
        assert current_time(session, cid) == (day + 1, "morning")


def test_inspiration_survives_a_nights_sleep(engine) -> None:
    import json

    from dndllm26.db.models import Character

    with Session(engine) as session:
        cid = _ready(session)
        _safe_place(session, cid)
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        hero.resources_json = json.dumps({**json.loads(hero.resources_json), "inspiration": True})
        session.add(hero)
        session.commit()
        rest_party(session, cid, "long", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["inspiration"] is True

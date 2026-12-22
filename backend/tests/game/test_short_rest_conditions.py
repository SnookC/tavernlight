"""An hour's short rest lets passing conditions wear off: poison, fear, charm, lying prone."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.progression import rest_party
from tests.game.test_clock import _ready


def test_a_short_rest_ends_poison_and_fear_but_not_exhaustion(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        hero.conditions_json = json.dumps(["poisoned", "frightened", "exhausted", "prone"])
        session.add(hero)
        session.commit()
        events = rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == ["exhausted"]
        assert any(
            f"{hero.name} is no longer poisoned, frightened, prone" in event for event in events
        )

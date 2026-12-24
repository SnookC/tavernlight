"""Humans (2024 rules, Resourceful) wake from every long rest with Heroic Inspiration."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from dndllm26.game.inspiration import has_inspiration
from dndllm26.game.progression import rest_party
from tests.game.test_careers import Calm
from tests.game.test_inspiration import _ready


@pytest.mark.parametrize(("ancestry", "inspired"), [("Human", True), ("Elf", False)])
def test_a_human_wakes_inspired(engine, ancestry, inspired) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.ancestry = ancestry
        session.add(hero)
        session.commit()
        events = rest_party(session, campaign_id, "long", 0, dice=Calm(), downtime=True)
        session.refresh(hero)
        assert has_inspiration(hero) is inspired
        assert any("Resourceful" in event for event in events) is inspired


def test_no_second_note_when_the_human_is_already_inspired(engine) -> None:
    from dndllm26.game.inspiration import _set

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.ancestry = "Human"
        _set(hero, True)
        session.add(hero)
        session.commit()
        events = rest_party(session, campaign_id, "long", 0, dice=Calm(), downtime=True)
        session.refresh(hero)
        assert has_inspiration(hero)
        assert not any("Resourceful" in event for event in events)

"""Trouble on the road can be an ambush: the foes' Stealth against each hero's passive
Perception, and whoever doesn't notice them rolls initiative with disadvantage (2024 rules)."""

from __future__ import annotations

import pytest

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, Turn
from dndllm26.game import combat
from dndllm26.game.combat import start_encounter
from dndllm26.game.road import check_note
from tests.game.test_inspiration import _ready

pytestmark = pytest.mark.real_initiative


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0) if self.values else 10


def _trouble(session: Session, campaign_id: int) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="Player", content="We take the forest road."))
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=check_note(19, True)))
    session.commit()


def _me(session: Session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).one()


def test_a_hero_who_misses_the_ambush_rolls_initiative_low(engine, monkeypatch) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.wisdom, hero.dexterity = 8, 10  # passive Perception 9 or so
        session.add(hero)
        _trouble(session, campaign_id)
        # hero initiative 18, foe initiative 10, foes' Stealth 20, hero's second initiative 3
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 20, 3))
        events: list[str] = []
        encounter = start_encounter(session, campaign_id, ["bandit"], opening_events=events)
        assert _me(session, encounter).initiative == 3
        assert any("Ambush" in e and hero.name in e for e in events)


def test_a_watchful_hero_spots_it(engine, monkeypatch) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.wisdom, hero.dexterity = 20, 10
        session.add(hero)
        _trouble(session, campaign_id)
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 2))  # Stealth 4
        events: list[str] = []
        encounter = start_encounter(session, campaign_id, ["bandit"], opening_events=events)
        assert _me(session, encounter).initiative == 18
        assert any("spot" in e for e in events)


def test_no_ambush_without_trouble_on_the_road(engine, monkeypatch) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 20, 3))
        events: list[str] = []
        encounter = start_encounter(session, campaign_id, ["bandit"], opening_events=events)
        assert _me(session, encounter).initiative == 18 + (hero.dexterity - 10) // 2
        assert not any("Ambush" in e for e in events)


def test_alert_heroes_are_quicker_but_can_be_ambushed(engine, monkeypatch) -> None:
    """2024 rules: Alert adds proficiency to initiative; surprise still means disadvantage."""
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.wisdom, hero.dexterity = 8, 10
        hero.resources_json = json.dumps({"feats": ["alert"]})
        session.add(hero)
        _trouble(session, campaign_id)
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 20, 3))
        encounter = start_encounter(session, campaign_id, ["bandit"])
        assert _me(session, encounter).initiative == 3 + 2

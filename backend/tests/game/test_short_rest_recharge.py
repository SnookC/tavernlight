"""Short rests bring back what the rules say they do: Second Wind, Action Surge, Flurry, pact slots."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.progression import rest_party
from tests.game.test_clock import _ready


def _hero(session: Session, campaign_id: int) -> Character:
    return session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()


def test_a_fighter_gets_second_wind_back_on_a_short_rest(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level = "Fighter", 2
        hero.resources_json = json.dumps({"class_uses": {"second_wind": 0, "action_surge": 0}})
        session.add(hero)
        session.commit()
        events = rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        uses = json.loads(hero.resources_json)["class_uses"]
        assert uses["second_wind"] == 1 and uses["action_surge"] == 1
        assert any("Second Wind" in e for e in events)


def test_a_warlock_gets_pact_slots_back_but_a_wizard_does_not(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level = "Warlock", 3
        hero.resources_json = json.dumps({"spell_slots": {"2": 0}})
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["spell_slots"] == {"2": 2}
        hero.character_class = "Wizard"
        hero.resources_json = json.dumps(
            {"spell_slots": {"1": 0, "2": 0}, "arcane_recovery_used": True}
        )
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["spell_slots"] == {"1": 0, "2": 0}


def test_a_wizard_recovers_a_few_slots_on_the_first_short_rest_of_the_day(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level = "Wizard", 3  # recovers up to 2 levels of slots
        hero.resources_json = json.dumps({"spell_slots": {"1": 0, "2": 0}})
        session.add(hero)
        session.commit()
        events = rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        slots = json.loads(hero.resources_json)["spell_slots"]
        assert slots == {"1": 2, "2": 0} and any("Arcane Recovery" in e for e in events)
        rest_party(session, campaign_id, "short", 0)  # only once per long rest
        session.refresh(hero)
        assert json.loads(hero.resources_json)["spell_slots"] == {"1": 2, "2": 0}


def test_a_bards_song_of_rest_adds_healing_to_spent_hit_dice(engine, monkeypatch) -> None:
    import dndllm26.game.progression as progression

    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level = "Bard", 2
        hero.max_hp, hero.current_hp = 30, 5
        session.add(hero)
        session.commit()
        monkeypatch.setattr(progression, "song_of_rest_roll", lambda: 4)
        events = rest_party(session, campaign_id, "short", 1)
        assert any("Song of Rest" in e and "4" in e for e in events)


def test_a_level_five_bard_gets_inspiration_back_on_a_short_rest(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level, hero.charisma = "Bard", 5, 14  # +2: two uses
        hero.resources_json = json.dumps({"class_uses": {"bardic_inspiration": 0}})
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["bardic_inspiration"] == 2
        hero.level = 4
        hero.resources_json = json.dumps({"class_uses": {"bardic_inspiration": 0}})
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["bardic_inspiration"] == 0


def test_second_wind_comes_back_one_use_per_short_rest(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = _hero(session, campaign_id)
        hero.character_class, hero.level = "Fighter", 4  # three uses at level 4
        hero.resources_json = json.dumps({"class_uses": {"second_wind": 0, "action_surge": 0}})
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["second_wind"] == 1

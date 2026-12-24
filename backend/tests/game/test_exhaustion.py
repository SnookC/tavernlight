"""Exhaustion by the book (2024 rules): levels 1 to 6. Each level takes 2 off every d20 test
(checks, saves and attacks); a long rest takes one level away; level 6 kills."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, FallenHero, Turn
from dndllm26.game import fatigue, style
from dndllm26.game.exhaustion import add_exhaustion, exhaustion_level, exhaustion_penalty
from dndllm26.game.progression import rest_party
from tests.game.test_careers import Calm
from tests.game.test_disadvantage import _check
from tests.game.test_inspiration import _ready


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _hero(session: Session, campaign_id: int) -> Character:
    hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
    session.refresh(hero)
    return hero


def test_levels_stack_and_show_as_the_exhausted_condition(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        assert exhaustion_level(hero) == 0
        assert add_exhaustion(session, hero) == 1
        assert add_exhaustion(session, hero) == 2
        session.commit()
        hero = _hero(session, campaign_id)
        assert exhaustion_level(hero) == 2
        assert exhaustion_penalty(hero) == 4
        assert "exhausted" in json.loads(hero.conditions_json)


def test_an_old_save_with_the_plain_condition_counts_as_level_one(engine) -> None:
    with Session(engine) as session:
        _campaign_id, hero = _ready(session)
        hero.conditions_json = json.dumps(["exhausted"])
        assert exhaustion_level(hero) == 1


def test_each_level_takes_two_off_a_check_instead_of_disadvantage(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        fresh = _check(session, campaign_id, "I climb the wall", "fresh")
        from dndllm26.db.models import PendingRoll

        row = session.get(PendingRoll, fresh.id)
        row.status = "cancelled"
        session.add(row)
        session.commit()
        add_exhaustion(session, _hero(session, campaign_id))
        add_exhaustion(session, _hero(session, campaign_id))
        session.commit()
        tired = _check(session, campaign_id, "I climb the wall again", "tired")
        base = int(fresh.formula.removeprefix("1d20") or 0)
        assert int(tired.formula.removeprefix("1d20") or 0) == base - 4
        assert not tired.hindered_by


def test_a_long_rest_takes_one_level_away(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        add_exhaustion(session, hero)
        add_exhaustion(session, hero)
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Calm(), downtime=True)
        hero = _hero(session, campaign_id)
        assert exhaustion_level(hero) == 1
        assert "exhausted" in json.loads(hero.conditions_json)
        rest_party(session, campaign_id, "long", 0, dice=Calm(), downtime=True)
        hero = _hero(session, campaign_id)
        assert exhaustion_level(hero) == 0
        assert "exhausted" not in json.loads(hero.conditions_json)


def test_the_sixth_level_kills_in_the_true_style(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        for _ in range(5):
            add_exhaustion(session, hero)
        assert add_exhaustion(session, hero, cause="the long march") == 6
        session.commit()
        assert (
            session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
            is None
        )
        fallen = session.exec(select(FallenHero)).one()
        assert "exhaustion" in fallen.cause


def test_the_easy_style_stops_at_five(engine) -> None:
    style.configure("easy")
    try:
        with Session(engine) as session:
            campaign_id, hero = _ready(session)
            for _ in range(7):
                add_exhaustion(session, hero)
            session.commit()
            assert exhaustion_level(_hero(session, campaign_id)) == 5
    finally:
        style.configure("true")


@pytest.mark.parametrize(("rolls", "tired"), [((9,), True), ((10,), False)])
def test_a_day_without_rest_calls_for_a_dc_10_constitution_save(
    engine, monkeypatch, rolls, tired
) -> None:
    from dndllm26.game.clock import advance_clock

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.constitution = 10  # no bonus, so the die alone decides
        hero.character_class = "Rogue"  # untrained in Constitution saves
        session.add(hero)
        session.commit()
        monkeypatch.setattr(fatigue, "FATIGUE_DIE", Rolls(*rolls))
        for _ in range(2):
            advance_clock(session, campaign_id, "night")
            advance_clock(session, campaign_id, "dawn")
        assert exhaustion_level(_hero(session, campaign_id)) == (1 if tired else 0)
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert any("Constitution save" in note and "DC 10" in note for note in notes)


def test_the_save_gets_harder_each_day_without_rest(engine, monkeypatch) -> None:
    from dndllm26.game.clock import advance_clock

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.constitution = 10
        session.add(hero)
        session.commit()
        # day 3: 12 beats DC 10; day 4: 12 fails DC 15
        monkeypatch.setattr(fatigue, "FATIGUE_DIE", Rolls(12, 12))
        for _ in range(3):
            advance_clock(session, campaign_id, "night")
            advance_clock(session, campaign_id, "dawn")
        assert exhaustion_level(_hero(session, campaign_id)) == 1
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert any("DC 15" in note for note in notes)


def test_each_level_takes_two_off_an_attack_in_a_fight() -> None:
    from dndllm26.db.models import Combatant
    from dndllm26.game.combat import _action_roll_formula

    hero = Combatant(encounter_id=1, name="Mira", side="party", initiative=1, max_hp=9, current_hp=9,
                     armor_class=14, attack_bonus=5, conditions_json=json.dumps(["exhausted"]),
                     resources_json=json.dumps({"exhaustion": 3}))  # fmt: skip
    assert _action_roll_formula(hero, {"kind": "attack"}) == "1d20-1"


def test_exhaustion_weakens_dodging_a_breath_or_blast(engine) -> None:
    from dndllm26.game.saves import dex_save_profile

    with Session(engine) as session:
        _campaign_id, hero = _ready(session)
        fresh = dex_save_profile(hero, aura=0)["bonus"]
        add_exhaustion(session, hero)
        assert dex_save_profile(hero, aura=0)["bonus"] == fresh - 2


def test_the_story_marks_exhaustion_without_stacking_it_and_lifting_it_clears_every_level(
    engine,
) -> None:
    """The GM may repeat "exhausted" turn after turn; that must not walk a hero to death."""
    from dndllm26.game.harm import apply_harm
    from tests.game.test_harm import _party, _update

    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.resources_json = json.dumps({"exhaustion": 4})  # stale number from an old level
        session.add(hero)
        session.commit()
        for _ in range(3):
            apply_harm(session, campaign_id, _update(conditions_gained=("Ash: exhausted",)))
        session.refresh(hero)
        assert exhaustion_level(hero) == 1
        apply_harm(session, campaign_id, _update(conditions_lost=("Ash: exhausted",)))
        session.refresh(hero)
        assert exhaustion_level(hero) == 0
        assert "exhaustion" not in json.loads(hero.resources_json)

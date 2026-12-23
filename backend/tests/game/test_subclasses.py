"""Subclasses: a path at level 3, chosen by the player or taken by companions, and its features."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.catalog import CLASSES
from dndllm26.game.subclasses import (
    SUBCLASSES,
    assign_companion_subclasses,
    choose_subclass,
    crit_threshold,
    heal_bonus,
    hit_bonus,
    needs_subclass,
    subclass_of,
    ward_hp,
    wild_shape_hp,
)
from tests.game.party import make_party, protagonist


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _bonus(subclass, **kw):
    base = dict(
        weapon=True,
        raging=False,
        round_number=2,
        target_hurt=False,
        spell_id="",
        int_mod=0,
        resources={},
        dice=Rolls(4, 4),
    )
    base.update(kw)
    return hit_bonus(subclass, **base)


def test_every_class_has_two_paths() -> None:
    assert set(SUBCLASSES) == set(CLASSES)
    assert all(len(paths) == 2 for paths in SUBCLASSES.values())


def test_the_hero_chooses_a_path_at_level_three(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        with pytest.raises(ConflictError, match="level 3"):
            choose_subclass(session, campaign_id, hero.id, "champion")
        hero.level = 3
        session.add(hero)
        session.commit()
        assert needs_subclass(hero)
        with pytest.raises(ValidationError):
            choose_subclass(session, campaign_id, hero.id, "assassin")  # a rogue path
        choose_subclass(session, campaign_id, hero.id, "battle_master")
        session.refresh(hero)
        assert subclass_of(hero.resources_json) == "battle_master"
        assert json.loads(hero.resources_json)["class_uses"]["superiority"] == 4
        assert not needs_subclass(hero)
        with pytest.raises(ConflictError, match="already"):
            choose_subclass(session, campaign_id, hero.id, "champion")
        last = session.exec(select(Turn).order_by(Turn.id.desc())).first()
        assert "Battle Master" in last.content


def test_draconic_sorcerers_gain_a_hit_point_per_level(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Sorcerer", 4
        before = hero.max_hp
        session.add(hero)
        session.commit()
        choose_subclass(session, campaign_id, hero.id, "draconic")
        session.refresh(hero)
        assert hero.max_hp == before + 4


def test_companions_take_their_first_path(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)  # a dwarf cleric companion
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        assert assign_companion_subclasses(session, campaign_id) == []  # still level 1
        ally.level = 3
        hero = protagonist(session, campaign_id)
        hero.level = 3
        session.add_all([ally, hero])
        session.commit()
        notes = assign_companion_subclasses(session, campaign_id)
        assert notes == ["Ally0 follows the Life Domain."]
        session.refresh(hero)
        assert subclass_of(hero.resources_json) is None  # the player chooses their own


def test_a_long_rest_keeps_the_path_and_any_waiting_ability_increase(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.level = 4
        resources = json.loads(hero.resources_json)
        resources.update({"subclass": "battle_master", "ability_increase_pending": 2})
        resources.setdefault("class_uses", {})["superiority"] = 1
        hero.resources_json = json.dumps(resources)
        session.add(hero)
        from dndllm26.db.models import WorldState

        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "The Stonehill Inn"
        session.add(state)
        session.commit()
        rest_party(session, campaign_id, "long", 0)
        session.refresh(hero)
        after = json.loads(hero.resources_json)
        assert after["subclass"] == "battle_master"
        assert after["ability_increase_pending"] == 2
        assert after["class_uses"]["superiority"] == 4


def test_path_features_in_numbers() -> None:
    assert _bonus("berserker", raging=True) == (4, "Frenzy")
    assert _bonus("berserker", raging=False) == (0, "")
    assert _bonus("war") == (4, "War Priest")
    resources = {"class_uses": {"superiority": 1}}
    assert _bonus("battle_master", resources=resources) == (4, "superiority die")
    assert resources["class_uses"]["superiority"] == 0
    assert _bonus("battle_master", resources=resources) == (0, "")
    assert _bonus("hunter", target_hurt=True)[0] == 4
    assert _bonus("hunter", target_hurt=False)[0] == 0
    assert _bonus("gloom_stalker", round_number=1)[0] == 4
    assert _bonus("gloom_stalker", round_number=2)[0] == 0
    assert _bonus("evocation", weapon=False, spell_id="fire_bolt", int_mod=3) == (3, "Evocation")
    assert _bonus("evocation", weapon=True, spell_id="", int_mod=3) == (0, "")
    assert crit_threshold("champion") == 19 and crit_threshold("battle_master") == 20
    assert heal_bonus("life", "cure_wounds") == 3 and heal_bonus("war", "cure_wounds") == 0
    assert ward_hp("abjuration", 5, 3) == 8 and ward_hp("evocation", 5, 3) == 0
    assert wild_shape_hp("moon", 11) == 16 and wild_shape_hp("land", 11) == 11


def test_reaching_level_three_asks_for_a_path_and_companions_take_theirs(engine) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import apply_levels

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 2  # level 3
        session.add(campaign)
        session.commit()
        notes = apply_levels(session, campaign)
        text = " ".join(notes)
        assert "Choose your path on the Party sheet" in text
        assert "Ally0 follows the Life Domain" in text


def test_the_gm_and_the_sheet_know_the_path(engine) -> None:
    from dndllm26.game.hero_sheet import sheet_markdown
    from dndllm26.game.spellcasting import feature_summary

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.level = 3
        hero.resources_json = json.dumps({"subclass": "champion"})
        session.add(hero)
        session.commit()
        assert "Champion" in feature_summary(hero)
        assert "Path: Champion" in sheet_markdown(session, hero)


def test_a_wights_drain_is_remembered_on_the_fighter_too() -> None:
    from dndllm26.db.models import Combatant
    from dndllm26.game.combat import life_drain

    class NoSession:
        def get(self, *_a):
            return None

        def add(self, *_a):
            return None

    wight = Combatant(
        encounter_id=1,
        name="Wight",
        side="enemy",
        initiative=1,
        max_hp=45,
        current_hp=45,
        armor_class=14,
        resources_json=json.dumps({"enemy_key": "wight"}),
    )
    hero = Combatant(
        encounter_id=1,
        name="Ash",
        side="party",
        initiative=1,
        max_hp=20,
        current_hp=20,
        armor_class=14,
    )
    life_drain(NoSession(), wight, hero, 5, [])
    assert json.loads(hero.resources_json)["drained"] == 5

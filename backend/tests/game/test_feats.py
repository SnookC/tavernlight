"""Feats: at levels 4 and 8 a hero may take a feat instead of the two ability points."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Combatant, Turn
from dndllm26.game.feats import FEATS, feats_of, take_feat
from tests.game.party import make_party, protagonist


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _ready(session, level: int = 4, **sheet):
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.level = level
    for key, value in sheet.items():
        setattr(hero, key, value)
    resources = json.loads(hero.resources_json)
    resources["ability_increase_pending"] = 2
    hero.resources_json = json.dumps(resources)
    session.add(hero)
    session.commit()
    return campaign_id, hero


def test_there_are_five_feats_to_choose_from() -> None:
    assert set(FEATS) == {"tough", "alert", "war_caster", "savage_attacker", "resilient"}
    assert all(info["name"] and info["summary"] for info in FEATS.values())


def test_a_feat_spends_the_ability_increase(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        before = hero.max_hp
        take_feat(session, campaign_id, hero.id, "tough")
        session.refresh(hero)
        assert hero.max_hp == before + 8  # +2 per level at level 4
        resources = json.loads(hero.resources_json)
        assert feats_of(resources) == ["tough"]
        assert resources["ability_increase_pending"] == 0
        assert "Tough" in session.exec(select(Turn).order_by(Turn.id.desc())).first().content
        with pytest.raises(ConflictError, match="No ability increase"):
            take_feat(session, campaign_id, hero.id, "alert")


def test_feats_are_taken_once_and_must_exist(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        with pytest.raises(ValidationError):
            take_feat(session, campaign_id, hero.id, "telekinetic")
        resources = json.loads(hero.resources_json)
        resources.update({"feats": ["alert"], "ability_increase_pending": 2})
        hero.resources_json = json.dumps(resources)
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError, match="already"):
            take_feat(session, campaign_id, hero.id, "alert")


def test_resilient_raises_constitution(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session, constitution=13)
        take_feat(session, campaign_id, hero.id, "resilient")
        session.refresh(hero)
        assert hero.constitution == 14


def test_feats_survive_a_long_rest_and_tough_grows_with_levels(engine) -> None:
    from dndllm26.db.models import Campaign, WorldState
    from dndllm26.game.progression import apply_levels, rest_party

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        take_feat(session, campaign_id, hero.id, "tough")
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "The Stonehill Inn"
        session.add(state)
        session.commit()
        rest_party(session, campaign_id, "long", 0)
        session.refresh(hero)
        assert feats_of(hero.resources_json) == ["tough"]
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 6  # level 5
        session.add(campaign)
        before = hero.max_hp
        apply_levels(session, campaign)
        con = (hero.constitution - 10) // 2
        assert hero.max_hp == before + max(1, 6 + con) + 2


def test_alert_heroes_act_sooner(engine) -> None:
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.resources_json = json.dumps({"feats": ["alert"]})
        session.add(hero)
        session.commit()
        import random

        random.seed(3)
        encounter = start_encounter(session, campaign_id, ["bandit"])
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert me.initiative >= 1 + (hero.dexterity - 10) // 2 + 5


def test_war_casters_hold_concentration_better() -> None:
    from dndllm26.game.combat import begin_concentration, concentration_check

    def caster(feats):
        return Combatant(
            id=1,
            encounter_id=1,
            name="Ana",
            side="party",
            initiative=1,
            max_hp=20,
            current_hp=20,
            armor_class=12,
            resources_json=json.dumps({"feats": feats}),
        )

    plain, steady = caster([]), caster(["war_caster"])
    for who in (plain, steady):
        begin_concentration(who, "Bless", "blessed", [who], [who], [])
    # DC 10. Rolls 4 then 15: the plain caster keeps the first die, the war caster the better.
    assert concentration_check(plain, 8, 0, [plain], [], dice=Rolls(4, 15)) is False
    assert concentration_check(steady, 8, 0, [steady], [], dice=Rolls(4, 15)) is True


def test_savage_attackers_keep_the_better_damage_roll() -> None:
    from dndllm26.game.combat import savage_damage

    assert savage_damage(["savage_attacker"], "1d8+2", dice=Rolls(2, 7)) == 9
    assert savage_damage([], "1d8+2", dice=Rolls(2, 7)) == 4


def test_the_gm_and_sheet_know_feats(engine) -> None:
    from dndllm26.game.hero_sheet import sheet_markdown
    from dndllm26.game.spellcasting import feature_summary

    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.resources_json = json.dumps({"feats": ["alert", "tough"]})
        session.add(hero)
        session.commit()
        assert "feats Alert, Tough" in feature_summary(hero)
        assert "Feats: Alert, Tough" in sheet_markdown(session, hero)

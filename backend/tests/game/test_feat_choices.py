"""Who can take which feat, and what taking it writes on the sheet."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.game.feats import (
    BACKGROUND_FEATS,
    FEATS,
    GIFTS,
    feat_choices,
    feats_of,
    pick_skill,
    settle_origins,
    take_feat,
)
from tests.game.party import make_party, protagonist
from tests.game.test_treasury import hero


def _ready(session: Session, klass: str = "Rogue", **sheet: object):
    campaign_id = make_party(session, companions=0)
    who = protagonist(session, campaign_id)
    who.character_class = klass
    who.level = int(str(sheet.pop("level", 4)))
    who.resources_json = json.dumps({"origin_picks": 0, **sheet})
    session.add(who)
    session.commit()
    return campaign_id, who


def _keys(who) -> set[str]:
    return {option["key"] for option in feat_choices(who)["feats"]}


def test_the_list_is_well_formed() -> None:
    from dndllm26.game.backgrounds import BACKGROUNDS
    from dndllm26.game.catalog import COMBAT_ACTIONS

    assert len(FEATS) >= 50
    assert set(BACKGROUND_FEATS) == set(BACKGROUNDS)
    for key, feat in FEATS.items():
        assert feat.kind in {"origin", "general", "boon"}, key
        assert feat.summary.endswith("."), key
        assert bool(feat.raises) is (feat.kind != "origin"), key
    for spells in GIFTS.values():
        assert all(spell in COMBAT_ACTIONS for spell, _free in spells)


def test_a_human_hero_chooses_an_origin_feat_and_a_skill() -> None:
    mira = hero(klass="Rogue", level=1, role="protagonist")
    assert settle_origins(mira) is True
    choices = feat_choices(mira)
    assert (choices["origin"], choices["skill_picks"]) == (1, 1)
    assert {option["kind"] for option in choices["feats"]} == {"origin"}
    assert settle_origins(mira) is False  # once


def test_a_background_brings_its_own_feat() -> None:
    crook = hero(klass="Rogue", ancestry="Elf", level=1, role="protagonist",
                 resources={"background": "criminal"})  # fmt: skip
    settle_origins(crook)
    assert feats_of(crook.resources_json) == ["alert"]
    assert feat_choices(crook)["origin"] == 0


def test_companions_choose_for_themselves() -> None:
    borin = hero(klass="Fighter", level=1, role="companion")
    settle_origins(borin)
    assert feats_of(borin.resources_json) == ["savage_attacker"]


def test_taking_an_origin_feat_costs_the_origin_pick(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _ready(session, level=1, origin_picks=1)
        before = who.max_hp
        take_feat(session, campaign_id, who.id, "tough")
        assert who.max_hp == before + 2
        with pytest.raises(ConflictError, match="waiting"):
            take_feat(session, campaign_id, who.id, "alert")


def test_a_general_feat_raises_an_ability_and_waits_for_level_four(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _ready(session, ability_increase_pending=2, dexterity=16)
        who.dexterity, who.strength = 16, 10
        take_feat(session, campaign_id, who.id, "piercer")
        assert (who.dexterity, who.strength) == (17, 10)  # a rogue's own ability by itself
        assert json.loads(who.resources_json)["ability_increase_pending"] == 0
        campaign_id, new = _ready(session, level=1, origin_picks=1)
        with pytest.raises(ConflictError, match="can't take Piercer yet"):
            take_feat(session, campaign_id, new.id, "piercer")


def test_you_choose_which_ability(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _ready(session, ability_increase_pending=2)
        who.strength = 10
        take_feat(session, campaign_id, who.id, "slasher", "strength")
        assert who.strength == 11
        campaign_id, who = _ready(session, ability_increase_pending=2)
        with pytest.raises(ValidationError, match="can't raise"):
            take_feat(session, campaign_id, who.id, "slasher", "wisdom")


def test_resilient_trains_the_save_and_only_offers_untrained_ones(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _ready(session, ability_increase_pending=2)
        who.saves_json = json.dumps(["dexterity", "intelligence"])
        options = next(o for o in feat_choices(who)["feats"] if o["key"] == "resilient")
        assert "dexterity" not in options["abilities"]
        take_feat(session, campaign_id, who.id, "resilient", "wisdom")
        assert json.loads(who.saves_json) == ["dexterity", "intelligence", "wisdom"]


def test_some_feats_need_training_and_boons_need_level_nineteen(engine) -> None:
    with Session(engine) as session:
        _campaign, rogue = _ready(session, ability_increase_pending=2)
        assert "war_caster" not in _keys(rogue) and "heavy_armor_master" not in _keys(rogue)
        assert {"moderately_armored", "lightly_armored"} <= _keys(rogue)  # it brings the shield
        assert "boon_fortitude" not in _keys(rogue)
        rogue.level = 19
        assert "boon_fortitude" in _keys(rogue)
        rogue.character_class = "Wizard"
        assert {"war_caster", "lightly_armored"} <= _keys(rogue)


def test_skills_are_picked_one_by_one(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _ready(session, level=1, origin_picks=1)
        who.skills_json = json.dumps(["Stealth", "Perception"])
        take_feat(session, campaign_id, who.id, "skilled")
        assert feat_choices(who)["skill_picks"] == 3
        pick_skill(session, campaign_id, who.id, "Arcana")
        assert "Arcana" in json.loads(who.skills_json)
        with pytest.raises(ValidationError):
            pick_skill(session, campaign_id, who.id, "Arcana")
        assert feat_choices(who)["skill_picks"] == 2


def test_observant_doubles_what_you_already_know(engine) -> None:
    from dndllm26.game.skills import skill_bonus

    with Session(engine) as session:
        campaign_id, who = _ready(session, "Fighter", ability_increase_pending=2)
        who.skills_json = json.dumps(["Perception"])
        who.wisdom = 12
        take_feat(session, campaign_id, who.id, "observant", "intelligence")
        before = skill_bonus(who, "Perception")
        assert set(feat_choices(who)["skills"]) == {"Insight", "Investigation", "Perception"}
        pick_skill(session, campaign_id, who.id, "Perception")
        assert skill_bonus(who, "Perception") == before + 2

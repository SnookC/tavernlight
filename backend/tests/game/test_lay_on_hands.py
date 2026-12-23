"""Lay on Hands as in the rules: a pool of 5 x paladin level hit points to hand out."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import normalise_resources
from dndllm26.game.field_healing import field_heal, heal_options
from tests.game.party import make_party


def test_the_pool_is_five_per_level() -> None:
    assert normalise_resources("Paladin", 1, {})["class_uses"]["lay_on_hands"] == 5
    assert normalise_resources("Paladin", 6, {})["class_uses"]["lay_on_hands"] == 30


def test_patching_up_spends_only_what_is_needed(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        party = session.exec(select(Character).where(Character.campaign_id == cid)).all()
        hero = next(c for c in party if c.role == "protagonist")
        paladin = next(c for c in party if c.role != "protagonist")
        paladin.character_class, paladin.level = "Paladin", 4
        paladin.resources_json = json.dumps({})
        hero.max_hp, hero.current_hp = 40, 33
        session.add_all([hero, paladin])
        session.commit()
        option = next(o for o in heal_options(session, cid) if o["method"] == "lay_on_hands")
        assert option["cost"] == "20 HP in the pool"
        message = field_heal(session, cid, paladin.id, "lay_on_hands", hero.id)
        session.refresh(paladin)
        session.refresh(hero)
        assert hero.current_hp == 40 and "+7 HP" in message
        pool = json.loads(paladin.resources_json)["class_uses"]["lay_on_hands"]
        assert pool == 13

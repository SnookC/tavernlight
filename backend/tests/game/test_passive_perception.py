from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import TRUE_GM_RULES, build_dm_prompt
from tests.game.test_clock import _ready


def test_the_gm_knows_each_party_members_passive_perception(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        hero.wisdom, hero.level, hero.skills_json = 14, 5, json.dumps(["Perception"])
        session.add(hero)
        session.commit()
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I walk on.", [])
    assert (
        f"{hero.name} " in story and "passive Perception 15" in story
    )  # 10 + 2 Wis + 3 proficiency
    assert "passive Perception" in TRUE_GM_RULES

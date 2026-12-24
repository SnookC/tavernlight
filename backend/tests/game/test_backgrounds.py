"""Backgrounds: who the hero was before adventuring, with two skills to show for it."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from dndllm26.game.backgrounds import BACKGROUNDS, background_of
from dndllm26.main import create_app


def test_backgrounds_each_give_two_skills() -> None:
    assert len(BACKGROUNDS) >= 8
    assert all(len(info["skills"]) == 2 and info["name"] for info in BACKGROUNDS.values())


def test_a_hero_made_with_a_background_has_its_skills(settings) -> None:
    with TestClient(create_app(settings)) as client:
        hero = client.post(
            "/api/heroes",
            json={
                "name": "Vex",
                "ancestry": "Human",
                "character_class": "Wizard",
                "background": "criminal",
            },
        ).json()
        assert {"Sleight of Hand", "Stealth"} <= set(json.loads(hero["skills_json"]))
        assert background_of(hero["resources_json"]) == "criminal"
        # Changing the class keeps the background and its skills.
        changed = client.patch(
            f"/api/heroes/{hero['id']}",
            json={
                "name": "Vex",
                "ancestry": "Human",
                "character_class": "Rogue",
                "background": "criminal",
            },
        ).json()
        assert "Sleight of Hand" in json.loads(changed["skills_json"])
        assert background_of(changed["resources_json"]) == "criminal"
        assert client.get("/api/backgrounds").json()[0]["key"] in BACKGROUNDS
        bad = client.post(
            "/api/heroes",
            json={
                "name": "Nox",
                "ancestry": "Human",
                "character_class": "Wizard",
                "background": "pirate king",
            },
        )
        assert bad.status_code == 422


def test_the_gm_hears_about_the_background(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.spellcasting import feature_summary
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.resources_json = json.dumps({"background": "soldier"})
        assert "background Soldier" in feature_summary(hero)
        from dndllm26.game.hero_sheet import sheet_markdown

        assert "- Background: Soldier" in sheet_markdown(session, hero)

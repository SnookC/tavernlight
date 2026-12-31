"""A background of the player's own making (2024 Gameplay Toolbox)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlmodel import Session

from dndllm26.api.schemas import OwnBackground
from dndllm26.db.models import Hero
from dndllm26.game.backgrounds import background_of, past_info
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.crafting import trades
from dndllm26.game.feats import feats_of
from dndllm26.game.hero_sheet import sheet_markdown
from dndllm26.main import create_app
from tests.game.party import protagonist

KEEPER = {
    "name": "Lighthouse keeper", "abilities": ["constitution", "wisdom", "strength"],
    "skills": ["Perception", "Nature"], "feat": "tough", "tool": "carpenter",
}  # fmt: skip


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": "  "}, {"abilities": ["wisdom", "wisdom", "strength"]}, {"abilities": ["luck", "wisdom", "strength"]},
        {"skills": ["Nature", "Nature"]}, {"feat": "sentinel"}, {"tool": "spoon"},
    ],
)  # fmt: skip
def test_what_the_book_doesnt_allow(wrong: dict) -> None:
    with pytest.raises(ValidationError):
        OwnBackground(**{**KEEPER, **wrong})


def test_from_the_form_to_the_sheet(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        made = client.post("/api/heroes", json={
            "name": "Wren", "character_class": "Druid", "background": "own", "own_background": KEEPER,
            "raise_two": "wisdom", "raise_one": "constitution",
            "strength": 8, "dexterity": 13, "constitution": 14, "intelligence": 10, "wisdom": 15, "charisma": 12,
        })  # fmt: skip
        assert made.status_code == 201, made.text
        hero = made.json()
        assert (hero["wisdom"], hero["constitution"]) == (17, 15)
        assert {"Perception", "Nature"} <= set(json.loads(hero["skills_json"]))
        # A change of name keeps the past.
        changed = client.patch(f"/api/heroes/{hero['id']}", json={
            "name": "Wren Tallow", "character_class": "Druid", "background": "own", "own_background": KEEPER,
        })  # fmt: skip
        assert past_info(changed.json()["resources_json"])["name"] == "Lighthouse keeper"
        nothing = client.post("/api/heroes", json={"name": "Nobody", "background": "own"})
        assert (
            nothing.status_code == 201 and background_of(nothing.json()["resources_json"]) is None
        )


def test_it_does_what_a_background_does(engine) -> None:
    with Session(engine) as session:
        from dndllm26.api.routes.heroes import create_hero
        from dndllm26.api.schemas import HeroCreate

        made = create_hero(
            HeroCreate(name="Wren", character_class="Fighter", ancestry="Elf", background="own", own_background=KEEPER),
            session,
        )  # fmt: skip
        assert isinstance(made, Hero)
        campaign = create_campaign(
            session, title="Tides", setting="A coast.", tone="calm", protagonist_id=made.id,
            companion_ids=[], lore_document_ids=[],
        )  # fmt: skip
        session.commit()
        hero = protagonist(session, campaign.id)
        from dndllm26.game.feats import settle_origins

        settle_origins(hero)
        assert "tough" in feats_of(json.loads(hero.resources_json))
        assert "carpenter" in trades(hero)
        assert "- Background: Lighthouse keeper" in sheet_markdown(session, hero)

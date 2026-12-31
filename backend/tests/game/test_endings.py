"""The end of a tale, and the heroes who go on to another."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ModelResponseError
from dndllm26.db.models import Campaign, Character, FallenHero, Hero, NpcMemory, Quest, Turn
from dndllm26.game.campaigns import campaign_detail, create_campaign
from dndllm26.game.epilogue import HEADING, epilogue_prompt, write_epilogue
from dndllm26.game.hirelings import for_hire, take_on
from dndllm26.game.veterans import MARK, keep, veteran_of
from dndllm26.main import create_app
from tests.game.party import protagonist
from tests.game.test_crafting import _hero
from tests.game.test_hirelings import _hand, _town


def _old_hand(session: Session):
    cid, hero = _hero(session, klass="Wizard", level=9)
    campaign = session.get(Campaign, cid)
    campaign.title, campaign.milestone_points = "Salt and Lanterns", 8
    hero.inventory_json = json.dumps(["staff of fire", "4000 gp"])
    sheet = json.loads(hero.resources_json)
    hero.resources_json = json.dumps({
        **sheet, "subclass": "evocation", "spell_slots": {"1": 0, "2": 1}, "origin_picks": 0, "feats": ["alert"],
        "plague": {"name": "sewer plague", "shows": True}, "attuned": ["staff of fire"],
    })  # fmt: skip
    hero.conditions_json = json.dumps(["exhausted", "sewer plague"])
    hero.max_hp, hero.current_hp = 50, 11
    session.add_all([hero, campaign])
    session.add(
        Quest(campaign_id=cid, title="Light the lamp again", objective="x", status="complete")
    )
    session.commit()
    return cid, hero


def test_a_hero_goes_on_to_another_tale(engine) -> None:
    with Session(engine) as session:
        cid, hero = _old_hand(session)
        kept = keep(session, cid, hero.id)
        assert veteran_of(kept.resources_json) == "Salt and Lanterns" and kept.level == 9
        sheet = json.loads(kept.resources_json)
        assert (
            "plague" not in sheet and sheet["spell_slots"]["1"] == 4 and sheet["feats"] == ["alert"]
        )
        assert "Light the lamp again" in kept.backstory
        again = keep(session, cid, hero.id)
        assert again.id == kept.id and again.backstory.count("Light the lamp again") == 1

        campaign = create_campaign(
            session, title="The Wyrm's Ledger", setting="A republic.", tone="grand", protagonist_id=kept.id,
            companion_ids=[], lore_document_ids=[], start_level=1,
        )  # fmt: skip
        new = protagonist(session, campaign.id)
        campaign_detail(session, campaign.id, turn_limit=5)
        session.refresh(new)
        assert new.level == 9 and new.current_hp == new.max_hp == 50
        assert json.loads(new.inventory_json) == ["staff of fire", "4000 gp"]
        assert json.loads(new.conditions_json) == [] and json.loads(new.resources_json)["attuned"]
        assert veteran_of(new.resources_json) == "Salt and Lanterns"
        said = [
            one.content for one in session.exec(select(Turn).where(Turn.campaign_id == campaign.id))
        ]
        assert any("comes from Salt and Lanterns" in line for line in said)


def test_who_cant_be_kept(engine) -> None:
    with Session(engine) as session:
        cid, hero = _town(session)
        take_on(session, cid, for_hire(session, cid)[0]["key"])
        with pytest.raises(ConflictError, match="works for you"):
            keep(session, cid, _hand(session, cid).id)
        hero.current_hp = 0
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError, match="no state"):
            keep(session, cid, hero.id)


def test_a_veterans_past_isnt_edited(settings) -> None:
    with TestClient(create_app(settings)) as client:
        made = client.post("/api/heroes", json={"name": "Cora", "character_class": "Rogue"}).json()
        campaign = client.post("/api/campaigns", json={
            "title": "Coins", "setting": "x", "tone": "y", "protagonist_id": made["id"], "start_level": 7,
        }).json()  # fmt: skip
        party = client.get(f"/api/campaigns/{campaign['id']}").json()
        assert party["ending"] == {"ready": False, "ended": False}
        me = party["characters"][0]
        kept = client.post(f"/api/campaigns/{campaign['id']}/characters/{me['id']}/keep").json()
        assert kept["level"] == 7 and kept["id"] != made["id"]
        changed = client.patch(f"/api/heroes/{kept['id']}", json={
            "name": "Cora the Rich", "character_class": "Wizard", "ancestry": "Elf", "backstory": "She counts.",
            "strength": 18, "dexterity": 18, "constitution": 18, "intelligence": 18, "wisdom": 18, "charisma": 18,
        }).json()  # fmt: skip
        assert (changed["name"], changed["backstory"]) == ("Cora the Rich", "She counts.")
        assert changed["character_class"] == "Rogue" and changed["level"] == 7
        assert changed["strength"] == me["strength"]
        assert client.post(f"/api/campaigns/{campaign['id']}/epilogue", json={}).status_code == 409


class _Models:
    chat_model = "big"

    def __init__(self, page: str) -> None:
        self.page, self.asked = page, ""

    async def chat_text(self, _system: str, prompt: str, **_more) -> str:
        self.asked = prompt
        return self.page


def test_the_last_page(engine) -> None:
    with Session(engine) as session:
        cid, hero = _old_hand(session)
        page = (
            "## Epilogue\n\n"
            + "You hang the lamp in the window, and it stays lit. " * 6
            + "\n\nYears go by."
        )
        with pytest.raises(ConflictError, match="only just begun"):
            asyncio.run(write_epilogue(session, _Models(page), cid))
        session.add_all(
            [Turn(campaign_id=cid, speaker="Player", content=f"Move {n}.") for n in range(9)]
        )
        session.add(
            NpcMemory(
                campaign_id=cid,
                name="Tilda Brand",
                attitude="loyal",
                notes_json='["You saved her boat"]',
            )
        )
        session.add(FallenHero(campaign_id=cid, name="Old Bert"))
        session.commit()
        models = _Models(page)
        told = asyncio.run(write_epilogue(session, models, cid, "She opens an inn."))
        assert told.startswith("You hang the lamp") and told.endswith("Years go by.")
        for fact in ("Salt and Lanterns", "Tilda Brand (loyal: You saved her boat)", "Old Bert", "Light the lamp again",
                     "She opens an inn."):  # fmt: skip
            assert fact in models.asked, fact
        last = session.exec(
            select(Turn).where(Turn.campaign_id == cid).order_by(Turn.id.desc())
        ).first()
        assert last.speaker == "DM" and last.content.startswith(HEADING)
        assert campaign_detail(session, cid, turn_limit=5)["ending"] == {
            "ready": True,
            "ended": True,
        }
        with pytest.raises(ModelResponseError):
            asyncio.run(write_epilogue(session, _Models("The end."), cid))
        assert epilogue_prompt(session, session.get(Campaign, cid))
        assert (
            session.exec(select(Hero)).all()
            and MARK
            and session.exec(select(Character)).all()
            and hero
        )

"""Languages by the 2024 rules: Common and two more, and whatever a class brings."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.languages import STANDARD, card, choose, known, tongue_line
from dndllm26.main import create_app
from tests.game.party import make_party


def _hero(session: Session, role: str = "Fighter", level: int = 1, companions: int = 0):
    cid = make_party(session, companions=companions)
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.character_class, hero.level, hero.resources_json = role, level, "{}"
    session.add(hero)
    session.commit()
    return hero


def test_common_and_two_more(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session)
        assert known(hero) == ["Common"] and card(hero)["left"] == 2
        assert set(card(hero)["from"]) == set(STANDARD) - {"Common"}
        choose(session, hero.campaign_id, hero.id, "Elvish")
        choose(session, hero.campaign_id, hero.id, "dwarvish")
        assert known(hero) == ["Common", "Elvish", "Dwarvish"]
        assert card(hero) == {"known": ["Common", "Elvish", "Dwarvish"], "left": 0, "from": []}
        with pytest.raises(ConflictError):
            choose(session, hero.campaign_id, hero.id, "Orc")


def test_what_cant_be_chosen(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session)
        choose(session, hero.campaign_id, hero.id, "Elvish")
        for wrong in ("Elvish", "Common", "Infernal", "Klingon"):  # a rare one needs a class
            with pytest.raises((ConflictError, ValidationError)):
                choose(session, hero.campaign_id, hero.id, wrong)


def test_what_classes_bring(engine) -> None:
    with Session(engine) as session:
        rogue = _hero(session, "Rogue")
        assert known(rogue) == ["Common", "Thieves' Cant"] and card(rogue)["left"] == 3
        choose(session, rogue.campaign_id, rogue.id, "Infernal")  # one from either table
        assert "Abyssal" not in card(rogue)["from"] and card(rogue)["left"] == 2
        assert "Druidic" in known(_hero(session, "Druid"))
        assert card(_hero(session, "Ranger", 1))["left"] == 2
        assert card(_hero(session, "Ranger", 2))["left"] == 4


def test_companions_know_theirs_already(engine) -> None:
    with Session(engine) as session:
        cid = _hero(session, companions=1).campaign_id
        friend = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
        ).first()
        friend.ancestry = "Elf"
        assert known(friend)[:2] == ["Common", "Elvish"] and len(known(friend)) == 3
        assert known(friend) == known(friend) and card(friend)["left"] == 0


def test_a_night_doesnt_take_them(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        hero = _hero(session)
        choose(session, hero.campaign_id, hero.id, "Elvish")
        rest_party(session, hero.campaign_id, "long", 0)
        session.refresh(hero)
        assert "Elvish" in known(hero)


CORA = ("Cora", ("Common", "Elvish", "Dwarvish"), 0)


@pytest.mark.parametrize(
    ("action", "says"),
    [
        ("I greet her in Elvish", "knows Elvish"),
        ("I read the elven runes on the door", "knows Elvish"),
        ("I ask the goblin in Goblin where the key is", "doesn't know Goblin"),
        ("I read the infernal script aloud", "doesn't know Infernal"),
        ("I speak draconic to it", "doesn't know Draconic"),
        ("I ask the goblin where the key is", ""),
        ("I follow the giant into the elven wood", ""),
        ("I put on the elven cloak", ""),
        ("I hide in goblin territory", ""),
    ],
)
def test_the_gm_hears_whether_you_know_it(action, says) -> None:
    told = tongue_line(action, [CORA])
    assert says in told if says else told == ""


def test_a_friend_can_translate_and_magic_can() -> None:
    party = [CORA, ("Grin", ("Common", "Goblin"), 0)]
    assert "Grin knows Goblin" in tongue_line("I listen to what they say in Goblin", party)
    magic = tongue_line("I read the infernal script", [CORA], ("Comprehend Languages on Cora",))
    assert "understands" in magic and "doesn't know" not in magic
    assert tongue_line("I read the infernal script", [("Cora", ("Common",), 2)]) == ""


def test_the_route_and_the_sheet(settings) -> None:
    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            hero = _hero(session)
            cid, hid = hero.campaign_id, hero.id
        url = f"/api/campaigns/{cid}/characters/{hid}/language"
        said = client.post(url, json={"language": "Giant"})
        assert said.status_code == 200 and said.json()["known"] == ["Common", "Giant"]
        assert client.post(url, json={"language": "Giant"}).status_code in {409, 422}
        sheet = client.get(f"/api/campaigns/{cid}").json()["languages"][str(hid)]
        assert sheet["known"] == ["Common", "Giant"] and sheet["left"] == 1
        assert json.loads(json.dumps(sheet["from"])) and "Giant" not in sheet["from"]

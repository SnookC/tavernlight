"""A weapon with a mind of its own: found, pleased, crossed, grown and talked to."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Combatant, Encounter, GameEvent, Turn
from dndllm26.game import spirits
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.inventory import parse_entry
from dndllm26.game.treasury import base_name, describe, identify, value_gp, weapon_in_hand
from dndllm26.game.weapons import WEAPON_DICE, main_weapon
from tests.game.party import make_party, protagonist
from tests.game.test_bones import Dice


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


def bearer(session: Session, *, level: int = 5, purpose: str = "mercy", charm: int = 2) -> int:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.level = level
    hero.inventory_json = json.dumps(["+1 longsword called Old Reason", "30 gp"])
    session.add(hero)
    add_event(session, campaign_id, spirits.EVENT, {
        "what": "made", "name": "Old Reason", "weapon": "longsword", "purpose": purpose, "voice": spirits.VOICES[0],
        "manner": spirits.MANNERS[0], "charm": charm, "day": 1, "fights": 0,
    })  # fmt: skip
    session.commit()
    spirits.introduce(session, campaign_id)
    session.commit()
    return campaign_id


def pack(session: Session, campaign_id: int) -> list[str]:
    return json.loads(protagonist(session, campaign_id).inventory_json)


def told(session: Session, campaign_id: int) -> str:
    return "\n".join(
        one.content for one in session.exec(select(Turn).where(Turn.campaign_id == campaign_id)).all()
    )  # fmt: skip


@pytest.mark.parametrize("name", spirits.NAMES)
def test_its_name_never_hides_what_it_is(name: str) -> None:
    for weapon in WEAPON_DICE:
        for plus in ("", "+1 ", "+2 ", "+3 "):
            written = f"{plus}{weapon} called {name}"
            read = parse_entry(written)
            assert read and read[1] == 1, written
            assert base_name(read[0]) == weapon, written
            item = identify(read[0])
            assert (item.plus if item else 0) == int(plus or 0), written


def test_the_rules_know_the_blade_by_any_name(session: Session) -> None:
    campaign_id = bearer(session)
    hero = protagonist(session, campaign_id)
    assert main_weapon(hero)[0] == "longsword"
    item = weapon_in_hand(hero)
    assert item and item.plus == 1
    assert "mind of its own" in describe("+1 longsword called old reason")
    assert value_gp("+1 longsword called old reason") == value_gp("+1 longsword")


def test_found_ones_suit_the_hero_and_there_is_only_one(session: Session) -> None:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps(["rapier"])
    session.add(hero)
    session.commit()
    found = spirits.one_for(session, campaign_id, "the mill:3")
    assert spirits.one_for(session, campaign_id, "the mill:3") == found
    assert spirits.one_for(session, campaign_id, "the well:1", 0.0) == ""
    assert found.startswith("+1 rapier called ")
    assert spirits.current(session, campaign_id) is None  # still in the chest
    assert spirits.view(session, campaign_id) is None
    hero.inventory_json = json.dumps(["rapier", found.casefold()])
    session.add(hero)
    session.commit()
    spirits.reckon(session, campaign_id)
    assert found.split(" called ")[1] in told(session, campaign_id)
    assert found in pack(session, campaign_id)
    assert spirits.one_for(session, campaign_id, "the well:1") == ""


def test_what_it_likes_makes_it_stronger(session: Session) -> None:
    campaign_id = bearer(session)
    for _ in range(2):
        add_event(session, campaign_id, "nemesis", {"what": "ended", "how": "truce", "day": 4})
        spirits.reckon(session, campaign_id)
    session.commit()
    assert "+2 longsword called Old Reason" in pack(session, campaign_id)
    assert "made peace with an enemy" in told(session, campaign_id)
    seen = spirits.view(session, campaign_id)
    assert seen and seen["plus"] == 2 and seen["mood"] == "fond of you" and seen["next"] == 12


def test_a_low_level_hero_has_to_wait_for_it(session: Session) -> None:
    campaign_id = bearer(session, level=3)
    for _ in range(4):
        add_event(session, campaign_id, "nemesis", {"what": "ended", "how": "truce", "day": 4})
        spirits.reckon(session, campaign_id)
    assert "+1 longsword called Old Reason" in pack(session, campaign_id)


def lost_fight(session: Session, campaign_id: int, status: str = "victory", key: str = "bandit", **sheet) -> None:  # fmt: skip
    encounter = Encounter(campaign_id=campaign_id, name="A fight", status=status)
    session.add(encounter)
    session.flush()
    session.add(Combatant(
        encounter_id=encounter.id, name="Foe", side="enemy", max_hp=9, current_hp=0, armor_class=12, initiative=1,
        defeated=True, resources_json=json.dumps({"enemy_key": key, **sheet}),
    ))  # fmt: skip
    session.flush()


def test_crossed_it_sulks_until_it_is_made_up_to(session: Session) -> None:
    campaign_id = bearer(session)
    lost_fight(session, campaign_id)
    spirits.reckon(session, campaign_id, Dice(2))
    assert "longsword called Old Reason" in pack(session, campaign_id)
    assert "won't hear a word" in told(session, campaign_id)
    seen = spirits.view(session, campaign_id)
    assert seen and seen["sulks"] and seen["plus"] == 0 and seen["mood"] == "sulking"
    assert weapon_in_hand(protagonist(session, campaign_id)) is None
    lost_fight(session, campaign_id, surrendered=True)
    spirits.reckon(session, campaign_id)
    assert "+1 longsword called Old Reason" in pack(session, campaign_id)
    assert "All is forgiven" in told(session, campaign_id)


def test_a_good_charisma_save_talks_it_round(session: Session) -> None:
    campaign_id = bearer(session)
    lost_fight(session, campaign_id)
    spirits.reckon(session, campaign_id, Dice(20))
    assert "+1 longsword called Old Reason" in pack(session, campaign_id)
    assert "talk it round" in told(session, campaign_id)


def test_it_judges_every_thing_once(session: Session) -> None:
    campaign_id = bearer(session)
    lost_fight(session, campaign_id, surrendered=True)
    spirits.reckon(session, campaign_id)
    before = spirits.view(session, campaign_id)
    spirits.reckon(session, campaign_id)
    assert spirits.view(session, campaign_id) == before


@pytest.mark.parametrize("purpose", list(spirits.PURPOSES))
def test_every_purpose_can_be_pleased_and_crossed(session: Session, purpose: str) -> None:
    known = {"undead", "fiend", "dragon", "giant", "killed", "spared", "fight", "ran"}
    known |= {
        "job",
        "bout",
        "bout_lost",
        "old_place",
        "device",
        "broken",
        "feast",
        "chart",
        "chest",
    }
    known |= {"truce", "score", "cheating", "cleaned", "deed", "robbed"}
    one = spirits.PURPOSES[purpose]
    assert one.likes and one.hates
    assert set(one.likes) | set(one.hates) <= known
    campaign_id = bearer(session, purpose=purpose)
    line = spirits.line_for(session, campaign_id)
    assert "Old Reason" in line and one.wants in line
    system, _user = spirits.talk_prompt(session, campaign_id, spirits.current(session, campaign_id), "Hello?")  # fmt: skip
    assert "You wants" not in system and "You loves" not in system and "You has" not in system


def test_the_storyteller_hears_of_it(session: Session) -> None:
    campaign_id = bearer(session)
    assert "Old Reason" in build_campaign_context(session, campaign_id, turn_limit=8).world.spirit


class Models:
    chat_model = ""

    def __init__(self) -> None:
        self.asked = ""

    async def chat_text(self, _system: str, user: str, **_rest) -> str:
        self.asked = user
        return 'Old Reason: "I have had better mornings."'


def test_it_answers_when_spoken_to(session: Session) -> None:
    campaign_id = bearer(session)
    models = Models()
    answer = asyncio.run(spirits.talk(session, models, campaign_id, "  How are   you? "))
    assert answer == "I have had better mornings."
    assert "How are you?" in models.asked
    seen = spirits.view(session, campaign_id)
    assert seen and seen["talk"] == [{"you": "How are you?", "it": "I have had better mornings."}]
    with pytest.raises(ValidationError):
        asyncio.run(spirits.talk(session, models, campaign_id, "  "))


def test_nothing_talks_without_one(session: Session) -> None:
    campaign_id = make_party(session, companions=0)
    session.commit()
    with pytest.raises(ConflictError):
        asyncio.run(spirits.talk(session, Models(), campaign_id, "Hello?"))
    spirits.reckon(session, campaign_id)
    assert not session.exec(select(GameEvent).where(GameEvent.event_type == spirits.EVENT)).all()


def test_sold_it_is_gone(session: Session) -> None:
    campaign_id = bearer(session)
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps(["30 gp"])
    session.add(hero)
    session.commit()
    assert spirits.view(session, campaign_id) is None
    assert spirits.line_for(session, campaign_id) == ""

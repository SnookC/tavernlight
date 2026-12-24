"""A bastion of one's own, by the 2024 rules."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.bastions import house, rooms
from dndllm26.game.bastions.house import (
    add_room, answer, at_home, build, came_home, days_pass, found, give_order, read, rested,
    summary, view, week_at_home,
)  # fmt: skip
from dndllm26.game.bastions.rooms import BY_KEY, ROOMS, choices_for, fits, slots_at
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.clock import current_time, sleep_until_morning
from dndllm26.game.deeds import earned_ids
from dndllm26.game.inventory import parse_entry
from dndllm26.game.market import purse_copper
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.skills import skill_bonus
from tests.game.test_first_evening import Show
from tests.game.test_inventory_tracking import _ready_party


class Faces:
    """Dice that show these faces in turn, then the last one for ever."""

    def __init__(self, *faces: int) -> None:
        self.faces = list(faces)

    def randint(self, _low: int, high: int) -> int:
        face = self.faces.pop(0) if len(self.faces) > 1 else self.faces[0]
        return min(high, face)


def _hero(session: Session, cid: int) -> Character:
    return session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()


def _rich(session: Session, *, level: int = 5, klass: str = "Rogue", gold: int = 20_000) -> int:
    cid = _ready_party(session)
    hero = _hero(session, cid)
    hero.level, hero.character_class = level, klass
    hero.inventory_json = json.dumps(["shortsword", f"{gold} gp"])
    session.add(hero)
    session.commit()
    return cid


def _founded(session: Session, *special: str, **more) -> int:
    cid = _rich(session, **more)
    found(session, cid, "Thistledown Hall", "Inn", list(special))
    session.commit()
    return cid


def _gold(session: Session, cid: int) -> int:
    return purse_copper(_hero(session, cid)) // 100


def _wait(session: Session, cid: int, days: int, dice=None) -> list[str]:
    """Days go by; the dice count for the last of them."""
    day = current_time(session, cid)[0]
    news: list[str] = []
    for passed in range(1, days + 1):
        session.add(GameEvent(campaign_id=cid, event_type="clock",
                              payload_json=json.dumps({"day": day + passed, "time": "morning"})))  # fmt: skip
        session.flush()
        news += days_pass(session, cid, day + passed, dice)
    return news


# --- Founding -------------------------------------------------------------------------------------


def test_a_place_of_your_own_comes_at_level_five(engine) -> None:
    with Session(engine) as session:
        cid = _rich(session, level=4)
        assert summary(session, cid) is None
        with pytest.raises(ConflictError, match="level 5"):
            found(session, cid, "Thistledown Hall", "Inn", ["garden"])
        _hero(session, cid).level = 5
        session.commit()
        assert summary(session, cid) == {"can_found": True}
        found(session, cid, "Thistledown Hall", "Inn", ["garden", "storehouse"])
        assert at_home(session, cid) and "hearth" in earned_ids(session, cid)
        with pytest.raises(ConflictError, match="already"):
            found(session, cid, "Another", "Inn", [])
        card = campaign_detail(session, cid, turn_limit=5)["bastion"]
        assert card["name"] == "Thistledown Hall" and card["idle"] == 2


@pytest.mark.parametrize(("special", "why"), [
    (["garden", "library", "smithy"], "space for 2"),
    (["garden", "garden"], "once"),
    (["pub"], "level 13"),
    (["arcane_study"], "arcane focus"),
    (["dragon"], "no such room"),
])  # fmt: skip
def test_the_rules_for_rooms(engine, special, why) -> None:
    with Session(engine) as session:
        cid = _rich(session)
        with pytest.raises((ConflictError, ValidationError), match=why):
            found(session, cid, "Thistledown Hall", "Inn", special)


def test_rooms_by_level() -> None:
    assert [slots_at(level) for level in (1, 4, 5, 8, 9, 13, 17, 20)] == [0, 0, 2, 2, 4, 5, 6, 6]
    assert len(ROOMS) == 29
    assert [sum(room.level == at for room in ROOMS) for at in (5, 9, 13, 17)] == [9, 10, 6, 4]


def test_a_new_level_brings_rooms_and_one_change(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden", "library")
        with pytest.raises(ConflictError, match="each time you gain a level"):
            add_room(session, cid, "smithy", "garden")
        _hero(session, cid).level = 9
        session.commit()
        assert "Greenhouse" in add_room(session, cid, "greenhouse")
        add_room(session, cid, "smithy", "garden")
        keys = [one["key"] for one in read(session, cid)["special"]]
        assert keys == ["smithy", "library", "greenhouse"]
        with pytest.raises(ConflictError):
            add_room(session, cid, "garden", "library")


# --- Every room does something --------------------------------------------------------------------


@pytest.mark.parametrize("room", ROOMS, ids=lambda room: room.key)
def test_every_room_can_be_put_to_work(engine, room) -> None:
    klass = next(
        (one for one in ("Cleric", "Wizard", "Rogue") if not room.needs or one in room.needs)
    )
    with Session(engine) as session:
        cid = _founded(session, room.key, level=max(5, room.level), klass=klass, gold=50_000)
        hero, state = _hero(session, cid), read(session, cid)
        offered = choices_for(room, hero, state)
        assert offered, room.key
        for one in (offered[0], offered[-1]):
            topic = "the Hollow Crown" if one.ask else ""
            with Session(engine) as other:
                give_order(other, cid, room.key, one.key, topic)
                news = _wait(other, cid, one.days, Show(4))
                assert news and "has finished:" not in " ".join(news), (room.key, news)
                other.rollback()


def test_what_a_room_makes_is_something_the_game_knows() -> None:
    from dndllm26.game.market import stocked
    from dndllm26.game.scrolls import spell_of_item
    from dndllm26.game.treasury import identify

    hero = Character(campaign_id=1, name="W", ancestry="Elf", character_class="Wizard", level=20)
    state = {"special": [], "defenders": 0}
    plain = {"arcane focus", "blank spellbook", "holy symbol", "druidic focus"}
    count = 0
    for room in ROOMS:
        for one in choices_for(room, hero, state):
            for item in one.gives:
                name = parse_entry(item)[0]
                known = stocked(name) or spell_of_item(name) or identify(name) or name in plain
                assert known, (room.key, item)
                count += 1
            assert one.days >= 7 and one.cost >= 0
    assert count > 150
    assert any(c.label.startswith("+1 longsword".capitalize()) or "+1 longsword" in c.gives
               for c in choices_for(BY_KEY["smithy"], hero, state))  # fmt: skip


def test_orders_are_given_at_home_and_paid_for(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "storehouse", "smithy", gold=600)
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        world.current_location = "Harbor"
        session.commit()
        with pytest.raises(ConflictError, match="Go home first"):
            give_order(session, cid, "storehouse", "buy:500")
        world.current_location = "Thistledown Hall, common room"
        session.commit()
        line = give_order(session, cid, "storehouse", "buy:500")
        assert "Ready on day 8" in line and _gold(session, cid) == 100
        with pytest.raises(ConflictError, match="busy until day 8"):
            give_order(session, cid, "storehouse", "buy:500")
        with pytest.raises(ConflictError, match="takes 200 gp"):
            give_order(session, cid, "smithy", "gear:breastplate")
        with pytest.raises(ValidationError):
            give_order(session, cid, "smithy", "magic:+1 longsword")  # level 9


def test_trade_turns_a_profit_that_grows(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "storehouse", gold=1000)
        give_order(session, cid, "storehouse", "buy:500")
        _wait(session, cid, 7)
        assert summary(session, cid)["idle"] == 1
        give_order(session, cid, "storehouse", "sell")
        news = _wait(session, cid, 7)
        assert any("550 gp" in line for line in news) and _gold(session, cid) == 1050
    assert [rooms.markup(level) for level in (5, 9, 13, 17)] == [1.1, 1.2, 1.5, 2.0]
    assert [rooms.goods_limit(level) for level in (5, 9, 13, 17)] == [500, 2000, 5000, 5000]


def test_what_is_made_waits_at_home(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden")
        give_order(session, cid, "garden", "herbs")
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        world.current_location = "Deep Forest"
        session.commit()
        _wait(session, cid, 7)
        assert "healing potion" not in _hero(session, cid).inventory_json
        assert summary(session, cid)["waiting"] == 1
        assert came_home(session, cid) == ""
        world.current_location = "Thistledown Hall"
        session.add(world)
        session.flush()
        assert "healing potion" in came_home(session, cid)
        assert "healing potion" in _hero(session, cid).inventory_json
        assert came_home(session, cid) == ""


def test_the_gm_answers_what_the_library_looked_up(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "library")
        with pytest.raises(ValidationError, match="want to know"):
            give_order(session, cid, "library", "topic")
        give_order(session, cid, "library", "topic", "the Hollow Crown")
        _wait(session, cid, 7)
        session.commit()
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I read", [])[1]
        assert (
            "In this scene: The library has found out about the Hollow Crown" in told
            and "Thistledown Hall, a inn" not in told
        )
        session.add(GameEvent(campaign_id=cid, event_type="dm_response", payload_json="{}"))
        session.commit()
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I read", [])[1]
        assert "In this scene" not in told and "The hero's own bastion: Thistledown Hall" in told


# --- The week -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("roll", "expected"), [
    (1, "quiet week"), (51, "Raiders broke in"), (56, "Bounty hunters"), (60, "great feast"),
    (65, "Friendly visitors"), (74, "stay"), (78, "week to find others"), (81, "loose stone"),
    (85, "refugees"), (95, "nobody to send"), (100, "bricked-up"),
])  # fmt: skip
def test_a_week_without_orders_brings_something(engine, roll, expected) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden", "barrack")
        news = _wait(session, cid, 7, Faces(roll, 3))
        said = " ".join(news)
        assert expected in said or (roll == 74 and "bastion" not in said and said), said
        assert _wait(session, cid, 6, Faces(1, 1)) == []


def test_a_busy_week_has_no_event(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden")
        give_order(session, cid, "garden", "herbs")
        news = _wait(session, cid, 7, Show(51))
        assert "Raiders" not in " ".join(news)


def test_defenders_walls_and_arms(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "barrack", "armory", gold=50_000)
        give_order(session, cid, "barrack", "defenders")
        _wait(session, cid, 7)
        assert read(session, cid)["defenders"] == 4
        news = _wait(session, cid, 7, Faces(52, 1, 1, 5, 5, 5, 5, 5))
        assert "2 of your defenders fell (2 left)" in " ".join(news)
        build(session, cid, "walls")
        assert _gold(session, cid) == 40_000
        _wait(session, cid, 60, Show(1))
        assert read(session, cid)["walls"]
        with pytest.raises(ConflictError):
            build(session, cid, "walls")
        news = _wait(session, cid, 7 - (60 % 7), Faces(52, 1))
        assert read(session, cid)["defenders"] == 0


def test_questions_can_be_answered_by_letter(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden", "barrack", gold=1000)
        _wait(session, cid, 7, Faces(60, 1))
        assert summary(session, cid)["asks"]
        with pytest.raises(ValidationError):
            answer(session, cid, "maybe")
        line = answer(session, cid, "yes", Faces(66, 6, 1))
        assert "great night" in line and "600 gp" in line
        assert _gold(session, cid) == 1100
        with pytest.raises(ConflictError):
            answer(session, cid, "yes")
        _wait(session, cid, 7, Faces(57, 2))
        assert "200 gp" in view(session, cid)["bastion"]["ask"]["text"]
        news = _wait(session, cid, 7, Faces(1, 1))  # nobody answered
        assert "bounty hunters" in " ".join(news) and read(session, cid)["ask"] is None


def test_plain_rooms_take_gold_and_time(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden", gold=5000)
        build(session, cid, "Ballroom", "vast")
        assert _gold(session, cid) == 2000
        with pytest.raises(ConflictError, match="takes 3,000 gp"):
            build(session, cid, "Bathhouse", "vast")
        with pytest.raises(ValidationError):
            build(session, cid, "Dungeon", "vast")
        _wait(session, cid, 125, Show(1))
        assert "Ballroom (vast)" in read(session, cid)["rooms"]


def test_goods_read_like_words() -> None:
    assert house._things(
        ["healing potion", "rations (100)", "holy water", "healer's kit (10)"]
    ) == ("a healing potion, 100 rations, holy water and 10 healer's kits")
    assert (
        house._things(["50 gp"]) == "50 gp" and house._things(["arcane focus"]) == "an arcane focus"
    )


def test_a_week_in_your_own_bed(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden")
        give_order(session, cid, "garden", "flowers")
        assert any("sold for 50 gp" in line for line in week_at_home(session, cid))
        assert current_time(session, cid)[0] == 8
        said = " ".join(session.exec(select(Turn.content).where(Turn.speaker == "System")).all())
        assert "sold for 50 gp" in said and _gold(session, cid) == 20_050


# --- What it does for the hero --------------------------------------------------------------------


def test_the_trainer_the_theater_and_the_still_room(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "training_area", "theater", "meditation_chamber", level=13)
        hero = _hero(session, cid)
        before = skill_bonus(hero, "Arcana")
        give_order(session, cid, "training_area", "skill:Arcana")
        give_order(session, cid, "meditation_chamber", "peace")
        _wait(session, cid, 7, Show(3))
        assert skill_bonus(hero, "Arcana") == before + 5
        assert house.steeled(hero, "constitution") and house.steeled(hero, "strength") is False
        give_order(session, cid, "theater", "show")
        _wait(session, cid, 14, Show(20))
        assert skill_bonus(hero, "Arcana") == before  # the week is over
        assert house.theater_lift(hero, 5, 20) == (0, "")
        extra, label = house.theater_lift(hero, 12, 15)
        assert 1 <= extra <= 8 and label == "Theater die, d8"
        assert house.theater_lift(hero, 12, 15) == (0, "")


def test_resting_at_home(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "workshop", "sacristy", "sanctum", level=17, klass="Cleric")
        hero = _hero(session, cid)
        sheet = json.loads(hero.resources_json or "{}")
        sheet["spell_slots"] = {"1": 4, "2": 3, "3": 3, "4": 3, "5": 1, "6": 1}
        hero.resources_json = json.dumps(sheet)
        session.add(hero)
        said = " ".join(rested(session, cid, "short"))
        assert "Inspiration" in said and "level 5 spell slot" in said
        assert json.loads(hero.resources_json)["spell_slots"]["5"] == 2
        assert rested(session, cid, "short") == []
        give_order(session, cid, "sanctum", "rites")
        _wait(session, cid, 7)
        assert "17 temporary hit points" in " ".join(rested(session, cid, "long"))


def test_home_is_a_safe_place_to_sleep(engine) -> None:
    from dndllm26.game.progression import _safe_to_rest

    with Session(engine) as session:
        cid = _founded(session, "garden")
        assert _safe_to_rest(session, cid)


def test_wealth_counts_what_is_at_home(engine) -> None:
    from dndllm26.game.tally import campaign_tally

    with Session(engine) as session:
        cid = _founded(session, "storehouse", gold=1000)
        give_order(session, cid, "storehouse", "buy:500")
        _wait(session, cid, 7)
        assert campaign_tally(session, cid)["fortune"] >= 1000


def test_the_catalog_says_why_not(engine) -> None:
    with Session(engine) as session:
        cid = _founded(session, "garden")
        shown = view(session, cid)
        why = {one["key"]: one["why_not"] for one in shown["catalog"]}
        assert "garden" not in why and why["library"] == "" and "level 13" in why["pub"]
        assert "spellcaster" in why["arcane_study"]
        assert fits(BY_KEY["pub"], _hero(session, cid))
        sleep_until_morning(session, cid)
        assert shown["bastion"]["at_home"]

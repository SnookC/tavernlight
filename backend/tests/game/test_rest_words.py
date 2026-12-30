""" "I find an inn and sleep" is a long rest, whatever button the player didn't press."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game import rest_words
from dndllm26.game.clock import current_time
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.rest_words import rest_asked
from tests.game.test_gm_quests import _ready


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


@pytest.mark.parametrize(
    ("move", "kind"),
    [
        ("I find a clean inn for the night and sleep.", "long"),
        ("I go to bed.", "long"),
        ("I go home to sleep.", "long"),
        ("I head home to bed.", "long"),
        ("I walk back to my room to sleep.", "long"),
        ("I go to the priest and ask him to sleep outside.", ""),
        ("The guards go home to bed.", ""),
        ("I take a long rest.", "long"),
        ("We make camp for the night.", "long"),
        ("I set up camp here and sleep until dawn", "long"),
        ("sleep", "long"),
        ("I'm tired. I call it a night.", "long"),
        ("I spend the night at the inn.", "long"),
        ("I rest until morning.", "long"),
        ("I get some sleep, then go to the market in the morning.", "long"),
        ("I take a short rest.", "short"),
        ("I sit down and rest for an hour.", "short"),
        ("I catch my breath and bandage my wounds.", "short"),
        ("All right. I'll sleep here tonight, if I may.", "long"),
        ("If you don't mind, I'll go to bed.", "long"),
        ("I say goodnight to Jorun and the watch, go home to my inn and sleep.", "long"),
        ("After supper I go to bed.", "long"),
        ("When night falls we go to sleep.", "long"),
        ("I say that I go to sleep.", ""),
        ("Before I go to bed I read the letter.", ""),
        ("After I sleep I go to the market.", ""),
        ("When everybody sleeps I climb out of the window.", ""),
        ("Can I sleep here?", ""),
        ("I look for a place to sleep.", ""),
        ("I wait until the guard goes to sleep.", ""),
        ("I cast Sleep on the guards.", ""),
        ("I sneak past while they sleep.", ""),
        ("I pretend to go to bed.", ""),
        ("I don't want to sleep.", ""),
        ("I ask where I can sleep.", ""),
        ('"I sleep like a log," I tell her.', ""),
        ("I put the baby to sleep.", ""),
        ("I search the rest of the room.", ""),
        ("If nobody comes, I go to sleep.", ""),
        ("I sleep for three days.", ""),  # downtime
        ("I rent a room for the night.", ""),
    ],
)
def test_what_counts_as_a_rest(move: str, kind: str) -> None:
    assert rest_asked(move) == kind


def _hero(session: Session, cid: int, place: str, purse: str = "100 gp") -> Character:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.inventory_json = json.dumps([purse] if purse else [])
    hero.max_hp, hero.current_hp = 20, 4
    session.add_all([state, hero])
    session.commit()
    return hero


def _move(session: Session, cid: int, move: str):
    return prepare_action(session, campaign_id=cid, idempotency_key=move, action=move).context


def _notes(session: Session, cid: int) -> str:
    said = session.exec(
        select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System")
    ).all()
    return " ".join(said)


def test_a_night_in_town_costs_a_room_and_heals(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "Kael's stall")
        for friend in session.exec(select(Character).where(Character.role != "protagonist")).all():
            session.delete(friend)
        session.commit()
        day, _ = current_time(session, cid)
        context = _move(session, cid, "I find a clean inn for the night and sleep.")
        session.refresh(hero)
        assert hero.current_hp == 20 and json.loads(hero.inventory_json) == ["99 gp", "5 sp"]
        assert current_time(session, cid) == (day + 1, "morning")
        assert "completes a long rest" in _notes(session, cid)
        told = build_dm_prompt(context, "I find a clean inn for the night and sleep.", [])[1]
        assert "The night is over" in told and "day " + str(day + 1) in told.lower()


def test_nobody_pays_for_a_bed_in_their_own_inn(engine) -> None:
    from dndllm26.game.holdings import take_over
    from dndllm26.game.market import room_price

    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "Kael's stall")
        assert room_price(session, cid) > 0
        take_over(session, cid, "inn")
        session.commit()
        assert room_price(session, cid) == 0
        _move(session, cid, "I sleep like a stone at my inn.")
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["100 gp"]
        assert "at The Second-Best Inn, their own" in _notes(session, cid)


def test_no_coin_no_room(engine, monkeypatch) -> None:
    monkeypatch.setattr(rest_words, "_dice", lambda: Die(1))
    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "Market square", purse="")
        day, _ = current_time(session, cid)
        context = _move(session, cid, "I go to sleep.")
        session.refresh(hero)
        assert hero.current_hp == 4 and current_time(session, cid) == (day, "night")
        assert "rest is broken" in _notes(session, cid)
        told = build_dm_prompt(context, "I go to sleep.", [])[1]
        assert "never got their rest" in told and "The night is over" not in told


def test_a_short_rest_spends_the_hit_dice_it_needs(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "The old mill")
        when = current_time(session, cid)
        context = _move(session, cid, "I take a short rest.")
        session.refresh(hero)
        assert hero.current_hp > 4 and "hit di" in _notes(session, cid)
        assert current_time(session, cid) == when
        assert "An hour's rest" in build_dm_prompt(context, "I take a short rest.", [])[1]


def test_in_the_morning_a_night_has_passed(engine) -> None:
    from dndllm26.game.clock import _set

    for time, move, nights in (
        ("evening", "In the morning I tell Ines Valdry that the meetings are over.", 1),
        ("night", "After breakfast I set off for the dead garden.", 1),
        ("evening", "The next day we go to the market.", 1),
        ("afternoon", "Next morning I go back to Brock's shop, as we agreed.", 1),
        ("morning", "The next morning I go back to the mill.", 1),
        ("morning", "In the morning I like to walk.", 0),
        ("evening", "I ask if she will be there in the morning.", 0),
        ("evening", "In the morning, I promise him, you'll have your money.", 0),
    ):
        with Session(engine) as session:
            cid = _ready(session)
            _hero(session, cid, "The Stonehill Inn")
            _set(session, cid, 5, time)
            session.commit()
            context = _move(session, cid, move)
            assert current_time(session, cid)[0] == 5 + nights, move
            told = build_dm_prompt(context, move, [])[1]
            assert ("what the hero does this morning" in told) is bool(nights)


def test_supper_and_bed_after_a_long_day(engine) -> None:
    from dndllm26.game.clock import _set
    from dndllm26.game.fatigue import mark_rested

    for time, move, nights in (
        ("afternoon", "I take a room at an inn, eat a hot supper and go to bed early.", 1),
        ("afternoon", "I go to bed.", 1),
        ("morning", "I go to bed.", 0),
        ("morning", "I potter about until evening and then go to bed.", 1),
        ("morning", "I spend my day getting ready: I buy arrows, eat well, and sleep.", 1),
    ):
        with Session(engine) as session:
            cid = _ready(session)
            _hero(session, cid, "The Stonehill Inn")
            _set(session, cid, 5, time)
            mark_rested(session, cid, 5)
            session.commit()
            _move(session, cid, move)
            assert current_time(session, cid)[0] == 5 + nights, (time, move)


def test_twice_in_one_day_does_no_good(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "The Stonehill Inn")
        _move(session, cid, "I go to bed.")
        when = current_time(session, cid)
        session.exec(select(Turn)).all()
        hero.current_hp = 3
        session.add(hero)
        from dndllm26.db.models import ActionRequest

        for one in session.exec(select(ActionRequest)).all():
            one.status = "complete"
            session.add(one)
        session.commit()
        context = _move(session, cid, "I sleep some more.")
        session.refresh(hero)
        assert hero.current_hp == 3 and current_time(session, cid) == when
        assert "only just woke" in build_dm_prompt(context, "I sleep some more.", [])[1]


@pytest.mark.parametrize(("move", "nights"), [
    ("I go home, sleep, and next morning I buy The Grand Theater, if it's for sale.", 1),
    ("I finish my ale and the next morning I go to the docks.", 1),
    ("I go to bed early at home. Next morning I ride out to the farm before sunrise.", 1),
    ("I ask about the farm. Next morning they all ride out.", 0),
    ("I ask when he'll be back, and the next day I'll come again.", 0),
    ('I say "sleep on it, and next morning we talk".', 0),
])  # fmt: skip
def test_and_the_next_morning(engine, move, nights) -> None:
    from dndllm26.game.clock import _set
    from dndllm26.game.fatigue import mark_rested

    with Session(engine) as session:
        cid = _ready(session)
        _hero(session, cid, "The Stonehill Inn")
        _set(session, cid, 5, "evening")
        mark_rested(session, cid, 5)
        session.commit()
        _move(session, cid, move)
        assert current_time(session, cid)[0] == 5 + nights


@pytest.mark.parametrize(("place", "move", "home"), [
    ("Grand Bazaar", "I go home to my Counting House, eat supper, and sleep.", True),
    ("Grand Bazaar", "I walk home and go to bed.", True),
    ("Grand Bazaar", "I find a clean inn for the night and sleep.", False),
    ("The Black Forest", "I walk home and go to bed.", False),
])  # fmt: skip
def test_home_is_where_the_bed_is(engine, place, move, home) -> None:
    """Cora went home to her Counting House, and slept at her inn."""
    from dndllm26.game.bastions.house import at_home, found

    with Session(engine) as session:
        cid = _ready(session)
        hero = _hero(session, cid, "The Stonehill Inn")
        hero.level = 5
        session.add(hero)
        found(session, cid, "Cora's Counting House", "Inn", ["garden", "storehouse"])
        _hero(session, cid, place)
        _move(session, cid, move)
        assert at_home(session, cid) is home
        assert ("takes a room at the inn" in _notes(session, cid)) is (
            not home and place == "Grand Bazaar"
        )


def test_not_tonight_says_nothing_of_the_morning_after(engine) -> None:
    from dndllm26.game.holdings import take_over
    from dndllm26.game.play import persist_narrative
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        cid = _ready(session)
        _hero(session, cid, "Harbor")
        take_over(session, cid, "inn")
        session.commit()
        move = "Tomorrow, not tonight. I go to my inn and sleep."
        ready = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)
        here = ready.context.world.current_location
        assert here == "The Second-Best Inn"
        update = WorldUpdate(location=here, objective="", summary="", choices=("Go.",), said=move)
        persist_narrative(
            session, request_id=ready.request_id, world_update=update, dm_text="The sun rises."
        )
        assert current_time(session, cid)[1] == "morning"


@pytest.mark.parametrize(("time", "slept"), [("evening", True), ("morning", False)])
def test_in_the_morning_comes_after_a_night(engine, time: str, slept: bool) -> None:
    from dndllm26.game.clock import _set

    with Session(engine) as session:
        cid = _ready(session)
        _hero(session, cid, "The Stonehill Inn")
        _set(session, cid, 5, time)
        session.commit()
        _move(session, cid, "I finish my ale. In the morning I look for the crooked tower.")
        assert current_time(session, cid) == ((6, "morning") if slept else (5, "morning"))

"""The world keeps time: days pass, nights fall, and the GM always knows when it is."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.clock import time_in_words, advance_clock, current_time, sleep_until_morning
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def _ready(session: Session) -> int:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def test_a_new_campaign_starts_on_day_one_in_the_morning(engine) -> None:
    with Session(engine) as session:
        assert current_time(session, _ready(session)) == (1, "morning")


def test_time_moves_forward_and_night_turns_into_a_new_day(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        advance_clock(session, campaign_id, "evening")
        assert current_time(session, campaign_id) == (1, "evening")
        advance_clock(session, campaign_id, "Night")
        advance_clock(session, campaign_id, "dawn")
        assert current_time(session, campaign_id) == (2, "dawn")
        advance_clock(session, campaign_id, "dawn")
        assert current_time(session, campaign_id) == (2, "dawn")
        advance_clock(session, campaign_id, "teatime")
        assert current_time(session, campaign_id) == (2, "dawn")


def test_a_long_rest_wakes_the_party_next_morning(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        advance_clock(session, campaign_id, "afternoon")
        sleep_until_morning(session, campaign_id)
        assert current_time(session, campaign_id) == (2, "morning")
        from dndllm26.game.progression import rest_party

        advance_clock(session, campaign_id, "night")  # a whole day later
        rest_party(session, campaign_id, "long", 0, dice=Calm())
    with Session(engine) as fresh:  # the rest's new day must be saved, not just pending
        assert current_time(fresh, campaign_id) == (3, "morning")


def test_the_story_moves_the_clock(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="t-0001",
            action="I wait for dusk.",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        update = WorldUpdate(
            location="Gate", objective="Go", summary="Dusk.", choices=(), time_of_day="evening"
        )
        persist_narrative(
            session, request_id=action.request_id, dm_text="Dusk.", world_update=update
        )
        session.commit()
        assert current_time(session, campaign_id) == (1, "evening")


def test_the_gm_and_the_journal_know_the_time(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        advance_clock(session, campaign_id, "night")
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I knock.", [])
        assert "Time: Day 1, night" in story
        _system, helper = build_world_update_messages("Story.", context.world)
        assert "time_of_day" in helper and "It is now night" in helper
        clock = campaign_detail(session, campaign_id, turn_limit=10)["clock"]
        assert (clock["day"], clock["time"]) == (1, "night")


class Calm:
    """A rest die that never rolls an interruption."""

    def randint(self, _low: int, _high: int) -> int:
        return 6


def _dm_turn(session: Session, campaign_id: int) -> None:
    from dndllm26.db.models import Turn

    session.add(Turn(campaign_id=campaign_id, speaker="DM", content="The day goes on."))
    session.commit()


def test_a_new_day_tells_the_gm_the_world_moved_on_once(engine) -> None:
    from dndllm26.game.clock import fresh_day

    with Session(engine) as session:
        campaign_id = _ready(session)
        assert not fresh_day(session, campaign_id)
        advance_clock(session, campaign_id, "evening")
        session.commit()
        assert not fresh_day(session, campaign_id)  # same day, nothing to report
        sleep_until_morning(session, campaign_id)
        session.commit()
        assert fresh_day(session, campaign_id)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I wake.", [])
        assert "A new day has begun" in story
        _dm_turn(session, campaign_id)  # the GM has now opened the day
        assert not fresh_day(session, campaign_id)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I eat.", [])
        assert "A new day has begun" not in story


def test_each_day_has_steady_weather_the_gm_and_journal_see(engine) -> None:
    from dndllm26.game.clock import WEATHER, weather_for

    with Session(engine) as session:
        campaign_id = _ready(session)
        today = weather_for(campaign_id, 1)
        assert today in [name for name, _w in WEATHER] and today == weather_for(campaign_id, 1)
        days = {weather_for(campaign_id, day) for day in range(1, 60)}
        assert len(days) >= 4  # it changes from day to day
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I step outside.", [])
        assert f"Weather today: {today}" in story and "only when outdoors" in story
        assert campaign_detail(session, campaign_id, turn_limit=10)["clock"]["weather"] == today


def test_a_wobble_back_one_step_is_not_a_new_day(engine) -> None:
    """The model sometimes writes "evening" just after "night". That mustn't cost a day (and
    with it a sleepless night); a real new day jumps back further, like night to dawn."""
    with Session(engine) as session:
        campaign_id = _ready(session)
        for said in ("night", "evening", "night", "evening"):
            advance_clock(session, campaign_id, said)
        assert current_time(session, campaign_id) == (1, "night")
        advance_clock(session, campaign_id, "dawn")
        assert current_time(session, campaign_id) == (2, "dawn")
        advance_clock(session, campaign_id, "evening")
        advance_clock(session, campaign_id, "morning")
        assert current_time(session, campaign_id) == (3, "morning")


def _move(session: Session, cid: int, number: int, place: str, **changes: str) -> None:
    move = prepare_action(session, campaign_id=cid, idempotency_key=f"wear-{number:03}",
                          action="I look around.", prompt_history_limit=5, stale_seconds=900)  # fmt: skip
    update = WorldUpdate(location=place, objective="", summary="", choices=("Go on.",), **changes)
    persist_narrative(
        session, request_id=move.request_id, dm_text="A quiet hour.", world_update=update
    )
    session.commit()


def test_the_day_wears_on_when_the_story_forgets_the_time(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        for number in range(8):
            _move(session, cid, number, "Bazaar")
        assert current_time(session, cid) == (1, "morning")
        _move(session, cid, 8, "Bazaar")
        assert current_time(session, cid) == (1, "afternoon")
        # Going places takes longer than talking.
        for number, place in enumerate(("Mill", "Bazaar", "Farm", "Inn"), start=10):
            _move(session, cid, number, place)
        assert current_time(session, cid) == (1, "evening")


def test_a_day_never_ends_by_itself(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _move(session, cid, 1, "Inn", time_of_day="night")
        for number in range(2, 20):
            _move(session, cid, number, "Inn")
        assert current_time(session, cid) == (1, "night")


@pytest.mark.parametrize(("move", "time"), [
    ("I climb onto the empty stage at midnight and call out: Ghost! Who killed you?", "night"),
    ("I wait until dawn.", "dawn"),
    ("After dark I sneak into the yard.", "night"),
    ("I meet her at noon by the well.", "afternoon"),
    ("What happened at midnight?", ""),
    ("I ask him what he does at night.", ""),
    ("\"Come back at dawn,\" I say.", ""),
    ("I look at the night sky.", ""),
    ("I knock on the door.", ""),
    ("I keep watch by the stove all evening, until the last plate has gone out.", "evening"),
    ("I play cards the whole night.", "night"),
    ("I go to the Mint after hours, and hide where I can see the door.", "night"),
    ("I meet him at the docks tonight.", "evening"),
    ("I slip in under cover of darkness.", "night"),
    ("I ask him to come tonight.", ""),
    ("I look around the market all day.", "evening"),
    ("Do they work all night here?", ""),
    ("I ask if they were here all evening.", ""),
])  # fmt: skip
def test_the_time_a_move_names_is_the_time(move: str, time: str) -> None:
    assert time_in_words(move) == time

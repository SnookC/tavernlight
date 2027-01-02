"""“I want the box.” It lies somewhere, it's found, it goes into the pack, and it's handed over."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game import jobs
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.finds import open_find, take_in_words
from dndllm26.game.job_list import JOBS
from dndllm26.game.play import _track_quests
from dndllm26.game.places import already_here, head_of
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.standoff import standoff_line
from dndllm26.game.wanted import client_line, turns_up, wanted
from dndllm26.rehearsal.regular import Regular
from tests.game.test_messenger import _update, _with_jobs

FOUND = (
    "As you search the boathouse thoroughly, you spot a loose floorboard near the back corner. Carefully prying it up, you discover a hidden strongbox "
    "wedged beneath."
)
BOX = "goldsmith's strongbox"


def _pack(session: Session, cid: int) -> list[str]:
    session.flush()
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
    return json.loads(hero.inventory_json)


def _after(session, cid, move, place, told, gained=(), won=True, failed=False) -> list[str]:
    return turns_up(session, cid, move, place, told, gained, won=won, failed=failed)


def test_a_search_that_succeeds_finds_it_and_then_its_taken_and_brought_back(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        _after(session, cid, "Search the boathouse from end to end.", job["spot"], FOUND)
        assert open_find(session, cid) == [BOX] and BOX not in _pack(session, cid)
        # The same find isn't laid out twice, and then it's taken.
        _after(session, cid, "Search again.", job["spot"], FOUND)
        assert open_find(session, cid) == [BOX]
        _after(session, cid, "I take the strongbox.", job["spot"], "The bandits watch you.", won=False)  # fmt: skip
        assert _pack(session, cid).count(BOX) == 1
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert said[-1] == f"In your pack: the {BOX}. {job['who']} is waiting for it."
        context = build_campaign_context(session, cid, turn_limit=10)
        assert context.world.in_hand == (f"Bring {job['who']} the {BOX}.",)
        assert "nobody looks for it any more" in " ".join(context.world.jobs)
        assert jobs.jobs_view(session, cid)["taken"][0]["has"] == BOX
        told = f"{job['who'].split()[0]}’s eyes light up at the sight of the box. “You've got it!”"
        _track_quests(session, cid, _update(said=f"I bring {job['who']} the strongbox."), told)
        session.flush()
        assert not jobs.open_jobs(session, cid) and BOX not in _pack(session, cid)
        paid = session.exec(select(GameEvent).where(GameEvent.event_type == jobs.PAID)).all()
        assert len(paid) == 1


def test_the_card_and_the_words_take_it_as_well(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        _after(session, cid, "Search the boathouse.", job["spot"], FOUND)
        take_in_words(session, cid, "I take everything.")
        assert BOX in _pack(session, cid) and wanted(session, cid)[0].held


@pytest.mark.parametrize(
    ("move", "told", "held"),
    [
        ("I lift the box out.", "You lift the strongbox out of its hole; it's the size of a pig.", True),
        ("I grab the strongbox and run.", "A strongbox sits under the workbench, and you are out of the door with it.", True),
        ("I look around.", "There is no sign of the strongbox, and nothing under the boards.", False),
        ("I look around.", "“You'll find the strongbox under the floor,” he says.", False),
        ("I ask about the strongbox.", "He shrugs.", False),
    ],
)  # fmt: skip
def test_taken_or_only_spoken_of(engine, move, told, held) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        _after(session, cid, move, job["spot"], told)
        assert (BOX in _pack(session, cid)) == held
        assert not open_find(session, cid)


def test_nothing_turns_up_somewhere_else_or_when_it_went_wrong(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        _after(
            session,
            cid,
            "Search the market.",
            "the market square",
            "You discover a hidden strongbox.",
        )
        _after(session, cid, "Search.", job["spot"], FOUND, won=False, failed=True)
        assert not open_find(session, cid)


def test_what_the_scene_gave_isnt_counted_twice(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        kept = _after(session, cid, "I search.", job["spot"], FOUND, ("locked strongbox", "rope"))
        assert kept == ["rope"] and BOX in _pack(session, cid)


def test_every_thing_has_a_noun_that_somebody_says(engine) -> None:
    for job in JOBS:
        if job.wants:
            assert not job.gives and job.wants == job.wants.strip().lower()
    assert sum(bool(job.wants) for job in JOBS) >= 11


def test_the_client_isnt_in_the_boathouse(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        known = jobs.for_the_gm(session, cid)
        who = job["who"]
        line = client_line(f"Talk the job over with {who}.", known, "Grig glares at you.")
        assert line.startswith(f"{who}, a goldsmith, isn't where the last scene was")
        assert not client_line(f"Talk the job over with {who}.", known, f"{who} looks up.")
        assert not client_line(f"I ask Grig about {who}.", known, "Grig glares at you.")
        assert not client_line("I ask Grig.", known, "Grig glares at you.")
        session.add(Turn(campaign_id=cid, speaker="DM", content="Grig glares at you."))
        session.commit()
        _system, prompt = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), f"I go back to {who}.", [])  # fmt: skip
        assert "isn't where the last scene was" in prompt


GLARE = (
    "Jorik’s eyes flash with irritation. “You heard us the first time,” he growls, his blade now half-drawn. “Leave while you still can.” Grig nods.",
    "Jorik’s glare hardens as you explain yourself. “We’ve been clear,” he says. His hand tightens on the hilt of his blade.",
    "Jorik’s suspicion deepens. His grip tightens on his blade. “Get out of here before we decide to teach you a lesson.”",
)  # fmt: skip


def test_the_third_threat_names_a_price_and_the_fifth_is_meant() -> None:
    asks = "Look for something you have missed."
    assert not standoff_line(asks, GLARE[:2])
    assert "Jorik says what it would take" in standoff_line(asks, GLARE)
    assert "draws and attacks" in standoff_line(asks, [*GLARE, *GLARE[:2]])
    assert "gives way" in standoff_line(asks, GLARE, won=True)
    assert "draws and attacks" in standoff_line(asks, GLARE, won=False)
    assert "nobody follows" in standoff_line("I walk away.", GLARE)
    calm = "Jorik lowers his blade. “Get out,” he growls, but his hand is off the hilt."
    assert not standoff_line(asks, [calm, *GLARE])
    assert not standoff_line(asks, ["The sea is calm.", *GLARE])


def test_what_a_place_is_in_a_word() -> None:
    words = {"a boathouse": "boathouse", "a broken tower on the cliffs": "tower", "Sallow Fen": "Sallow Fen", "the rooftops of the old quarter": "rooftops",
             "a card room behind a barber's": "card room", "the wreck of the Amity": "wreck", "the narrow house on Candle Row": "narrow house"}  # fmt: skip
    assert {spot: head_of(spot) for spot in words} == words


def test_going_where_you_are_is_going_further_in() -> None:
    assert "further in" in already_here("I go to the boathouse.", "Boathouse")
    assert not already_here("I go to the market.", "Boathouse")
    assert not already_here("I look at the boathouse.", "Boathouse")


def test_the_boathouse_by_the_forest_road(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "strongbox")
        head = head_of(job["spot"])
        _after(session, cid, "Search.", "the forest road", f"You search the {head}. {FOUND}")
        assert open_find(session, cid) == [BOX]


def test_the_regular_brings_it_back(engine) -> None:
    regular = Regular(None, random.Random(1))  # type: ignore[arg-type]
    job = {
        "title": "The Box That Walked",
        "who": "Edric Voss",
        "pay": 40,
        "spot": "a boathouse",
        "has": "",
    }
    assert regular.errand({"jobs": {"taken": [job]}}, "the road") == "I go to the boathouse."
    assert (
        regular.errand({"jobs": {"taken": [job]}}, "the road", "You stand in the boathouse.") == ""
    )
    job = {**job, "has": BOX}
    assert (
        regular.errand({"jobs": {"taken": [job]}}, "the road")
        == f"I go back to Edric Voss and bring them the {BOX}."
    )


def test_what_stands_in_plain_sight_can_be_taken(engine) -> None:
    """The sea-green trunk stood in the corner for eighteen moves, and the hero went on looking for it."""
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "trunk")
        scenes = (
            "The man crosses his arms. “It's mine,” he says, pointing at the sea-green trunk in the corner.",
            "“They say that there's a sea-green trunk,” he says.",
            "The old actor steps closer to the sea-green trunk, his gaze wary.",
            "As you reach into the sea-green trunk, a splinter bites your finger.",
        )
        for number, told in enumerate(scenes):
            session.add(Turn(campaign_id=cid, speaker="DM", content=told))
            session.flush()
            _after(session, cid, "Inspect it.", job["spot"], told, won=False)
            assert bool(open_find(session, cid)) == (number == 3), told
        assert open_find(session, cid) == ["sea-green trunk"]
        _after(session, cid, "I take the trunk.", job["spot"], "He shouts after you.", won=False)
        assert "sea-green trunk" in _pack(session, cid)


def test_a_rumor_of_it_isnt_the_thing(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "trunk")
        for told in (
            "There is no sign of the sea-green trunk.",
            "You're looking for the sea-green trunk, and find dust.",
            "The sea-green trunk must be somewhere else.",
        ) * 2:
            session.add(Turn(campaign_id=cid, speaker="DM", content=told))
            session.flush()
            _after(session, cid, "Look around.", job["spot"], told, won=False)
        assert not open_find(session, cid)

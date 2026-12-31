"""A quiet road has something to show now and then."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from dndllm26.game import wayside
from dndllm26.game.campaigns import add_event
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.wayside import ANY, WAYSIDES, _met, come_upon, fitting, wayside_line
from dndllm26.game.wilds import LANDS
from tests.game.party import make_party
from tests.game.test_clock import _ready
from tests.game.test_road_encounters import Die


def test_each_is_whole_and_every_land_has_some() -> None:
    assert len(WAYSIDES) >= 60
    for key, (lands, seen, known) in WAYSIDES.items():
        assert lands == ANY or set(lands.split()) <= set(LANDS), key
        assert not seen.endswith(".") and seen[0].islower(), key
        assert known.endswith((".", "!")) and len(seen) < 160 and len(known) < 220, key
    for land in LANDS:
        assert len(fitting(land)) > len(fitting("nowhere")), land


@pytest.mark.parametrize(("roll", "note", "shown"), [(5, 3, True), (5, 4, False), (20, 3, False)])
def test_one_quiet_journey_in_three(engine, monkeypatch, roll: int, note: int, shown: bool) -> None:
    import dndllm26.game.play as play_module

    monkeypatch.setattr(play_module, "ROAD_DIE", Die(roll))
    monkeypatch.setattr(wayside, "last_note", lambda *_a: note)
    with Session(engine) as session:
        cid = _ready(session)
        move = "We set off along the north road."
        ready = prepare_action(session, campaign_id=cid, idempotency_key="trip", action=move)
        told = build_dm_prompt(ready.context, move, [])[1]
        assert ("On the way the party comes upon" in told) is shown
        assert bool(ready.context.world.wayside) is shown


def test_none_twice_and_gone_once_it_is_told(engine, monkeypatch) -> None:
    monkeypatch.setattr(wayside, "ONE_IN", 1)  # something every time
    with Session(engine) as session:
        cid = _ready(session)
        count = len(fitting("swamp"))
        for journey in range(count):
            come_upon(session, cid, "We cross the marsh.", trouble=False, note=3 * journey + 3)
            session.flush()
        keys = [one["key"] for _id, one in _met(session, cid)]
        assert len(set(keys)) == count == len(keys) and set(keys) == set(fitting("swamp"))
        assert wayside_line(session, cid)
        add_event(session, cid, "dm_response", {})
        session.flush()
        assert wayside_line(session, cid) == ""


def test_journeys_that_follow_each_other_differ(engine) -> None:
    """Each journey takes three turns, so their numbers go up by three."""
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        met = 0
        for note in range(100, 160, 3):
            before = len(_met(session, cid))
            come_upon(session, cid, "I set out along the road", trouble=False, note=note)
            session.flush()
            met += len(_met(session, cid)) > before
        assert 1 <= met <= 14

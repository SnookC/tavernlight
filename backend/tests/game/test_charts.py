"""Treasure maps: a few landmarks, a few clues, and one square that fits them all."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game import charts
from dndllm26.game.clock import _set, current_time
from dndllm26.game.evening import bones
from dndllm26.game.finds import open_find
from tests.game.party import make_party, protagonist
from tests.game.test_bones import in_town

MAP = "treasure map of Widow's Heath"


def carrying(session: Session, *, there: bool = True) -> int:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps(["longsword", MAP])
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == campaign_id)
    ).first() or WorldState(campaign_id=campaign_id)
    state.current_location = "Widow's Heath" if there else "The Gilded Otter, a tavern"
    session.add_all([hero, state])
    _set(session, campaign_id, 3, "morning")
    session.commit()
    return campaign_id


def test_every_map_has_one_answer_and_no_idle_clue() -> None:
    for number in range(120):
        chart = charts.draw(f"seed{number}")
        assert chart == charts.draw(f"seed{number}")
        open_ground = [cell for cell in charts.CELLS if cell not in chart.marks.values()]
        fits = [
            cell
            for cell in open_ground
            if all(clue.fits(cell, chart.marks) for clue in chart.clues)
        ]
        assert fits == [chart.spot], number
        assert all(one.steps >= 3 for one in chart.clues if one.kind == "walk")
        assert 2 <= len(chart.clues) <= 6 and 6 <= len(chart.marks) <= 7
        for clue in chart.clues:  # leave one out, and it isn't settled any more
            rest = [one for one in chart.clues if one is not clue]
            assert (
                len(
                    [
                        cell
                        for cell in open_ground
                        if all(one.fits(cell, chart.marks) for one in rest)
                    ]
                )
                > 1
            )


def test_the_clues_say_what_they_mean() -> None:
    marks = {"oak": (4, 4), "well": (0, 4), "rock": (8, 8)}
    assert (
        charts.Clue("side", "oak", side="north").text == "It lies further north than the split oak."
    )
    assert charts.Clue("side", "oak", side="north").fits((7, 3), marks)
    assert not charts.Clue("side", "oak", side="north").fits((7, 4), marks)
    due = charts.Clue("due", "oak", side="east")
    assert due.fits((6, 4), marks) and not due.fits((6, 5), marks) and not due.fits((2, 4), marks)
    walk = charts.Clue("walk", "oak", steps=3)
    assert walk.fits((5, 6), marks) and not walk.fits((5, 5), marks) and "3 squares" in walk.text
    near = charts.Clue("near", "oak", than="well")
    assert near.fits((5, 4), marks) and not near.fits((1, 4), marks)


def test_a_map_in_the_pack_is_shown_without_its_answer(engine) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session, there=False)
        (seen,) = charts.view(session, campaign_id)
        assert seen["item"] == MAP and seen["place"] == "Widow's Heath" and not seen["here"]
        assert "travel to Widow's Heath" in seen["say"]
        assert len(seen["marks"]) >= 6 and seen["clues"] and seen["dug"] == []
        assert "spot" not in json.dumps(seen)
        with pytest.raises(ConflictError):
            charts.dig(session, campaign_id, MAP, 0, 0)


def test_digging_in_the_right_place(engine) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session)
        chart = charts.draw(charts.seed_of(campaign_id, MAP))
        note = charts.dig(session, campaign_id, MAP, *chart.spot)
        assert "chest" in note and open_find(session, campaign_id)
        assert MAP not in json.loads(protagonist(session, campaign_id).inventory_json)
        assert charts.view(session, campaign_id) == []
        told = " ".join(one.content for one in session.exec(select(Turn)).all())
        assert "Widow's Heath" in told
        with pytest.raises(NotFoundError):
            charts.dig(session, campaign_id, MAP, 0, 0)


def test_three_holes_a_day(engine) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session)
        chart = charts.draw(charts.seed_of(campaign_id, MAP))
        wrong = [
            cell for cell in charts.CELLS if cell != chart.spot and cell not in chart.marks.values()
        ]
        for cell in wrong[:3]:
            assert "Nothing" in charts.dig(session, campaign_id, MAP, *cell)
        assert current_time(session, campaign_id) == (3, "evening")
        (seen,) = charts.view(session, campaign_id)
        assert seen["left"] == 0 and len(seen["dug"]) == 3
        with pytest.raises(ConflictError):
            charts.dig(session, campaign_id, MAP, *wrong[3])
        _set(session, campaign_id, 4, "morning")
        with pytest.raises(ConflictError):
            charts.dig(session, campaign_id, MAP, *wrong[0])  # that hole is there already
        charts.dig(session, campaign_id, MAP, *chart.spot)
        assert open_find(session, campaign_id)


def test_nobody_digs_up_a_landmark(engine) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session)
        chart = charts.draw(charts.seed_of(campaign_id, MAP))
        with pytest.raises(ConflictError):
            charts.dig(session, campaign_id, MAP, *next(iter(chart.marks.values())))


def test_a_new_map_is_never_of_a_place_already_dug_up(engine) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session)
        given = {charts.new_map(session, campaign_id, random.Random(n)) for n in range(400)}
        assert MAP not in given and len(given) > 15
        assert all(one.startswith("treasure map of ") for one in given)


def test_whoever_is_cleaned_out_may_leave_a_map_behind(engine, monkeypatch) -> None:
    monkeypatch.setattr(bones, "regulars", lambda *_: ["orla"])
    monkeypatch.setattr(charts, "LEFT_AT_THE_TABLE", 1.0)
    with Session(engine) as session:
        from tests.game.test_bones import Dice

        campaign_id = in_town(session, gold=100)
        for _game in range(10):
            table = bones.table(session, campaign_id)
            if not table["players"]:
                break
            bones.act(
                session, campaign_id, "deal", who="orla", stake=5, dice=Dice(6, 6, 5, 2, 6, 6, 6)
            )
            table = bones.act(session, campaign_id, "roll", dice=Dice(3))
        assert "map" in table["game"]["result"]["text"]
        assert any(
            "treasure map" in one
            for one in json.loads(protagonist(session, campaign_id).inventory_json)
        )


def test_some_chests_have_a_map_in_them() -> None:
    from dndllm26.game.finds import with_a_map

    lots = [with_a_map(["10 gp"], random.Random(n), {"Widow's Heath"}) for n in range(600)]
    found = [one[-1] for one in lots if len(one) == 2]
    assert 40 < len(found) < 130 and MAP not in found


def test_the_storyteller_leaves_the_spade_to_the_player(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        campaign_id = carrying(session)
        told = build_campaign_context(session, campaign_id, turn_limit=4).world.chart
        assert "Widow's Heath" in told and "don't say where" in told
        campaign_id = carrying(session, there=False)
        assert build_campaign_context(session, campaign_id, turn_limit=4).world.chart == ""


@pytest.mark.parametrize(
    ("place", "there"),
    [("Edge of Widow's Heath", True), ("Widow’s Heath, by the dry well", True), ("The road to Widow's Heath", False), ("Heath House", False)],
)  # fmt: skip
def test_on_the_road_is_not_there_yet(engine, place: str, there: bool) -> None:
    with Session(engine) as session:
        campaign_id = carrying(session)
        state = session.exec(select(WorldState)).one()
        state.current_location = place
        session.add(state)
        session.commit()
        assert charts.view(session, campaign_id)[0]["here"] is there

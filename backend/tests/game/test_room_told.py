"""What the map shows and what the scene says are the same room."""

from __future__ import annotations

import pytest

from dndllm26.game.delves.told import RoomTold, goes_somewhere, next_moves, true_to_the_room

BALCONY = RoomTold(
    "the Weather Balcony", "a gilded cock, a rain gauge full of something that isn't rain, and a very long drop",
    ("east", "west"), True,
)  # fmt: skip
PASSAGE = (
    "As you push the brass shutter, a faint hiss of air escapes, and the door slides open to reveal a narrow "
    "passage, lit by a single flickering candle. Pim, the cook's boy, stands at the end of it. “Madam, I wasn't "
    "expecting anyone,” he stammers.\n\nNorth of you, the passage continues into the darkness. West, the brass "
    "shutter leads back to the orrery."
)


def test_a_scene_about_another_room_gets_the_right_one_in_front() -> None:
    told = true_to_the_room(PASSAGE, BALCONY)
    assert told.startswith("This is the Weather Balcony: a gilded cock, a rain gauge")
    assert "North of you" not in told and "West, the brass shutter" in told and "Pim" in told


@pytest.mark.parametrize(
    "told",
    [
        "You step out on the Weather Balcony, and the wind takes your hat. There's nobody here but the hat.",
        "A gilded cock turns on its rod above a rain gauge. It's a long way down, and the railing knows it.",
    ],
)
def test_a_scene_that_has_the_room_in_it_is_left_alone(told: str) -> None:
    assert true_to_the_room(told, BALCONY) == told


def test_later_on_only_the_ways_are_put_right() -> None:
    later = RoomTold(BALCONY.name, BALCONY.look, BALCONY.sides, False)
    told = true_to_the_room(PASSAGE, later)
    assert told.startswith("As you push") and "North of you" not in told


def test_what_people_say_and_what_the_wind_does_is_left_alone() -> None:
    told = (
        "“There's a door north of here,” says Pim, “and I wouldn't.” The wind blows from the north, over the "
        "Weather Balcony, and rattles the gilded cock."
    )
    assert true_to_the_room(told, BALCONY) == told
    assert true_to_the_room(told, None) == told and true_to_the_room("", BALCONY) == ""


def test_the_context_has_the_room(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.delves import run
    from tests.game.test_journeys import out

    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        assert build_campaign_context(session, cid, turn_limit=5).world.delve_room is None
        assert run.room_told(session, cid) is None


def test_ideas_are_about_this_room() -> None:
    room = RoomTold(
        "the Great Glass", "a very long brass barrel", ("north", "east"), False,
        ahead=(("east", "a door with seven bolts", ""), ("down", "a trapdoor", "locked")), chest="a brass case for star charts",
    )  # fmt: skip
    moves = next_moves(room, hurt=True)
    assert moves == [
        "Catch your breath before you go on.", "Open a brass case for star charts.", "Go east, through a door with seven bolts.",
        "Try to open the way down, a trapdoor.", "Search this room for anything hidden.",
    ]  # fmt: skip
    done = RoomTold(room.name, room.look, ("north",), False)
    assert next_moves(done) == ["Search this room for anything hidden.", "Go back and try another way."]  # fmt: skip
    assert goes_somewhere("Go back north.", done) and goes_somewhere("Read the charts.", done)
    assert not goes_somewhere("Continue south.", done)


def test_down_there_nobody_offers_you_the_market(engine) -> None:
    from dataclasses import replace

    from sqlmodel import Session

    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.world import _errands
    from tests.game.test_journeys import out

    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        world = replace(
            build_campaign_context(session, cid, turn_limit=5).world, trade_talk="Trade goods here (dear: salt 1 gp).", troubled=("The Mint",)
        )  # fmt: skip
        assert any("The Mint" in one for one in _errands(world))
        below = replace(world, delve_room=BALCONY)
        assert _errands(below) == next_moves(BALCONY)


def test_nobody_is_shut_in(  # the way in is the way out
) -> None:
    hall = RoomTold("the hall", "forty loaves on a step", ("up", "north"), False)
    told = (
        "The green dome's slot slides shut behind you with a soft click. The only other way out is the slot in the "
        "green dome, which now appears sealed. The stair spirals upwards along the wall, but the slot in the green "
        "dome appears sealed, blocking your exit. Forty loaves lie on the step."
    )
    assert true_to_the_room(told, hall) == (
        "The green dome's slot slides shut behind you with a soft click. The only other way out is the slot in the "
        "green dome. The stair spirals upwards along the wall. Forty loaves lie on the step."
    )
    locked = RoomTold(
        "the hall", "forty loaves", ("up", "north"), False, ahead=(("north", "a door", "locked"),)
    )
    assert true_to_the_room(told, locked) == told
    said = "“The door behind you is locked,” says the book. Forty loaves lie on the step."
    assert true_to_the_room(said, hall) == said

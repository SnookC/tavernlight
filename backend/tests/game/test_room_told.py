"""What the map shows and what the scene says are the same room."""

from __future__ import annotations

import pytest

from dndllm26.game.delves.told import RoomTold, true_to_the_room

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
    assert told.startswith("The Weather Balcony: a gilded cock, a rain gauge")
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

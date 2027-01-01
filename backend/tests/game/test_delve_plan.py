"""The plan of an old place: whole, fair, and the same every time."""

from __future__ import annotations

import pytest

from dndllm26.game.delves.plan import BACK, DC, SHUT, SIDES, SIZES, draw, route
from dndllm26.game.delves.themes import THEMES
from dndllm26.game.stories.shape import LADDERS
from dndllm26.game.traps import TRAPS

PLANS = [
    draw(f"seed {seed}", key, theme.titles[seed % len(theme.titles)], size)
    for key, theme in THEMES.items() for size in SIZES for seed in range(12)
]  # fmt: skip


def test_the_same_place_every_time() -> None:
    one, again = (draw("7:crypt", "crypt", "The Tomb", "great") for _ in range(2))
    assert one.rooms == again.rooms
    assert draw("8:crypt", "crypt", "The Tomb", "great").rooms != one.rooms


@pytest.mark.parametrize("plan", PLANS[::5], ids=lambda plan: f"{plan.title} {plan.size}")
def test_every_way_has_two_ends_that_meet(plan) -> None:
    assert len(plan.rooms) == SIZES[plan.size]
    assert len({(room.x, room.y) for room in plan.rooms}) == len(plan.rooms)
    assert len({room.name for room in plan.rooms}) == len(plan.rooms)
    for room in plan.rooms:
        assert room.ways and len({way.side for way in room.ways}) == len(room.ways)
        for way in room.ways:
            other = plan.rooms[way.to]
            dx, dy = SIDES[way.side]
            assert (other.x, other.y) == (room.x + dx, room.y + dy)
            back = other.way(BACK[way.side])
            assert back is not None and back.to == room.id and back.kind == way.kind


def test_the_heart_can_be_walked_to_and_everything_else_be_reached() -> None:
    for plan in PLANS:
        everything = set(range(len(plan.rooms)))
        hard = {
            (min(room.id, way.to), max(room.id, way.to))
            for room in plan.rooms for way in room.ways if way.kind in (*SHUT, "secret")
        }  # fmt: skip
        assert route(plan, 0, plan.heart, everything, hard), plan.title
        assert all(route(plan, 0, one, everything, set()) for one in everything - {0})
        assert len(plan.rooms[0].ways) == 1  # one way in


def test_what_waits_there() -> None:
    for plan in PLANS:
        rooms = plan.rooms
        assert rooms[0].holds == "way in" and not rooms[0].trap and not rooms[0].chest
        assert rooms[plan.heart].holds == "heart" and rooms[plan.heart].chest
        assert sum(room.holds == "foes" for room in rooms) >= 1
        assert sum(room.holds == "someone" for room in rooms) == 1
        assert 2 <= sum(bool(room.chest) for room in rooms) <= 3 + (plan.size == "great")
        assert 1 <= sum(bool(room.trap) for room in rooms) <= 2
        assert all(
            room.mood in {"asleep", "busy", "attack", "talking"}
            for room in rooms
            if room.holds in {"foes", "heart"}
        )


def test_you_only_walk_through_what_you_know() -> None:
    plan = PLANS[0]
    first = plan.rooms[0].ways[0].to
    assert route(plan, 0, first, {0}, set()) == [first]
    assert route(plan, 0, plan.heart, {0}, set()) == []
    assert DC == 15


def test_the_fourteen_sorts_are_whole() -> None:
    names = {trap.name for trap in TRAPS}
    assert len(THEMES) == 14
    titles = [title for theme in THEMES.values() for title in theme.titles]
    assert len(titles) == len(set(titles)) == 56
    for theme in THEMES.values():
        assert theme.ladder in LADDERS and len(theme.rooms) >= max(SIZES.values()) - 2
        assert set(theme.traps) <= names and len(theme.ways) == len(theme.doors) == 3
        for name, look, secret in (*theme.rooms, theme.heart):
            assert name[0].isalpha() and not look.endswith(".") and secret.endswith((".", "'"))

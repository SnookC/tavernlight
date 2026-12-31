"""Devices in old places: each can be solved, none gives itself away, and they go off after too many tries."""

from __future__ import annotations

import json
from itertools import combinations, product

import pytest

from dndllm26.game.delves import puzzles
from dndllm26.game.delves.riddles import RIDDLES, right


def solution(device: puzzles.Device) -> list:
    facts = device.facts
    return {
        "riddle": lambda: [RIDDLES[facts["riddle"]].answers[0]],
        "levers": lambda: list(facts["pulls"]),
        "dials": lambda: [facts["code"]],
        "scales": lambda: [facts["answer"]],
        "statues": lambda: [facts["faces"]],
        "floor": lambda: [row.index(sign) for row, sign in zip(device.shown["rows"], facts["path"], strict=True)],
    }[device.kind]()  # fmt: skip


@pytest.mark.parametrize("kind", puzzles.KINDS)
def test_every_device_can_be_solved_and_is_the_same_each_time(kind: str) -> None:
    for number in range(60):
        device = puzzles.make(f"seed{number}", kind)
        assert device == puzzles.make(f"seed{number}", kind)
        moves = solution(device)
        assert all(puzzles.fits(device, move) for move in moves)
        state = puzzles.after(device, moves)
        assert state.solved and not state.sprung, (kind, number)
        start = puzzles.after(device, [])
        assert not start.solved and not start.sprung and start.left > 0
        assert puzzles.hint(device, [])


@pytest.mark.parametrize("kind", puzzles.KINDS)
def test_another_try_is_another_device(kind: str) -> None:
    assert puzzles.make("here", kind, 0) != puzzles.make("here", kind, 1)


def test_the_answer_is_nowhere_in_what_is_shown() -> None:
    for number in range(20):
        riddle = puzzles.make(f"s{number}", "riddle")
        assert set(riddle.shown) == {"text"}
        dials = puzzles.make(f"s{number}", "dials")
        assert "code" not in json.dumps(dials.shown)
        assert "path" not in puzzles.make(f"s{number}", "floor").shown


def test_a_riddle_takes_the_answer_in_the_players_own_words() -> None:
    echo = next(one for one in RIDDLES if "echo" in one.answers)
    for words in (
        "An echo!",
        "echo",
        "It's an echo.",
        "I say: the echo",
        "the answer is an echo",
        "Is it an echo?",
    ):
        assert right(echo, words), words
    for words in ("", "a shadow", "I don't know", "an echo or a shadow"):
        assert not right(echo, words), words
    assert len({one.asks for one in RIDDLES}) == len(RIDDLES) >= 30
    for one in RIDDLES:
        assert not any(right(other, one.answers[0]) for other in RIDDLES if other is not one), (
            one.answers[0]
        )


def test_three_wrong_answers_set_it_off() -> None:
    device = puzzles.make("x", "riddle")
    state = puzzles.after(device, ["a cabbage", "a duck"])
    assert state.left == 1 and not state.sprung
    assert puzzles.after(device, ["a cabbage", "a duck", "my aunt"]).sprung


def test_six_levers_have_one_way_to_stand_up() -> None:
    for number in range(20):
        device = puzzles.make(f"l{number}", "levers")
        ways = [
            pulls for count in range(7) for pulls in combinations(range(6), count)
            if puzzles.after(device, list(pulls)).solved
        ]  # fmt: skip
        assert ways == [tuple(device.facts["pulls"])]


def test_the_grains_count_what_is_right() -> None:
    device = puzzles.make("d", "dials")
    object.__setattr__(device, "facts", {"code": ["sun", "sun", "moon", "star"]})
    past = puzzles.after(
        device, [["sun", "moon", "sun", "wave"], ["star", "star", "star", "star"]]
    ).past
    assert (past[0]["white"], past[0]["grey"]) == (1, 2)
    assert (past[1]["white"], past[1]["grey"]) == (1, 0)


def test_the_verse_leaves_one_way_for_the_statues_to_stand() -> None:
    """Read the verse as a player would, and see that only one answer fits all of it."""
    sides = puzzles.SIDES
    for number in range(60):
        device = puzzles.make(f"v{number}", "statues")
        fits = []
        for faces in product(range(4), repeat=4):
            by = dict(
                zip((one.removeprefix("the ") for one in puzzles.STATUES), faces, strict=True)
            )
            good = True
            for line in device.shown["verse"]:
                one = line.split()[1]
                rest = line.split(" ", 2)[2].rstrip(".")
                other = next((name for name in by if f"the {name}" in rest), None)
                if other is None:
                    good &= sides[by[one]] == rest.split()[-1]
                else:
                    turn = (
                        0
                        if "looks where" in rest
                        else 2
                        if "back" in rest
                        else 1
                        if "right hand" in rest
                        else 3
                    )
                    good &= by[one] == (by[other] + turn) % 4
            if good:
                fits.append([sides[one] for one in faces])
        assert fits == [device.facts["faces"]]


def test_a_sunk_tile_costs_a_try_and_no_ground() -> None:
    device = puzzles.make("f", "floor")
    good = solution(device)
    bad = (good[0] + 1) % puzzles.WIDE
    state = puzzles.after(device, [bad, good[0]])
    assert state.now == 1 and state.left == 2 and state.past[0]["sunk"] == [[0, bad]]


def test_nonsense_is_no_move() -> None:
    for kind, moves in {
        "riddle": ["", 3, "x" * 500], "levers": [6, -1, "one"], "dials": [["sun"], ["sun", "sun", "sun", "cow"]],
        "scales": [[], [1, 1], [999]], "statues": [["north"], ["up", "up", "up", "up"]], "floor": [4, "sun"],
    }.items():  # fmt: skip
        device = puzzles.make("n", kind)
        assert not any(puzzles.fits(device, move) for move in moves), kind

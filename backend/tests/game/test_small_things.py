"""A wreck in the mountains, a line from the book in the mouth of a vagrant, and Inspiration for None."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Campaign
from dndllm26.game import jobs
from dndllm26.game.arrivals import without_a_line_from_the_book
from dndllm26.game.job_list import BY_KEY, JOBS
from dndllm26.game.nemesis import _the
from dndllm26.game.prompts import safe_second_person_narration
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.game.world import _real_reason
from tests.game.test_jobs import _town

BOOK = "The great hall smells of beeswax and old quarrels. Seven courses, seven wines, and only one door between the kitchen and the hall. They have given you a velvet chair."
VAGRANT = "A hooded figure with a small satchel stops and peers into the shadows, muttering to himself about the rain and the guard."
LINE = "Seven courses, seven wines, and only one door between the kitchen and the hall."


def test_a_line_from_the_book_stands_where_it_belongs() -> None:
    assert without_a_line_from_the_book(f"{VAGRANT} {LINE}", BOOK, []) == VAGRANT
    assert without_a_line_from_the_book(BOOK, BOOK, []) == BOOK
    assert LINE not in without_a_line_from_the_book(f"{LINE} {VAGRANT}", BOOK, [BOOK])
    assert without_a_line_from_the_book(f"{LINE} {VAGRANT}", BOOK, ["Rain."]).startswith(LINE)
    assert without_a_line_from_the_book(VAGRANT, "", []) == VAGRANT


def test_no_wreck_in_the_mountains(engine) -> None:
    assert not jobs._fits(BY_KEY["wreck"], "A mountain pass with one inn")
    assert jobs._fits(BY_KEY["wreck"], "A harbor town where nobody asks questions")
    assert jobs._fits(BY_KEY["letter"], "A mountain pass with one inn")
    with Session(engine) as session:
        cid = _town(session, level=1)
        campaign = session.get(Campaign, cid)
        campaign.title, campaign.setting = "The pass", "A mountain pass with one inn."
        session.add(campaign)
        session.commit()
        boards = [jobs._board(session, cid, ago) for ago in range(40)]
        assert all(one["key"] not in {"wreck", "lighthouse", "nets", "wanted_ship"} for board in boards for one in board)  # fmt: skip
        assert all(len(board) == jobs.OFFERED for board in boards)


def _update(said: str) -> WorldUpdateOutput:
    return WorldUpdateOutput(
        location="", objective="", summary="", choices=[], inspiration_awarded=said
    )


def test_none_is_no_reason() -> None:
    for said in ("None", "none.", "N/A", "No", "nothing"):
        assert _real_reason(_update(said)) == ""
    assert _real_reason(_update("None of them would go, so you did"))


def test_who_beat_whom() -> None:
    assert _the("Guard 2", "beat you once, and wants to do it properly") == "The guard who beat you"
    assert _the("Guard", "ran, and was laughed at for it") == "The guard who got away"
    line = safe_second_person_narration("Bram Sedge lays down all weapons and surrenders to Guard.", "Bram Sedge")  # fmt: skip
    assert line == "You lay down all weapons and surrender to Guard."


def test_the_desert_has_its_own_work() -> None:
    sands = {job.key for job in JOBS if jobs._fits(job, "A desert town on the caravan road")}
    assert {"echo_well", "salt", "sandglass"} <= sands and not {"wreck", "snow_bell"} & sands
    high = {job.key for job in JOBS if jobs._fits(job, "A mountain pass with one inn")}
    assert {"snow_bell", "bellwether", "footprints"} <= high and "salt" not in high
    assert all(key in BY_KEY for key in jobs._NEEDS)
    assert len(JOBS) >= 93

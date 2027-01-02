"""“We leave at first light,” said the tax collector, and the day that hadn't been was paid for."""

from sqlmodel import Session

from dndllm26.game.campaigns import add_event
from dndllm26.game.jobs import jobs_view, open_jobs, take_job, under_way
from tests.game.test_jobs import _town


def _scene(session: Session, cid: int, place: str) -> None:
    add_event(session, cid, "choices_updated", {"location": place, "choices": []})
    session.flush()


def test_a_job_is_not_done_where_it_was_taken(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        assert under_way(session, cid, offer["title"], "Town of Eldoria"), "nobody took it"
        take_job(session, cid, offer["key"])
        session.flush()
        spot = open_jobs(session, cid)[0]["spot"]
        assert not under_way(session, cid, offer["title"], "Town of Eldoria")
        _scene(session, cid, "Town of Eldoria")
        assert not under_way(session, cid, offer["title"], "Town of Eldoria")
        assert under_way(session, cid, offer["title"], spot)
        _scene(session, cid, spot)
        assert under_way(session, cid, offer["title"], "Town of Eldoria")


def test_after_a_while_the_story_may_call_the_place_something_else(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        for at in range(4):
            _scene(session, cid, f"Somewhere else {at}")
        assert under_way(session, cid, offer["title"], "Town of Eldoria")

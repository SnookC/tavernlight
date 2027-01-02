"""A letter in the right hands is a letter delivered, whatever she does with it then. And a letter that nobody takes
says nothing about the baron's dinner."""

from __future__ import annotations

import random

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Quest
from dndllm26.game import jobs
from dndllm26.game.jobs import BY_KEY, delivered
from dndllm26.game.play import _track_quests
from dndllm26.game.types import WorldUpdate
from tests.game.test_jobs import _town

TAKES = (
    "The wary woman’s expression softens. She steps forward, hesitantly taking the letter from your hand. “Thank you,” she whispers, "
    "her fingers tightening around the envelope. “Please, leave now.”"
)
WONT = "The recipient takes a step back. “Who are you?” they demand, and push the letter back to you. Your attempt to deliver it has failed, and the guard looks at you as if you were dead already."  # fmt: skip


def _with_jobs(session: Session, *keys: str) -> tuple[int, list[dict]]:
    cid = _town(session, level=3)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
    offers = [jobs._offer(BY_KEY[key], [hero], random.Random(2)) for key in keys]
    for offer in offers:
        jobs.give(session, cid, offer, milestone=1)
    session.commit()
    return cid, offers


@pytest.mark.parametrize(
    ("move", "there", "told", "done"),
    [
        ('I hold out a hand with the letter. "This is for you."', True, TAKES, True),
        ("I give her the sealed letter.", True, TAKES, True),
        ("I give her the letter.", True, WONT, False),
        ("I give her the letter.", False, TAKES, False),
        ("I ask her who wrote the letter.", True, TAKES, False),
    ],
)
def test_delivered_is_delivered(engine, move, there, told, done) -> None:
    with Session(engine) as session:
        cid, (offer,) = _with_jobs(session, "letter")
        place = offer["spot"] if there else "the market square"
        assert delivered(session, cid, move, place, told) == (offer["title"] if done else "")


def _update(**more) -> WorldUpdate:
    return WorldUpdate(location="the market square", objective="", summary="", choices=(), **more)


def test_only_the_job_that_it_was_about_is_lost(engine) -> None:
    with Session(engine) as session:
        cid, (letter, dinner) = _with_jobs(session, "letter", "taster_job")
        _track_quests(
            session, cid, _update(said="Deliver the letter", quest_failed=dinner["title"]), WONT
        )
        session.flush()
        status = {one.title: one.status for one in session.exec(select(Quest)).all()}
        assert status[dinner["title"]] == "active" and status[letter["title"]] == "active"
        gone = f"{dinner['who']} falls face down into the soup. He is dead before anybody has put down a spoon, and the dinner is over."
        _track_quests(
            session, cid, _update(said="I watch him eat", quest_failed=dinner["title"]), gone
        )
        session.flush()
        status = {one.title: one.status for one in session.exec(select(Quest)).all()}
        assert status[dinner["title"]] == "failed" and status[letter["title"]] == "active"

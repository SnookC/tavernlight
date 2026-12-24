"""Deals said in the story are the deals in the Journal."""

from __future__ import annotations


import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Quest
from dndllm26.game.holdings import holdings_view
from dndllm26.game.jobs import jobs_view, open_jobs
from dndllm26.game.offers import without_settled
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.types import WorldUpdate
from dndllm26.game.ventures import at_work, ventures_view
from tests.game.test_crafting import _hero, _pack


def _say(session: Session, cid: int, move: str):
    return prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)


def test_money_put_in_is_a_venture_and_is_paid_once(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=8)
        one = ventures_view(session, cid)["offers"][1]
        move = f"Sounds good! I put 200 gold into {one['who']}'s plan."
        ready = _say(session, cid, move)
        assert [(each["key"], each["stake"]) for each in at_work(session, cid)] == [
            (one["key"], 200)
        ]
        assert _pack(session, hero) == ["800 gp"]
        assert "The move closes a deal" in build_dm_prompt(ready.context, move, [])[1]
        update = WorldUpdate(location="Market square", objective="", summary="", choices=("Go.",),
                             items_lost=("200 gp",))  # fmt: skip
        persist_narrative(session, request_id=ready.request_id, world_update=update,
                          dm_text="You hand over 200 gold pieces.")  # fmt: skip
        session.commit()
        assert _pack(session, hero) == ["800 gp"]


def test_a_business_can_be_bought_in_a_sentence(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session)
        one = holdings_view(session, cid)["for_sale"][0]
        _say(session, cid, f"Deal! I buy {one['title']} for {one['price']} gold.")
        assert [each["key"] for each in holdings_view(session, cid)["owned"]] == [one["key"]]
        assert _pack(session, hero) == [f"{1000 - one['price']} gp"]


def test_a_job_is_taken_by_name(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        one = jobs_view(session, cid)["offers"][0]
        _say(session, cid, f"I'll take {one['who']}'s job.")
        assert [each["title"] for each in open_jobs(session, cid)] == [one["title"]]
        assert (
            one["title"] in session.exec(select(Quest.title).where(Quest.campaign_id == cid)).all()
        )


@pytest.mark.parametrize(
    "words",
    [
        "Should I put 200 gold into {who}'s plan?",
        "I ask {who} about investing 200 gold.",
        "Maybe I put 200 gold into {who}'s plan.",
        "I put {who}'s letter away.",
        "I put 200 gold on the table.",
        "I give {who} my hand.",
        "I put 90,000 gold into {who}'s plan.",
    ],
)
def test_talk_is_no_deal(engine, words: str) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=8)
        who = ventures_view(session, cid)["offers"][1]["who"]
        _say(session, cid, words.format(who=who))
        assert not at_work(session, cid) and _pack(session, hero) == ["1000 gp"]


def test_only_the_coins_that_went_are_forgiven(engine) -> None:
    from dndllm26.game.deals import _paid

    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        _paid(session, cid, 200)
        session.flush()
        gained, lost = without_settled(session, cid, ["note"], ["200 gp", "5 gp", "coins", "rope"])
        assert gained == ["note"] and lost == ["5 gp", "rope"]
        assert without_settled(session, cid, [], ["200 gp"])[1] == ["200 gp"]

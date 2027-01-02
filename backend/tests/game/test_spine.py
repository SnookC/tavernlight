"""A story of the player's own gets something behind it, once, at its beginning, and only if it makes sense."""

from __future__ import annotations

import asyncio

from sqlmodel import Session, select

from dndllm26.core.errors import ModelResponseError
from dndllm26.db.models import Campaign, GameEvent, Quest, Turn
from dndllm26.game.behind import NOT_YET, behind, story_behind
from dndllm26.game.mysteries import mysteries
from dndllm26.game.spine import GAVE_UP, SPINE, SpineOutput, needs_one, work_it_out
from tests.game.test_jobs import _town

GOOD = {
    "truth": "Osbert the miller let the dam fail, because his brother's field lies below it. He has hated him since their father's will, and now he is ashamed.",
    "people": [
        {"name": "Petronel", "is_a": "woman", "who": "a field hand who wants to know who let the water out", "says": "Forty ducks, and not one of them wet."},
        {"name": "Osbert", "is_a": "man", "who": "the miller, who counts his sacks and avoids his brother", "says": "It's a dry sort of flood"},
        {"name": "Wilmet", "is_a": "woman", "who": "the innkeeper, who has seen the sluice key", "says": "\"I don't gossip. I mention.\""},
    ],
    "places": ["the sluice, with a new chain", "the mill", "the drowned field", "the inn with one dry step"],
    "happens": ["The water rises to the churchyard wall.", "The brother's cow is found on the roof.", "Somebody throws a key into the pond.", "The bridge is carried off in the night.", "The mill wheel stops, and the miller is gone."],
    "ends": "the brothers have spoken, or one of them has drowned",
    "question": "The Open Sluice",
    "behind_it": "Osbert, the miller",
    "clues": ["The chain on the sluice is new, and was cut from the outside.", "The brother owes money to the innkeeper, and his field was insured.", "There is river weed on Osbert's good boots."],
    "where": "the mill",
    "goal": "find out who opened the sluice",
}  # fmt: skip


class _Models:
    utility_model = "u"

    def __init__(self, answer: dict | None) -> None:
        self.answer, self.asked = answer, []

    async def chat_structured(self, _system, user, schema, **_more):
        self.asked.append(user)
        if self.answer is None:
            raise ModelResponseError("no")
        return schema.model_validate(self.answer)


def _own(session: Session, scenes: int = 1) -> int:
    cid = _town(session, level=1)
    campaign = session.get(Campaign, cid)
    campaign.setting = "A wet valley with a mill, two brothers and a great many ducks."
    session.add(campaign)
    for turn in session.exec(select(Turn).where(Turn.campaign_id == cid, Turn.speaker == "DM")).all():  # fmt: skip
        session.delete(turn)
    for at in range(scenes):
        session.add(Turn(campaign_id=cid, speaker="DM", content=f"Petronel stands in the water, for the {at}th time."))  # fmt: skip
    session.commit()
    return cid


def test_it_is_worked_out_once(engine) -> None:
    with Session(engine) as session:
        cid = _own(session)
        assert needs_one(session, cid) and behind(session, cid) == ""
    models = _Models(GOOD)
    assert asyncio.run(work_it_out(engine, models, cid))
    assert "Petronel stands in the water" in models.asked[0]
    with Session(engine) as session:
        story = story_behind(session, cid)
        assert story is not None and story.riddle.who == "Osbert" and len(story.happens) == 5
        told = behind(session, cid)
        assert "Osbert the miller let the dam fail" not in told and NOT_YET in told
        assert "Osbert (a man) - the miller, and has something they'd rather not speak of; talks like this: “It's a dry sort of flood.”" in told  # fmt: skip
        assert "“I don't gossip. I mention.”" in told
        quest = session.exec(select(Quest).where(Quest.campaign_id == cid, Quest.title == "The Open Sluice")).one()  # fmt: skip
        assert quest.objective == "Find out who opened the sluice."
        assert mysteries(session, cid)["The Open Sluice"].clues[2].endswith("good boots.")
        assert not needs_one(session, cid)
    assert not asyncio.run(work_it_out(engine, models, cid)) and len(models.asked) == 1


def test_half_an_answer_is_none(engine) -> None:
    with Session(engine) as session:
        cid = _own(session)
    for bad in ({**GOOD, "behind_it": "the Shadow Lord"}, {**GOOD, "clues": ["A clue."]}):
        assert not asyncio.run(work_it_out(engine, _Models(bad), cid))
    with Session(engine) as session:
        kinds = session.exec(select(GameEvent.event_type).where(GameEvent.campaign_id == cid)).all()
        assert kinds.count(GAVE_UP) == 2 and SPINE not in kinds
        assert not needs_one(session, cid), "twice is enough"
        assert behind(session, cid) == ""
    with Session(engine) as session:
        other = _own(session)
    assert not asyncio.run(work_it_out(engine, _Models(None), other))


def test_whoever_is_in_the_middle_of_a_story_keeps_it(engine) -> None:
    with Session(engine) as session:
        assert not needs_one(session, _own(session, scenes=4))
        assert not needs_one(session, _own(session, scenes=0))
    assert SpineOutput.model_validate(GOOD).question == "The Open Sluice"

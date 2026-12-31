"""No two campaigns begin in the same tavern."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening
from dndllm26.game.adventure_store import take_up_story
from dndllm26.game.beginnings import ANY, BEGINNINGS, fitting
from dndllm26.game.catalog import CLASSES
from dndllm26.game.openings import complete_opening, prepare_opening, reset_opening
from dndllm26.game.prompts import build_campaign_intro_messages
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def test_each_class_has_one_of_its_own() -> None:
    general = [text for tags, text in BEGINNINGS if tags == ANY]
    assert len(BEGINNINGS) >= 40 and len({text for _tags, text in BEGINNINGS}) == len(BEGINNINGS)
    for text in general:
        assert text.endswith((".", "'")) and len(text) < 220, text
    for klass in CLASSES:
        assert set(fitting(klass)) - set(general), klass
    assert set(fitting("Fighter", "criminal")) - set(fitting("Fighter"))


def _told(session: Session, cid: int, key: str) -> str:
    ready = prepare_opening(session, campaign_id=cid, idempotency_key=key)
    told = build_campaign_intro_messages(ready.context, [])[1]
    complete_opening(
        session, opening_id=ready.opening_id, narration="Rain.",
        world_update=WorldUpdate(location="A ferry", objective="Cross", summary="", choices=("Go.",)),
    )  # fmt: skip
    session.commit()
    return told


def test_another_opening_is_another_beginning(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        first = _told(session, cid, "first-opening")
        assert "begin in the middle of this" in first
        reset_opening(session, cid)
        again = _told(session, cid, "second-opening")
        assert "begin in the middle of this" in again and again != first


def test_an_adventure_brings_its_own(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        take_up_story(session, cid, 1)
        opening = session.exec(
            select(CampaignOpening).where(CampaignOpening.campaign_id == cid)
        ).first()
        if opening is not None:
            opening.status = "needed"
            session.add(opening)
            session.commit()
        told = _told(session, cid, "story-opening")
        assert "begin in the middle of this" not in told and "plays the adventure" in told

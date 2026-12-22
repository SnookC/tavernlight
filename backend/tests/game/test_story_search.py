from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Campaign, Turn
from dndllm26.game.story_search import search_story


def _campaign(session: Session, *turns: tuple[str, str]) -> int:
    campaign = Campaign(title="Search", setting="A town.", tone="calm")
    session.add(campaign)
    session.flush()
    for speaker, content in turns:
        session.add(Turn(campaign_id=campaign.id, speaker=speaker, content=content))
    session.commit()
    return campaign.id


def test_finds_old_moments_newest_first_with_the_match_in_a_short_snippet(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(
            session,
            ("DM", "The innkeeper, a stout woman named Berta Hollow, wipes the bar. " + "x" * 300),
            ("Player", "I ask Berta about the mill."),
            ("DM", "Nothing to see here."),
        )
        hits = search_story(session, cid, "berta")
    assert [hit["speaker"] for hit in hits] == ["Player", "DM"]
    assert hits[1]["snippet"].startswith("The innkeeper, a stout woman named Berta Hollow")
    assert len(hits[1]["snippet"]) <= 200 and hits[1]["snippet"].endswith("…")
    assert hits[0]["turn_number"] == 2 and hits[1]["turn_number"] == 1


def test_a_match_deep_in_a_long_reply_is_shown_in_context(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(
            session, ("DM", "a" * 500 + " the silver key is under the stone " + "b" * 500)
        )
        (hit,) = search_story(session, cid, "silver key")
    assert hit["snippet"].startswith("…") and "silver key" in hit["snippet"]


def test_short_or_empty_searches_find_nothing_and_system_notes_are_skipped(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session, ("System", "Campaign created."), ("DM", "A cat."))
        assert search_story(session, cid, " ") == []
        assert search_story(session, cid, "a") == []
        assert search_story(session, cid, "campaign created") == []


def test_percent_and_underscore_are_matched_literally(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session, ("DM", "Prices rose 50% overnight."), ("DM", "Nothing here."))
        assert len(search_story(session, cid, "50%")) == 1
        assert search_story(session, cid, "_") == []

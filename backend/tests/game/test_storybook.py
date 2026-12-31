"""The campaign as a book to keep."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from html.parser import HTMLParser

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.db.models import FallenHero, NpcMemory, Quest, Turn, now_utc
from dndllm26.game.campaigns import add_event
from dndllm26.game.storybook import SCENES, _quotes, _roman, chapters, story_book
from dndllm26.main import create_app
from tests.game.party import make_party

_VOID = {"meta", "img", "input", "br", "link"}


class _Whole(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        if tag not in _VOID:
            self.open.append(tag)

    def handle_endtag(self, tag) -> None:
        assert self.open.pop() == tag, tag


def _play(session: Session, cid: int, place: str, scenes: int, day: int, start) -> object:
    when = start
    add_event(session, cid, "clock", {"day": day, "time": "morning"}).created_at = when
    for at in range(scenes):
        when += timedelta(minutes=1)
        session.add(
            Turn(
                campaign_id=cid,
                speaker="Player",
                content=f"I look <behind> door {at}.",
                created_at=when,
            )
        )
        session.add(
            Turn(
                campaign_id=cid,
                speaker="Roll",
                content="Wisdom (Perception): 1d20 = 12: success",
                created_at=when,
            )
        )
        session.flush()
        session.add(
            Turn(
                campaign_id=cid,
                speaker="DM",
                content=f"{place} creaks.\n\nA cat & a dog.",
                created_at=when,
            )
        )
        event = add_event(session, cid, "choices_updated", {"location": place, "choices": []})
        event.created_at = when
        session.add(event)
    session.flush()
    return when


def test_a_chapter_for_each_place(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        when = _play(session, cid, "The Gull Inn, Saltmarsh", SCENES + 1, 1, now_utc())
        when = _play(session, cid, "The lighthouse", SCENES + 1, 2, when)
        _play(session, cid, "The Gull Inn, Saltmarsh", 3, 4, when)
        session.add(
            NpcMemory(
                campaign_id=cid, name="Tilda", attitude="loyal", notes_json='["You saved her boat"]'
            )
        )
        session.add(FallenHero(campaign_id=cid, name="Old Bert"))
        session.add(
            Quest(campaign_id=cid, title="Light the lamp", objective="x", status="complete")
        )
        session.add(
            Turn(campaign_id=cid, speaker="DM", content="Epilogue\n\nYou hang up your sword.")
        )
        session.commit()
        cut = chapters(session, cid)
        assert len(cut) == 3 and sum(len(one.turns) for one in cut) >= 3 * (2 * SCENES + 5)
        book = story_book(session, cid)
        titles = re.findall(r'<span class="number">Chapter (\w+)</span>([^<]+)</h2>', book)
        assert titles == [
            ("One", "The Gull Inn"),
            ("Two", "The lighthouse"),
            ("Three", "The Gull Inn II"),
        ]
        assert "I look &lt;behind&gt; door 3." in book and "A cat &amp; a dog." in book
        assert (
            'class="dice">Wisdom (Perception)' in book
            and "Old Bert" in book
            and "You saved her boat" in book
        )
        assert (
            "<h2>Epilogue</h2><p>You hang up your sword.</p>" in book and "Light the lamp" in book
        )
        assert "Campaign created." not in book
        page = _Whole()
        page.feed(book)
        assert page.open == []


def test_printers_marks() -> None:
    assert (
        _quotes('"It\'s late," she says. "Go."')
        == "\u201cIt\u2019s late,\u201d she says. \u201cGo.\u201d"
    )
    assert [_roman(number) for number in (2, 4, 9, 14)] == ["II", "IV", "IX", "XIV"]


def test_an_empty_tale_is_a_thin_book(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        assert "The company" in story_book(session, cid)


def test_through_the_api(settings) -> None:
    with TestClient(create_app(settings)) as client:
        hero = client.post("/api/heroes", json={"name": "Vex"}).json()
        made = client.post("/api/campaigns", json={
            "title": "Salt & Lanterns", "setting": "x", "tone": "y", "protagonist_id": hero["id"]}).json()  # fmt: skip
        got = client.get(f"/api/campaigns/{made['id']}/book")
        assert got.status_code == 200 and got.headers["content-type"].startswith("text/html")
        assert (
            "-book.html" in got.headers["content-disposition"] and "Salt &amp; Lanterns" in got.text
        )
        assert client.get("/api/campaigns/99/book").status_code == 404
        assert json.dumps(made)

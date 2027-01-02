"""What's written down in the story is kept word for word, and says the same thing the second time."""

from collections.abc import Generator

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from dndllm26.db.models import Campaign, Turn
from dndllm26.game.papers import for_the_gm, papers, same_words, written_in


def what(told: str) -> list[tuple[str, str, str]]:
    return [(one.kind, one.title, one.text) for one in written_in(told)]


@pytest.mark.parametrize(
    ("told", "found"),
    [
        (
            "You spot a note tacked to a nearby tree. It reads: “Seek Rufina Dell near the river.”",
            ("letter", "A note", "Seek Rufina Dell near the river."),
        ),
        (
            "You see a note attached to the crate: “Brock Larkin, take the lantern.”",
            ("letter", "A note", "Brock Larkin, take the lantern."),
        ),
        (
            "Above the door hangs a sign. Painted on it in red are the words “NO SINGING”.",
            ("sign", "A sign", "NO SINGING"),
        ),
        (
            "Carved into the lintel, in letters worn smooth, is the inscription “What was lent is owed.”",
            ("stone", "An inscription", "What was lent is owed."),
        ),
        (
            "A wanted poster on the wall announces “ONE HUNDRED GOLD for the Red Sash”.",
            ("sign", "A wanted poster", "ONE HUNDRED GOLD for the Red Sash"),
        ),
        (
            "The first page of the journal says: “I have begun to count the steps.”",
            ("page", "A page", "I have begun to count the steps."),
        ),
    ],
)
def test_what_is_written_is_told_from_what_is_said(told: str, found: tuple[str, str, str]) -> None:
    assert what(told) == [found]


@pytest.mark.parametrize(
    "told",
    [
        "“I read the note,” she says, “and I burned it.”",
        "She nods towards the note on the tree and says, “I heard about the water.”",
        "She holds up the letter and smiles: “You see? He did write.”",
        "Marla sets the ledger down: “Three hundred gold. That's what you owe me.”",
        "He hands you the letter. “Read it,” he says. “It's short.”",
        "The note reads: “As you finish reading, you notice a small pouch half buried.”",
    ],
)
def test_what_people_say_is_no_letter(told: str) -> None:
    assert what(told) == []


def test_who_signed_it() -> None:
    [one] = written_in("The words on the parchment read, “Retrieve the lantern. —F.” It's damp.")
    assert (one.text, one.signed, one.raw) == (
        "Retrieve the lantern.",
        "F",
        "Retrieve the lantern. —F.",
    )


@pytest.fixture
def session() -> Generator[Session]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)  # fmt: skip
    SQLModel.metadata.create_all(engine)
    with Session(engine) as opened:
        opened.add(Campaign(id=1, title="Papers", setting_brief=""))
        opened.commit()
        yield opened


def test_everything_read_is_kept_once_and_is_gone_when_the_scene_is(session: Session) -> None:
    first = Turn(campaign_id=1, speaker="DM", content="A note lies under the cold cup. It reads: “Come alone.”")  # fmt: skip
    again = Turn(campaign_id=1, speaker="DM", content="The note still reads “Come alone.” A sign over the well says “Not for drinking”.")  # fmt: skip
    session.add(first)
    session.add(Turn(campaign_id=1, speaker="Player", content="I read the note: “Come alone.”"))
    session.add(again)
    session.commit()
    assert [one["title"] for one in papers(session, 1)] == ["A sign", "A note"]
    session.delete(again)
    session.commit()
    [kept] = papers(session, 1)
    assert (kept["text"], kept["where"]) == ("Come alone.", "A note lies under the cold cup.")
    assert for_the_gm(session, 1) == (("note", "Come alone."),)


def test_read_a_second_time_it_says_the_same() -> None:
    known = (("note", "Come alone."), ("sign", "Not for drinking"))
    assert "“Come alone.”" in same_words("I read the note again", known)
    assert "“Not for drinking”" in same_words("I look at the sign over the well", known)
    assert same_words("I burn the note", known) == ""
    assert same_words("I read the letter from my sister", known) == ""

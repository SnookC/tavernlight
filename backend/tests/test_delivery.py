"""How a line is said is in the words around it, and nobody lends their voice to somebody else."""

from __future__ import annotations

import json

import pytest

from dndllm26.voice import Cast, FEMALE_VOICES, MALE_VOICES, delivery, split_segments

FAMILY = [
    "Edmund Tallow, an old farmer",
    "Agnes Tallow, his wife",
    "Peg, a kitchen maid",
    "Brannock, a widow",
]


@pytest.mark.parametrize(
    ("around", "who", "speed", "volume"),
    [
        ("she whispers.", "Peg", 0.93, 0.6),
        ("he shouts from the barn.", "Edmund", 1.06, 1.0),
        ("she says.", "Peg", 1.0, 0.9),
        ("she says urgently.", "Peg", 1.09, 0.9),
        ("he says.", "Edmund Tallow, an old farmer", 0.94, 0.9),
        ("he growls.", "Grub, a troll", 0.86, 0.9),
    ],
)
def test_how_it_is_said(around, who, speed, volume) -> None:
    assert delivery(around, who) == (speed, volume)


def _said(text: str, **more):
    return [one for one in split_segments(text, FAMILY, "bm_george", **more) if one.speaker != "Narrator"]  # fmt: skip


def test_a_whisper_is_a_whisper() -> None:
    first, second = _said("“Don’t look round,” Peg whispers.\n\n“Run!” Edmund Tallow shouts.")
    assert first.volume < 0.7 and second.volume == 1.0 and second.speaker.startswith("Edmund")
    assert first.pause == 0.0 and second.pause > 0


def test_the_farmers_wife_says_nothing() -> None:
    (line,) = _said("“Stay with us tonight,” Edmund Tallow says.")
    assert line.speaker.startswith("Edmund")


def test_nobody_shares_a_voice_and_everybody_keeps_theirs(tmp_path) -> None:
    told = "“One more,” Agnes says. Peg nods. “Two more,” Peg says. Brannock coughs. “Three,” Brannock says."
    women = {"Agnes Tallow": "f", "Peg": "f", "Brannock": "f"}
    cast = Cast(tmp_path / "voice" / "cast.json")
    voices = [one.voice for one in _said(told, genders=women, cast=cast, campaign=7)]
    assert len(set(voices)) == 3 and set(voices) <= set(FEMALE_VOICES)
    again = Cast(tmp_path / "voice" / "cast.json")
    assert [one.voice for one in _said(told, genders=women, cast=again, campaign=7)] == voices
    assert set(json.loads((tmp_path / "voice" / "cast.json").read_text())) == {"7"}
    # Somebody of whom the game has learned that he's a man gets a man's voice.
    assert again.voice(7, "Peg", "m") in MALE_VOICES


def test_a_broken_file_is_no_reason_for_silence(tmp_path) -> None:
    (tmp_path / "cast.json").write_text("{", "utf-8")
    assert Cast(tmp_path / "cast.json").voice(1, "Peg", "f") in FEMALE_VOICES


def test_each_line_is_said_the_way_that_stands_beside_it() -> None:
    told = "“Mind your step,” whispers Hobart Lyle. “GET OUT OF MY KITCHEN!” shouts Oriane Pask. “Gladly,” he says."
    lines = [one for one in split_segments(told, [], "bm_george") if one.speaker != "Narrator"]
    assert [one.speaker for one in lines] == ["Hobart Lyle", "Oriane Pask", "Oriane Pask"]
    assert [one.volume for one in lines] == [0.6, 1.0, 0.9]
    told = "“One,” says the innkeeper. She lowers her voice. “Two.”"
    first, second = [one for one in split_segments(told, [], "bm_george") if one.speaker != "Narrator"]  # fmt: skip
    assert first.speaker == "innkeeper" and first.volume == 0.9 and second.volume == 0.6


def test_the_people_of_a_story_have_their_voices_from_the_start(engine) -> None:
    from sqlmodel import Session

    from dndllm26.api.routes.voice import _he_or_she, voice_cast
    from dndllm26.db.models import Campaign
    from dndllm26.game.adventure_store import begin_story
    from dndllm26.game.stories import BY_NUMBER
    from dndllm26.game.stories.open_stories import OPEN
    from tests.game.test_jobs import _town

    with Session(engine) as session:
        cid = _town(session, level=1)
        campaign = session.get(Campaign, cid)
        campaign.setting = OPEN[0].setting
        session.add(campaign)
        session.flush()
        people = voice_cast(session, cid)
        assert any(one.startswith("Oriane Pask") for one in people) and not any("talks like" in one for one in people)  # fmt: skip
        known = _he_or_she(session, cid, people)
        assert known["Oriane Pask"] == "f" and known["Hobart Lyle"] == "m"
    with Session(engine) as session:
        cid = _town(session, level=1)
        begin_story(session, cid, BY_NUMBER[24], met=True)
        session.flush()
        people = voice_cast(session, cid)
        assert any(one.startswith("Lucan Roe") for one in people)
        assert _he_or_she(session, cid, people)["Agnes Tallow"] == "f"


def test_he_is_not_the_cook() -> None:
    told = "“Mind your step,” whispers Hobart Lyle. “OUT!” shouts Oriane Pask. “Gladly,” he says."
    people = ["Hobart Lyle - innkeeper", "Oriane Pask - cook"]
    words = {"Hobart Lyle": "m", "Oriane Pask": "f"}
    lines = [
        one
        for one in split_segments(told, people, "bm_george", genders=words)
        if one.speaker != "Narrator"
    ]
    assert [one.speaker.split()[0] for one in lines] == ["Hobart", "Oriane", "Hobart"]
    assert lines[0].voice == lines[2].voice in MALE_VOICES and lines[1].voice in FEMALE_VOICES

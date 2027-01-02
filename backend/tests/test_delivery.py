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

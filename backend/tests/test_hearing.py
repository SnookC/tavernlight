"""What's said into the microphone becomes a move, on the player's own PC."""

from __future__ import annotations

import io
from pathlib import Path
import wave

import pytest

from dndllm26.hearing import HearingService, names_from, samples_of, set_right

np = pytest.importorskip("numpy")


def sound(seconds: float = 1.0, *, rate: int = 16_000, channels: int = 1) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as clip:
        clip.setnchannels(channels)
        clip.setsampwidth(2)
        clip.setframerate(rate)
        clip.writeframes(b"\x10\x01" * int(seconds * rate) * channels)
    return out.getvalue()


class Ear:
    def __init__(self, told: str) -> None:
        self.told, self.heard = told, 0

    def recognize(self, samples, sample_rate: int) -> str:
        assert sample_rate == 16_000 and samples.dtype == "float32"
        self.heard = len(samples)
        return self.told


def service(tmp_path: Path, told: str) -> HearingService:
    return HearingService(tmp_path, files={}, ear=lambda _folder: Ear(told), package_present=lambda: True)  # fmt: skip


def test_it_writes_down_what_was_said(tmp_path) -> None:
    ears = service(tmp_path, "  I open the chest,  and look inside. ")
    assert ears.hear(sound()) == "I open the chest, and look inside."
    assert service(tmp_path, "I nod.").hear(sound(0.1)) == "", "a click isn't a move"
    assert service(tmp_path, " . ").hear(sound()) == ""


@pytest.mark.parametrize(
    "bad", [b"", b"RIFFnothing", sound(rate=44_100), sound(channels=2), sound(41)]
)
def test_it_wants_a_sound_that_it_knows(bad) -> None:
    with pytest.raises(ValueError):
        samples_of(bad)


def test_it_knows_who_is_who() -> None:
    people = [
        "Tobiah Crane, a lighthouse keeper",
        "Nissa Tumbledown (the hero)",
        "the old ferryman",
    ]
    names = names_from(people)
    assert names == ["Tobiah", "Crane", "Nissa", "Tumbledown"]
    assert set_right("I ask Tobias about the light.", names) == "I ask Tobiah about the light."
    assert set_right("Tobias, where is Nisa?", names) == "Tobias, where is Nissa?"
    assert set_right("I go to Crete with Crane.", names) == "I go to Crete with Crane."
    assert set_right("I ask about Tuesday.", names) == "I ask about Tuesday."


def test_the_route(settings, monkeypatch, tmp_path) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    app = create_app(settings)
    with TestClient(app) as web:
        told = web.get("/api/voice/hearing").json()
        assert told["download_mb"] == 650 and told["state"] in {"missing_package", "needs_download"}
        assert web.post("/api/voice/hear", content=sound()).status_code == 409
        app.state.hearing = service(tmp_path, "Who goes there?")
        assert web.post("/api/voice/hear", content=sound(30)).json() == {"text": "Who goes there?"}
        assert web.post("/api/voice/hear", content=b"x").status_code == 422
        assert web.post("/api/voice/hear", content=b"x" * 3_000_000).status_code == 413
        assert "microphone=(self)" in web.get("/api/voice/hearing").headers["Permissions-Policy"]

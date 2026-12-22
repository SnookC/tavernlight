from __future__ import annotations

import hashlib
import io
import time
import wave

from fastapi.testclient import TestClient

from dndllm26.main import create_app
from dndllm26.voice import (
    FEMALE_VOICES,
    MALE_VOICES,
    VoiceService,
    guess_gender,
    split_segments,
    voice_for,
)

NPCS = ["Mara, a wary gate keeper with ink-stained fingers", "Old Tobin - the blacksmith"]


def test_narration_and_npc_dialogue_get_different_voices() -> None:
    text = (
        "You reach the Lantern Gate. Mara looks up from her ledger.\n\n"
        '"Another one asking about the gatehouse?" she mutters.'
    )
    segments = split_segments(text, NPCS, narrator="bm_george")
    assert [s.speaker for s in segments] == ["Narrator", "Mara", "Narrator"]
    assert segments[0].voice == "bm_george"
    assert segments[1].text == "Another one asking about the gatehouse?"
    assert segments[1].voice in FEMALE_VOICES
    assert segments[1].voice == voice_for("Mara", "f")  # same NPC, same voice every time


def test_segments_handle_quote_styles() -> None:
    curly = split_segments("Tobin grunts. “Iron won’t bend for you,” he says.", NPCS, "bm_george")
    assert [s.speaker for s in curly] == ["Narrator", "Tobin", "Narrator"]
    assert curly[1].voice in MALE_VOICES
    unmatched = split_segments('The wind howls. "Run', NPCS, "bm_george")
    assert "".join(s.text for s in unmatched).replace(" ", "") == "Thewindhowls.Run"
    assert split_segments("", NPCS, "bm_george") == []


def test_unknown_speakers_still_get_a_voice() -> None:
    segments = split_segments(
        'A hooded woman steps out. "Turn back," she warns.', NPCS, "bm_george"
    )
    assert segments[1].speaker == "Stranger" and segments[1].voice in FEMALE_VOICES


def test_long_narration_is_chunked() -> None:
    text = " ".join(f"Sentence number {i} drifts through the misty hall." for i in range(40))
    segments = split_segments(text, [], "bm_george")
    assert len(segments) > 1 and all(len(s.text) <= 400 for s in segments)


def test_gender_guess() -> None:
    assert guess_gender("she mutters") == "f"
    assert guess_gender("the old king says") == "m"
    assert guess_gender("it hisses") is None


class FakeEngine:
    calls = 0

    def create(self, text: str, voice: str, speed: float = 1.0, lang: str = "en-us"):
        FakeEngine.calls += 1
        return [0.0, 0.5, -0.5] * 100, 24_000


def _ready_service(tmp_path) -> VoiceService:
    voice_dir = tmp_path / "voice"
    voice_dir.mkdir(parents=True)
    files = {}
    for name in ("model.onnx", "voices.bin"):
        (voice_dir / name).write_bytes(name.encode())
        files[name] = ("file:///nowhere", hashlib.sha256(name.encode()).hexdigest())
    return VoiceService(
        voice_dir, files=files, engine_factory=lambda *_: FakeEngine(), package_present=lambda: True
    )


def test_status_without_package(tmp_path) -> None:
    service = VoiceService(tmp_path / "voice", package_present=lambda: False)
    assert service.status()["state"] == "missing_package"


def test_speak_returns_wav_and_caches(tmp_path) -> None:
    service = _ready_service(tmp_path)
    assert service.status()["state"] == "ready"
    FakeEngine.calls = 0
    audio = service.speak("Hello there.", "bm_george")
    with wave.open(io.BytesIO(audio)) as clip:
        assert clip.getframerate() == 24_000 and clip.getnframes() == 300
    assert service.speak("Hello there.", "bm_george") == audio
    assert FakeEngine.calls == 1


def test_bad_checksum_is_rejected_and_good_download_works(tmp_path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"model bytes")
    good = hashlib.sha256(b"model bytes").hexdigest()
    service = VoiceService(
        tmp_path / "voice",
        files={"model.onnx": (source.as_uri(), "0" * 64)},
        package_present=lambda: True,
        engine_factory=lambda *_: FakeEngine(),
    )
    assert service.status()["state"] == "needs_download"
    service.download()
    assert service.status()["state"] == "error"
    assert not (tmp_path / "voice" / "model.onnx").exists()

    service.files = {"model.onnx": (source.as_uri(), good)}
    service.download()
    assert service.status()["state"] == "ready"


def test_voice_endpoints(settings, tmp_path) -> None:
    settings.voice_dir = tmp_path / "voice"
    with TestClient(create_app(settings)) as client:
        client.app.state.voice = _ready_service(tmp_path / "svc")
        assert client.get("/api/voice/status").json()["state"] == "ready"
        response = client.post(
            "/api/voice/segments", json={"campaign_id": None, "text": 'Hi. "Stop!" he shouts.'}
        )
        assert [s["speaker"] for s in response.json()["segments"]] == [
            "Narrator",
            "Stranger",
            "Narrator",
        ]
        audio = client.post("/api/voice/speak", json={"text": "Stop!", "voice": "am_michael"})
        assert audio.status_code == 200 and audio.headers["content-type"] == "audio/wav"
        bad = client.post("/api/voice/speak", json={"text": "x", "voice": "../../etc"})
        assert bad.status_code == 422


def test_download_endpoint_runs_in_background(settings, tmp_path) -> None:
    source = tmp_path / "m.bin"
    source.write_bytes(b"abc")
    with TestClient(create_app(settings)) as client:
        client.app.state.voice = VoiceService(
            tmp_path / "voice",
            files={"m.bin": (source.as_uri(), hashlib.sha256(b"abc").hexdigest())},
            package_present=lambda: True,
            engine_factory=lambda *_: FakeEngine(),
        )
        assert client.post("/api/voice/download").status_code == 202
        for _ in range(50):
            if client.get("/api/voice/status").json()["state"] == "ready":
                break
            time.sleep(0.05)
        assert client.get("/api/voice/status").json()["state"] == "ready"


def test_attribution_uses_only_the_clause_after_the_quote() -> None:
    text = (
        "A tired keeper named Mara sits beside a brass lantern.\n\n"
        '"Another one asking about the gatehouse?" she mutters. Behind her, old Tobin hammers '
        "at his anvil. “Leave her be,” he growls."
    )
    npcs = ["Mara, a wary gate keeper", "Old Tobin - the blacksmith"]
    spoken = [s for s in split_segments(text, npcs, "bm_george") if s.speaker != "Narrator"]
    assert [s.speaker for s in spoken] == ["Mara", "Tobin"]
    assert spoken[0].voice in FEMALE_VOICES and spoken[1].voice in MALE_VOICES


def test_missing_add_on_can_be_installed_from_the_app(tmp_path) -> None:
    present = {"yes": False}
    commands: list[list[str]] = []

    def runner(command: list[str]) -> int:
        commands.append(command)
        present["yes"] = True
        return 0

    requirements = tmp_path / "requirements-voice.txt"
    requirements.write_text("kokoro-onnx>=0.4.7\n")
    service = VoiceService(
        tmp_path / "voice",
        package_present=lambda: present["yes"],
        addon_requirements=requirements,
        installer=runner,
    )
    assert service.status()["state"] == "missing_package"
    assert service.status()["can_install"] is True
    service.install_addon()
    assert commands and commands[0][-1] == str(requirements)
    assert service.status()["state"] == "needs_download"


def test_failed_add_on_install_reports_an_error(tmp_path) -> None:
    requirements = tmp_path / "requirements-voice.txt"
    requirements.write_text("kokoro-onnx\n")
    service = VoiceService(
        tmp_path / "voice",
        package_present=lambda: False,
        addon_requirements=requirements,
        installer=lambda _command: 1,
    )
    service.install_addon()
    status = service.status()
    assert status["state"] == "missing_package" and "couldn't install" in str(status["message"])


def test_install_endpoint(settings, tmp_path) -> None:
    requirements = tmp_path / "requirements-voice.txt"
    requirements.write_text("kokoro-onnx\n")
    present = {"yes": False}

    def runner(_command):
        present["yes"] = True
        return 0

    with TestClient(create_app(settings)) as client:
        client.app.state.voice = VoiceService(
            tmp_path / "voice",
            package_present=lambda: present["yes"],
            addon_requirements=requirements,
            installer=runner,
        )
        assert client.post("/api/voice/install").status_code == 202
        for _ in range(50):
            if client.get("/api/voice/status").json()["state"] == "needs_download":
                break
            time.sleep(0.05)
        assert client.get("/api/voice/status").json()["state"] == "needs_download"


def test_speech_skips_dice_math_but_keeps_the_story() -> None:
    from dndllm26.voice import speech_text

    text = (
        "You rolled a 17 against DC 15. Your boot catches the ledge. "
        "Ash hits Goblin 1 for 6 damage. Mira restores 4 HP to Ash. "
        "Ash rolls a natural 20 and rises with 1 HP. Roll 1d20+3 for Athletics (total 20). "
        "Twelve guards and 12 lanterns line the gate."
    )
    spoken = speech_text(text)
    assert "17" not in spoken and "DC" not in spoken and "1d20" not in spoken
    assert "Your boot catches the ledge." in spoken
    assert "Ash hits Goblin 1." in spoken
    assert "Mira heals Ash." in spoken
    assert "Ash rises." in spoken
    assert "12 lanterns" in spoken  # ordinary numbers in the story stay


def test_segments_endpoint_speaks_without_dice_math(settings, tmp_path) -> None:
    with TestClient(create_app(settings)) as client:
        client.app.state.voice = _ready_service(tmp_path / "svc2")
        response = client.post(
            "/api/voice/segments",
            json={"campaign_id": None, "text": "You rolled a 3 vs DC 10. The rope snaps."},
        )
        assert " ".join(s["text"] for s in response.json()["segments"]) == "The rope snaps."


def test_companions_keep_their_own_voice(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.api.routes.voice import voice_cast
    from dndllm26.db.models import WorldState
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        if state is None:
            state = WorldState(campaign_id=campaign_id)
        state.npcs_json = json.dumps(["Holt, a gruff captain"])
        session.add(state)
        session.commit()
        cast = voice_cast(session, campaign_id)
    assert "Holt, a gruff captain" in cast
    assert any(entry.startswith("Ally0, ") for entry in cast)
    assert not any(entry.startswith("Ash") for entry in cast)  # the hero is the player, not a voice

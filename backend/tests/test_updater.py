from __future__ import annotations

import importlib.util
import io
from pathlib import Path
import zipfile

import pytest

from dndllm26.desktop import is_newer

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("tavernlight_updater", ROOT / "updater.py")
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)  # type: ignore[union-attr]


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return buffer.getvalue()


def _complete(prefix: str = "tavernlight-main/") -> dict[str, str]:
    return {
        prefix + item: '{"version": "9.9.9"}' if item == "version.json" else "x"
        for item in updater.REQUIRED
    }


def test_version_comparison() -> None:
    assert is_newer("0.1.1", "0.1.0")
    assert is_newer("0.10.0", "0.9.9")
    assert is_newer("v1.0", "0.9")
    assert not is_newer("0.1.0", "0.1.0")
    assert not is_newer("0.0.9", "0.1.0")


def test_extract_accepts_a_complete_download(tmp_path) -> None:
    root = updater.extract(_zip(_complete()), tmp_path)
    assert (root / "launcher.pyw").exists()


def test_extract_rejects_incomplete_or_unsafe_downloads(tmp_path) -> None:
    files = _complete()
    files.pop("tavernlight-main/frontend/dist/index.html")
    with pytest.raises(RuntimeError, match="missing"):
        updater.extract(_zip(files), tmp_path / "a")
    evil = _complete()
    evil["tavernlight-main/../../escape.txt"] = "x"
    (tmp_path / "b").mkdir()
    with pytest.raises(RuntimeError, match="Unsafe"):
        updater.extract(_zip(evil), tmp_path / "b")
    assert not (tmp_path / "escape.txt").exists()


def test_voice_add_on_failure_does_not_block_an_update(tmp_path, monkeypatch) -> None:
    home = tmp_path / "Tavernlight"
    app = home / "app"
    app.mkdir(parents=True)
    (app / "requirements.txt").write_text("fastapi\n")
    (app / "requirements-voice.txt").write_text("kokoro-onnx>=0.4.7\n")
    python = updater.venv_python(home, windowless=False)
    python.parent.mkdir(parents=True)
    python.write_text("")
    calls: list[list[str]] = []

    class Result:
        def __init__(self, code: int) -> None:
            self.returncode, self.stdout, self.stderr = code, "", ""

    def fake_run(command, **_kwargs):
        calls.append(command)
        return Result(1 if "requirements-voice.txt" in command[-1] else 0)

    monkeypatch.setattr(updater.subprocess, "run", fake_run)
    updater.install_requirements(home, app)  # must not raise
    assert [c[-1].rsplit("/", 1)[-1].rsplit("\\", 1)[-1] for c in calls] == [
        "requirements.txt",
        "requirements-voice.txt",
    ]

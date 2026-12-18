from __future__ import annotations

from fastapi.testclient import TestClient

from dndllm26 import desktop
from dndllm26.main import create_app


def _dist(settings):
    dist = settings.app_root / "frontend" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>Tavernlight</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (settings.app_root / "secret.txt").write_text("nope", encoding="utf-8")
    return dist


def test_interface_is_served_from_the_api_port(settings) -> None:
    _dist(settings)
    with TestClient(create_app(settings)) as client:
        assert "Tavernlight" in client.get("/").text
        assert "Tavernlight" in client.get("/campaigns/7").text  # page routes fall back to index
        assert client.get("/assets/app.js").text == "console.log(1)"
        assert client.get("/api/not-a-route").status_code == 404
        assert client.get("/api/health/ready").status_code == 200
        assert "nope" not in client.get("/../secret.txt").text
        assert "nope" not in client.get("/%2e%2e/secret.txt").text


def test_same_origin_posts_from_the_api_port_are_allowed(settings) -> None:
    with TestClient(create_app(settings)) as client:
        origin = f"http://127.0.0.1:{settings.api_port}"
        response = client.post(
            "/api/heroes",
            headers={"Origin": origin},
            json={"name": "Nox", "ancestry": "Human", "character_class": "Necromancer"},
        )
        assert response.status_code == 422  # passed the origin check, failed validation


def test_alive_and_shutdown(settings, tmp_path) -> None:
    settings.vault_dir = tmp_path / "vault"
    calls: list[bool] = []
    with TestClient(create_app(settings)) as client:
        desktop.set_shutdown_callback(None)
        assert client.post("/api/desktop/shutdown").status_code == 409
        desktop.set_shutdown_callback(lambda: calls.append(True))
        try:
            body = client.get("/api/desktop/alive").json()
            assert body["can_quit"] is True
            assert body["vault_dir"].endswith("vault")
            assert client.post("/api/desktop/shutdown").status_code == 200
        finally:
            desktop.set_shutdown_callback(None)
    assert calls == [True]


def test_activity_tracker_counts_open_requests() -> None:
    tracker = desktop.ActivityTracker()
    tracker.begin()
    assert tracker.idle_seconds() == 0.0
    tracker.end()
    assert tracker.idle_seconds() >= 0.0


def _fake_install(tmp_path, monkeypatch):
    home = tmp_path / "Tavernlight"
    app = home / "app"
    app.mkdir(parents=True)
    (app / "updater.py").write_text("print('update')")
    (app / "launcher.pyw").write_text("")
    monkeypatch.setattr(desktop, "APP_DIR", app)
    monkeypatch.setattr(desktop, "_pending_update", True)
    launched: list[list[str]] = []
    monkeypatch.setattr(
        desktop.subprocess, "Popen", lambda command, **_kw: launched.append(command)
    )
    return home, app, launched


def test_updater_runs_from_tavernlights_own_folder_not_temp(tmp_path, monkeypatch) -> None:
    home, _app, launched = _fake_install(tmp_path, monkeypatch)
    monkeypatch.setenv("TEMP", str(tmp_path / "Temp"))
    desktop.run_pending_update()
    copied = home / "updater" / "tavernlight_updater.py"
    assert copied.read_text() == "print('update')"
    assert launched and launched[0][1] == str(copied)
    assert not (tmp_path / "Temp").exists()


def test_blocked_updater_reopens_tavernlight_and_explains(tmp_path, monkeypatch, settings) -> None:
    home, app, launched = _fake_install(tmp_path, monkeypatch)
    (home / "updater").mkdir()
    (home / "updater" / "tavernlight_updater.py").write_text("old")
    (home / "updater" / "tavernlight_updater.py").chmod(0o444)
    real_write = desktop.Path.write_bytes

    def blocked(self, data):
        if self.name == "tavernlight_updater.py":
            raise PermissionError(13, "Permission denied")
        return real_write(self, data)

    monkeypatch.setattr(desktop.Path, "write_bytes", blocked)
    desktop.run_pending_update()
    assert launched and launched[0][-1] == str(app / "launcher.pyw")  # Tavernlight comes back
    error = desktop.take_update_error()
    assert error and "antivirus" in error
    assert desktop.take_update_error() is None  # shown once

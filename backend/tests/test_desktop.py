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

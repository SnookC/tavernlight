"""Hero portraits: upload a picture for a party member, see it on their card, remove it."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Character
from tests.game.party import make_party

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def _setup(settings):
    from dndllm26.main import create_app

    client = TestClient(create_app(settings))
    client.__enter__()
    with Session(client.app.state.resources.engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        return client, cid, hero.id


def test_upload_show_replace_and_remove_a_portrait(settings) -> None:
    client, cid, hero_id = _setup(settings)
    try:
        url = f"/api/campaigns/{cid}/characters/{hero_id}/portrait"
        assert client.get(url).status_code == 404
        response = client.post(url, files={"file": ("me.png", PNG, "image/png")})
        assert response.status_code == 200
        shown = client.get(url)
        assert shown.status_code == 200 and shown.content == PNG
        assert shown.headers["content-type"] == "image/png"
        detail = client.get(f"/api/campaigns/{cid}").json()
        assert str(hero_id) in detail["portraits"]
        client.post(url, files={"file": ("me.jpg", JPEG, "image/jpeg")})
        assert client.get(url).headers["content-type"] == "image/jpeg"
        assert client.delete(url).status_code == 200
        assert client.get(url).status_code == 404
        assert client.get(f"/api/campaigns/{cid}").json()["portraits"] == {}
    finally:
        client.__exit__(None, None, None)


def test_only_pictures_and_not_too_big(settings) -> None:
    client, cid, hero_id = _setup(settings)
    try:
        url = f"/api/campaigns/{cid}/characters/{hero_id}/portrait"
        bad = client.post(url, files={"file": ("x.png", b"<script>alert(1)</script>", "image/png")})
        assert bad.status_code in {400, 422}
        huge = client.post(
            url, files={"file": ("big.png", PNG + b"\x00" * (6 * 1024 * 1024), "image/png")}
        )
        assert huge.status_code in {400, 413, 422}
        assert client.post(f"/api/campaigns/{cid}/characters/9999/portrait",
                           files={"file": ("me.png", PNG, "image/png")}).status_code in {404, 409}  # fmt: skip
    finally:
        client.__exit__(None, None, None)

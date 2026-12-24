from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.db.models import LoreDocument
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.main import create_app


def _create_campaign(client: TestClient, klass: str = "") -> dict[str, object]:
    hero = client.get("/api/heroes").json()[0]
    if klass:
        hero = client.post(
            "/api/heroes",
            json={
                "name": "Ana",
                "ancestry": "Dwarf",
                "character_class": klass,
                "backstory": "Sworn to a quiet god.",
            },
        ).json()
    response = client.post(
        "/api/campaigns",
        json={
            "title": "Archive Test",
            "setting": "A quiet testing ground.",
            "tone": "hopeful",
            "protagonist_id": hero["id"],
            "companion_ids": [],
            "lore_document_ids": [],
        },
    )
    assert response.status_code == 201
    return response.json()


def test_route_contracts_security_headers_and_legacy_removal(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        ready = client.get("/api/health/ready")
        assert ready.status_code == 200
        assert ready.headers["x-content-type-options"] == "nosniff"
        assert ready.headers["x-frame-options"] == "DENY"

        invalid = client.post(
            "/api/heroes",
            json={"name": "Nox", "ancestry": "Human", "character_class": "Necromancer"},
        )
        assert invalid.status_code == 422
        assert invalid.json()["code"] == "request_validation_error"

        rejected_origin = client.post(
            "/api/heroes",
            headers={"Origin": "https://example.invalid"},
            json={"name": "Nox"},
        )
        assert rejected_origin.status_code == 403
        assert rejected_origin.json()["code"] == "origin_rejected"

        assert client.get("/api/health").status_code == 404
        assert client.get("/api/health/live").status_code == 404
        assert client.get("/api/models").status_code == 404
        assert client.get("/api/rules/options").status_code == 404
        assert client.get("/api/lore/worker").status_code in {404, 405}
        assert client.post("/api/characters", json={}).status_code == 404
        assert (
            client.post("/api/campaigns/1/turns/stream", json={"content": "Wait"}).status_code
            == 404
        )


def test_declared_oversized_upload_is_rejected_before_multipart(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        response = client.post(
            "/api/lore/upload",
            content=b"small",
            headers={
                "Content-Type": "multipart/form-data; boundary=x",
                "Content-Length": str(settings.max_upload_request_bytes + 1),
            },
        )
        assert response.status_code == 413
        assert response.json()["code"] == "upload_too_large"


def test_chunked_oversized_upload_and_core_readiness_failure(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:

        def chunks():
            for _ in range(settings.max_upload_request_bytes // 65_536 + 2):
                yield b"x" * 65_536

        oversized = client.post(
            "/api/lore/upload",
            content=chunks(),
            headers={"Content-Type": "multipart/form-data; boundary=x"},
        )
        assert oversized.status_code == 413

        resources = app.state.resources
        resources.lore_worker._running = False
        readiness = client.get("/api/health/ready")
        assert readiness.status_code == 503
        assert readiness.json()["status"] == "error"


def test_campaign_rename_archive_filter_and_export(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        campaign_id = campaign["id"]
        renamed = client.patch(f"/api/campaigns/{campaign_id}", json={"title": "A Better Name"})
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "A Better Name"

        archived = client.patch(f"/api/campaigns/{campaign_id}", json={"archived": True})
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None
        assert client.get("/api/campaigns").json() == []
        assert len(client.get("/api/campaigns?include_archived=true").json()) == 1

        exported = client.get(f"/api/campaigns/{campaign_id}/export")
        assert exported.status_code == 200
        assert exported.headers["content-disposition"].endswith('filename="a-better-name.json"')
        payload = exported.json()
        assert payload["schema_version"] == 1
        assert payload["campaign"]["id"] == campaign_id
        assert payload["opening"]["status"] == "needed"
        assert payload["characters"][0]["role"] == "protagonist"
        assert payload["turns"]
        assert "action_requests" not in payload

        restored = client.patch(f"/api/campaigns/{campaign_id}", json={"archived": False})
        assert restored.json()["archived_at"] is None


def test_model_settings_validate_roles_and_confirm_lore_reindex(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        resources = app.state.resources

        async def catalog(**_options) -> list[dict[str, object]]:
            return [
                {"name": "story:latest", "capabilities": ["completion"]},
                {"name": "rules:latest", "capabilities": ["completion"]},
                {"name": "vectors:latest", "capabilities": ["embedding"]},
                {"name": "vectors:new", "capabilities": ["embedding"]},
            ]

        resources.models.model_catalog = catalog
        current = client.get("/api/settings/models")
        assert current.status_code == 200
        assert current.json()["narration_style"] == "balanced"

        invalid = client.patch(
            "/api/settings/models",
            json={
                "chat_model": "",
                "utility_model": "",
                "embed_model": "",
                "narration_style": "focused",
            },
        )
        assert invalid.status_code == 422
        assert "Choose a Dungeon Master" in invalid.json()["message"]

        with Session(resources.engine) as session:
            session.add(
                LoreDocument(
                    filename="setting.pdf",
                    storage_name="setting.pdf",
                    content_sha256="a" * 64,
                    status="ready",
                )
            )
            session.commit()

        change = {
            "chat_model": "story:latest",
            "utility_model": "rules:latest",
            "embed_model": "vectors:new",
            "narration_style": "focused",
        }
        confirmation = client.patch("/api/settings/models", json=change)
        assert confirmation.status_code == 409
        assert "requires reindexing 1 lore documents" in confirmation.json()["message"]

        saved = client.patch(
            "/api/settings/models",
            json={**change, "confirm_lore_reindex": True},
        )
        assert saved.status_code == 200
        assert saved.json()["embed_model"] == "vectors:new"
        assert saved.json()["narration_style"] == "focused"
        assert saved.json()["reindex_queued"] == 1
        assert resources.models.embed_model == "vectors:new"


def test_campaign_opening_failure_is_retryable_without_persisting_fallback(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        campaign_id = campaign["id"]
        resources = app.state.resources

        async def empty_stream(*_args, **_kwargs):
            if False:
                yield ""

        resources.models.stream_dm = empty_stream
        failed = client.post(
            f"/api/campaigns/{campaign_id}/opening/stream",
            headers={"Idempotency-Key": "opening-retry-1"},
        )
        assert failed.status_code == 200
        assert '"status":"failed"' in failed.text
        detail = client.get(f"/api/campaigns/{campaign_id}").json()
        assert detail["opening"]["status"] == "failed"
        assert not any(turn["speaker"] == "DM" for turn in detail["turns"])
        assert "situation shifts" not in failed.text.casefold()

        async def good_stream(*_args, **_kwargs):
            yield "Rain lashes the Old Gate as Captain Rusk bars the road. "
            yield "A frightened courier points toward a broken watchtower."

        async def structured(*_args, **_kwargs) -> WorldUpdateOutput:
            return WorldUpdateOutput(
                location="Old Gate",
                objective="Reach the broken watchtower",
                summary="Captain Rusk blocks the rain-soaked gate.",
                choices=["Question Captain Rusk", "Help the courier"],
                facts=["A courier needs help."],
                npcs=["Captain Rusk, gate commander"],
                location_changed=True,
                objective_changed=True,
            )

        resources.models.stream_dm = good_stream
        resources.models.chat_structured = structured
        retried = client.post(
            f"/api/campaigns/{campaign_id}/opening/stream",
            headers={"Idempotency-Key": "opening-retry-1"},
        )
        assert retried.status_code == 200
        assert '"status":"complete"' in retried.text
        detail = client.get(f"/api/campaigns/{campaign_id}").json()
        assert detail["opening"]["status"] == "complete"
        assert detail["world_state"]["current_location"] == "Old Gate"
        assert sum(turn["speaker"] == "DM" for turn in detail["turns"]) == 1


def test_untrusted_host_rejected_and_archived_campaign_is_read_only(settings) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/heroes", headers={"Host": "example.invalid"}).status_code == 400
        assert client.get("/api/heroes", headers={"Host": "[::1]:8765"}).status_code == 200
        campaign_id = _create_campaign(client)["id"]
        assert (
            client.patch(f"/api/campaigns/{campaign_id}", json={"archived": True}).status_code
            == 200
        )
        opening = client.post(f"/api/campaigns/{campaign_id}/opening/stream")
        rest = client.post(
            f"/api/campaigns/{campaign_id}/rest", json={"kind": "long", "hit_dice": 0}
        )
        assert opening.status_code == rest.status_code == 409
        assert client.get(f"/api/campaigns/{campaign_id}/export").status_code == 200


def test_the_story_downloads_as_a_readable_markdown_file(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        response = client.get(f"/api/campaigns/{campaign['id']}/story")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/markdown")
        assert 'filename="archive-test-story.md"' in response.headers["content-disposition"]
        assert response.text.startswith("# Archive Test\n")
        assert client.get("/api/campaigns/99999/story").status_code == 404


def test_downloads_work_for_titles_with_accents_or_other_alphabets(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        client.patch(f"/api/campaigns/{campaign['id']}", json={"title": "Höhle des Drachen 竜"})
        for path in ("story", "export"):
            response = client.get(f"/api/campaigns/{campaign['id']}/{path}")
            assert response.status_code == 200
            assert 'filename="h-hle-des-drachen' in response.headers["content-disposition"]


def test_the_story_can_be_searched(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        found = client.get(f"/api/campaigns/{campaign['id']}/search", params={"q": "zzqx"})
        assert found.status_code == 200 and found.json() == []
        assert client.get("/api/campaigns/99999/search", params={"q": "gate"}).status_code == 404
        assert (
            client.get(
                f"/api/campaigns/{campaign['id']}/search", params={"q": "x" * 201}
            ).status_code
            == 422
        )


def test_campaign_detail_carries_the_tally(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        tally = client.get(f"/api/campaigns/{campaign['id']}").json()["tally"]
        assert tally["fights_won"] == 0 and tally["moves"] == 0
        assert client.get(f"/api/campaigns/{campaign['id']}").json()["foes_faced"] == []


def test_campaign_detail_carries_the_deeds(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        detail = client.get(f"/api/campaigns/{campaign['id']}").json()
        assert detail["dice_log"]["rolls"] == [] and detail["dice_log"]["d20_count"] == 0
        assert detail["foes_at_large"] == []
        hero_id = str(detail["characters"][0]["id"])
        assert isinstance(detail["features"][hero_id], list)
        assert "Stealth" in detail["skill_sheets"][hero_id]["bonuses"]
        deeds = detail["deeds"]
        assert len(deeds) >= 10 and not any(deed["earned"] for deed in deeds)
        assert {"id", "title", "how", "earned"} <= set(deeds[0])


def test_backups_can_be_listed_and_one_chosen_for_the_next_start(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        listed = client.get("/api/backups").json()
        assert len(listed) == 1 and listed[0]["name"].startswith("test-")
        chosen = client.post("/api/backups/restore", json={"name": listed[0]["name"]})
        assert chosen.status_code == 200 and "restart" in chosen.json()["message"].lower()
        assert (settings.database_path.parent / "restore-request.txt").read_text() == listed[0][
            "name"
        ]
        assert client.post("/api/backups/restore", json={"name": "../test.db"}).status_code == 422
        made = client.post("/api/backups")
        assert made.status_code == 201 and "-saved-" in made.json()["name"]
        assert any("-saved-" in item["name"] for item in client.get("/api/backups").json())


def test_a_hero_sheet_downloads_as_a_file(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        detail = client.get(f"/api/campaigns/{campaign['id']}").json()
        hero = detail["characters"][0]
        response = client.get(f"/api/campaigns/{campaign['id']}/characters/{hero['id']}/sheet")
        assert response.status_code == 200
        assert response.text.startswith(f"# {hero['name']}\n")
        assert "sheet.md" in response.headers["content-disposition"]
        assert (
            client.get(f"/api/campaigns/{campaign['id']}/characters/9999/sheet").status_code == 404
        )


def test_the_party_can_patch_up_between_fights(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        cid = campaign["id"]
        assert client.get(f"/api/campaigns/{cid}/healing").status_code == 200
        hero = client.get(f"/api/campaigns/{cid}").json()["characters"][0]
        refused = client.post(
            f"/api/campaigns/{cid}/healing",
            json={"healer_id": hero["id"], "method": "potion", "target_id": hero["id"]},
        )
        assert refused.status_code == 422  # full health
        assert (
            client.post(
                f"/api/campaigns/{cid}/healing",
                json={"healer_id": hero["id"], "method": "fireball", "target_id": hero["id"]},
            ).status_code
            == 422
        )


def test_paths_are_listed_and_can_be_chosen(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        paths = client.get("/api/subclasses").json()
        assert [p["key"] for p in paths["Fighter"]] == [
            "champion", "battle_master", "eldritch_knight", "psi_warrior",
        ]  # fmt: skip
        campaign = _create_campaign(client)
        hero = client.get(f"/api/campaigns/{campaign['id']}").json()["characters"][0]
        early = client.post(
            f"/api/campaigns/{campaign['id']}/characters/{hero['id']}/subclass",
            json={"subclass": paths[hero["character_class"]][0]["key"]},
        )
        assert early.status_code == 409  # level 1 is too soon


def test_what_a_path_leaves_open_is_chosen_over_the_api(settings) -> None:
    import json as _json
    import sqlite3

    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        base = f"/api/campaigns/{campaign['id']}"
        hero = client.get(base).json()["characters"][0]
        path = settings.database_url.removeprefix("sqlite:///")
        with sqlite3.connect(path) as database:
            database.execute(
                "update character set character_class='Fighter', level=3, resources_json=? "
                "where id=?",
                (_json.dumps({"subclass": "battle_master"}), hero["id"]),
            )
        card = client.get(base).json()["paths"][str(hero["id"])]
        assert card["name"] == "Battle Master" and card["choices"][0]["count"] == 3
        body = {"choice": "maneuvers", "picks": ["rally", "parry", "riposte"]}
        done = client.post(f"{base}/characters/{hero['id']}/path-choice", json=body)
        assert done.status_code == 200
        assert done.json()["path"]["choices"][0]["chosen"] == ["rally", "parry", "riposte"]
        body["picks"] = ["fireball"]
        refused = client.post(f"{base}/characters/{hero['id']}/path-choice", json=body)
        assert refused.status_code == 422 or refused.status_code == 400


def test_feats_are_listed_and_need_a_waiting_increase(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        feats = client.get("/api/feats").json()
        assert {f["key"] for f in feats} >= {"tough", "alert"}
        campaign = _create_campaign(client)
        hero = client.get(f"/api/campaigns/{campaign['id']}").json()["characters"][0]
        path = f"/api/campaigns/{campaign['id']}/characters/{hero['id']}"
        refused = client.post(f"{path}/feat", json={"feat": "war_caster"})
        assert refused.status_code == 409


def test_a_human_hero_chooses_an_origin_feat_and_a_skill(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        here = f"/api/campaigns/{campaign['id']}"
        detail = client.get(here).json()
        hero = detail["characters"][0]
        choices = detail["feat_choices"][str(hero["id"])]
        assert choices["origin"] == 1 and choices["skill_picks"] == 1
        path = f"{here}/characters/{hero['id']}"
        assert client.post(f"{path}/feat", json={"feat": "lucky"}).status_code == 200
        skill = choices["skills"][0]
        assert client.post(f"{path}/skill", json={"skill": skill}).status_code == 200
        after = client.get(here).json()
        assert skill in json.loads(after["characters"][0]["skills_json"])
        assert after["feat_choices"] == {}
        assert client.post(f"{path}/skill", json={"skill": skill}).status_code == 409


def test_a_hero_can_wield_another_weapon_between_fights(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        detail = client.get(f"/api/campaigns/{campaign['id']}").json()
        hero = detail["characters"][0]
        pack = json.loads(hero["inventory_json"])
        weapon = next(
            (item for item in pack if item in {"dagger", "longsword", "rapier", "shortbow"}), None
        )
        assert weapon, pack
        path = f"/api/campaigns/{campaign['id']}/characters/{hero['id']}/wield"
        assert client.post(path, json={"item": weapon}).status_code == 200
        after = client.get(f"/api/campaigns/{campaign['id']}").json()["characters"][0]
        assert json.loads(after["inventory_json"])[0] == weapon
        assert client.post(path, json={"item": "moonbeam"}).status_code == 422


def test_readiness_says_how_much_of_the_model_is_on_the_graphics_card(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:

        async def share():
            return {app.state.resources.models.chat_model: 0}

        app.state.resources.models.gpu_share = share
        body = client.get("/api/health/ready").json()
        assert body["gpu_share"] == {app.state.resources.models.chat_model: 0}


def test_every_way_to_heal_reaches_the_rules(settings) -> None:
    from dndllm26.game.field_healing import METHODS

    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client)
        here = f"/api/campaigns/{campaign['id']}"
        hero = client.get(here).json()["characters"][0]
        for method in (*METHODS, "a kind word"):
            answer = client.post(
                f"{here}/healing",
                json={"healer_id": hero["id"], "target_id": hero["id"], "method": method},
            ).json()
            assert "contract" not in answer["message"], (method, answer)


def test_a_caster_chooses_spells_through_the_app(settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        campaign = _create_campaign(client, "Cleric")
        here = f"/api/campaigns/{campaign['id']}"
        party = client.get(here).json()
        caster = next(c for c in party["characters"] if str(c["id"]) in party["spellcasting"])
        card = party["spellcasting"][str(caster["id"])]
        assert len(card["prepared"]) == card["prepared_limit"]
        path = f"{here}/characters/{caster['id']}"
        spare = next(
            o["key"]
            for o in card["options"]
            if o["level"] == 1 and o["key"] not in card["prepared"]
        )
        assert client.post(f"{path}/spells", json={"prepared": [spare]}).status_code == 200
        after = client.get(here).json()["spellcasting"][str(caster["id"])]
        assert spare in after["prepared"] and spare in after["chosen"]
        assert client.post(f"{path}/spells", json={"prepared": ["wish"]}).status_code == 422
        assert client.post(f"{path}/reaction", json={"spell": "bless"}).status_code == 422

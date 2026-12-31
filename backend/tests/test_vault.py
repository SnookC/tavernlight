from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, GameEvent, Turn, WorldState
from dndllm26.main import create_app
from dndllm26.vault import MY_NOTES, npc_name, safe_name, sync_all, write_note


def _campaign(client: TestClient, title: str = "The Lantern Watch") -> int:
    hero = client.get("/api/heroes").json()[0]
    response = client.post(
        "/api/campaigns",
        json={
            "title": title,
            "setting": "A frontier city above sealed ruins.",
            "tone": "tense heroic fantasy",
            "protagonist_id": hero["id"],
            "companion_ids": [],
            "lore_document_ids": [],
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_names_are_safe_for_windows_and_obsidian() -> None:
    assert safe_name('Keep: "North" / Gate?') == "Keep North Gate"
    assert safe_name("CON") == "CON note"
    assert safe_name("...") == "Untitled"
    assert npc_name("Mara, a nervous scribe") == "Mara"
    assert npc_name("Old Tobin - the gate keeper") == "Old Tobin"


def test_vault_writes_campaign_notes_and_keeps_player_notes(settings, tmp_path) -> None:
    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client)
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            state = session.exec(
                select(WorldState).where(WorldState.campaign_id == campaign_id)
            ).first() or WorldState(campaign_id=campaign_id)
            state.current_location = "Lantern Gate"
            state.active_objective = "Get into the gatehouse"
            state.npcs_json = json.dumps(["Mara, a nervous scribe", "Old Tobin - keeper"])
            state.facts_json = json.dumps(["The bell rings at dusk."])
            session.add(state)
            session.add(
                GameEvent(
                    campaign_id=campaign_id,
                    event_type="choices_updated",
                    payload_json=json.dumps(
                        {"location": "Lantern Gate", "summary": "You reach the gate."}
                    ),
                )
            )
            session.add(Turn(campaign_id=campaign_id, speaker="Player", content="I knock."))
            session.add(Turn(campaign_id=campaign_id, speaker="DM", content="The door creaks."))
            session.commit()

        since: dict = {}
        assert sync_all(engine, vault, since) > 0
        base = vault / "Campaigns" / "The Lantern Watch"
        overview = (base / "The Lantern Watch.md").read_text(encoding="utf-8")
        assert "[[Lantern Gate]]" in overview and "[[Mara]]" in overview
        assert "The bell rings at dusk." in overview
        assert (base / "NPCs" / "Old Tobin.md").exists()
        assert "You reach the gate." in (base / "Places" / "Lantern Gate.md").read_text("utf-8")
        party = list((base / "Party").glob("*.md"))
        assert party and "**you**" in party[0].read_text("utf-8")
        session_note = next((base / "Sessions").glob("*.md")).read_text("utf-8")
        assert "I knock." in session_note and "The door creaks." in session_note
        assert "[[The Lantern Watch]]" in (vault / "Home.md").read_text("utf-8")

        # The player's own section survives a regeneration.
        mara = base / "NPCs" / "Mara.md"
        mara.write_text(
            mara.read_text("utf-8").split(MY_NOTES)[0] + MY_NOTES + "\n\nOwes me 5 gp.\n",
            encoding="utf-8",
        )
        with Session(engine) as session:
            campaign = session.get(Campaign, campaign_id)
            state = session.exec(
                select(WorldState).where(WorldState.campaign_id == campaign_id)
            ).one()
            state.npcs_json = json.dumps(["Mara, now a trusted ally"])
            campaign.title = "The Lantern Watch"
            from dndllm26.db.models import now_utc

            campaign.updated_at = now_utc()
            session.add_all([state, campaign])
            session.commit()
        sync_all(engine, vault, since)
        text = mara.read_text("utf-8")
        assert "now a trusted ally" in text and "Owes me 5 gp." in text
        # Unchanged campaigns are skipped on the next pass.
        assert sync_all(engine, vault, since) == 0


def test_vault_worker_runs_with_the_app(settings, tmp_path) -> None:
    settings.vault_dir = tmp_path / "vault"
    settings.vault_sync_seconds = 1.0
    with TestClient(create_app(settings)) as client:
        _campaign(client, "Two: Names?")
    # The final pass on shutdown always writes the last state.
    assert (tmp_path / "vault" / "Campaigns" / "Two Names" / "Two Names.md").exists()


def test_fallen_heroes_become_history_in_the_vault(settings, tmp_path) -> None:
    from dndllm26.db.models import Character
    from dndllm26.game.history import record_fallen

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Ashes")
        engine = client.app.state.resources.engine
        sync_all(engine, vault)
        with Session(engine) as session:
            hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
            name = hero.name
            record_fallen(session, hero, "Killed by wolves.")
            campaign = session.get(Campaign, campaign_id)
            from dndllm26.db.models import now_utc

            campaign.updated_at = now_utc()
            session.add(campaign)
            session.commit()
        sync_all(engine, vault, {})
        base = vault / "Campaigns" / "Ashes"
        note = (base / "Fallen" / f"{name} (fallen).md").read_text("utf-8")
        assert "Killed by wolves." in note and "[[Ashes]]" in note
        overview = (base / "Ashes.md").read_text("utf-8")
        assert "## Fallen heroes" in overview and f"[[{name} (fallen)]]" in overview
        assert "Killed by wolves." in overview
        # The old party note stays as part of the record.
        assert (base / "Party" / f"{name}.md").exists()


def test_npc_notes_say_how_they_feel_about_you(settings, tmp_path) -> None:
    from dndllm26.db.models import NpcMemory

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Grudges")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            state = session.exec(
                select(WorldState).where(WorldState.campaign_id == campaign_id)
            ).first() or WorldState(campaign_id=campaign_id)
            state.current_location = "Lantern Gate"
            state.npcs_json = json.dumps(["Mara, a nervous scribe"])
            session.add(state)
            session.add(
                NpcMemory(
                    campaign_id=campaign_id,
                    name="Mara",
                    attitude="friendly",
                    notes_json=json.dumps(["you returned her cloth"]),
                )
            )
            session.add(
                NpcMemory(
                    campaign_id=campaign_id,
                    name="Captain Holt",
                    attitude="hostile",
                    notes_json=json.dumps(["you shoved him into the mud"]),
                )
            )
            session.commit()
        sync_all(engine, vault, {})
        base = vault / "Campaigns" / "Grudges" / "NPCs"
        mara = (base / "Mara.md").read_text("utf-8")
        assert "**Feels about you:** friendly" in mara and "you returned her cloth" in mara
        assert 'attitude: "friendly"' in mara
        holt = (base / "Captain Holt.md").read_text("utf-8")
        assert "**Feels about you:** hostile" in holt and "you shoved him into the mud" in holt


def test_the_campaign_note_tells_the_story_so_far(settings, tmp_path) -> None:
    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Marsh Road")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            session.add(
                GameEvent(
                    campaign_id=campaign_id,
                    event_type="chronicle_entry",
                    payload_json=json.dumps(
                        {
                            "text": "Ash crossed the marsh and swore to find the bell.",
                            "upto_turn_id": 1,
                        }
                    ),
                )
            )
            session.commit()
        sync_all(engine, vault, {})
        overview = (vault / "Campaigns" / "Marsh Road" / "Marsh Road.md").read_text("utf-8")
        assert "## Story so far" in overview
        assert "Ash crossed the marsh and swore to find the bell." in overview
        assert "## Adventure so far" in overview
        assert "| Fights won | 0 |" in overview


def test_place_notes_link_the_roads_between_them(settings, tmp_path) -> None:
    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Roads")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            for place in ("Lantern Gate", "Market", "The Lantern Gate", "Old Mill"):
                session.add(
                    GameEvent(
                        campaign_id=campaign_id,
                        event_type="choices_updated",
                        payload_json=json.dumps({"location": place, "summary": ""}),
                    )
                )
            session.commit()
        sync_all(engine, vault, {})
        places = vault / "Campaigns" / "Roads" / "Places"
        gate = (places / "Lantern Gate.md").read_text("utf-8")
        assert "## Roads from here" in gate
        assert "[[Market]]" in gate and "[[Old Mill]]" in gate
        mill = (places / "Old Mill.md").read_text("utf-8")
        assert "[[Lantern Gate]]" in mill and "[[Market]]" not in mill


def test_hero_notes_show_path_style_and_feats(settings, tmp_path) -> None:
    from dndllm26.db.models import Character

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Path Notes")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
            hero.character_class, hero.level = "Fighter", 4
            hero.resources_json = json.dumps(
                {"subclass": "champion", "fighting_style": "defense", "feats": ["tough"]}
            )
            session.add(hero)
            session.commit()
            name = hero.name
        sync_all(engine, vault, {})
        note = (vault / "Campaigns" / "Path Notes" / "Party" / f"{name}.md").read_text("utf-8")
        assert "**Path** Champion" in note
        assert "**Fighting style** Defense" in note
        assert "**Feats** Tough" in note
        assert 'path: "Champion"' in note


def test_earned_deeds_reach_the_vault(settings, tmp_path) -> None:
    import json as _json

    from dndllm26.db.models import GameEvent, now_utc

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Renown")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            session.add(
                GameEvent(
                    campaign_id=campaign_id,
                    event_type="deed_earned",
                    payload_json=_json.dumps({"deed": "dragonslayer"}),
                )
            )
            campaign = session.get(Campaign, campaign_id)
            campaign.updated_at = now_utc()
            session.add(campaign)
            session.commit()
        sync_all(engine, vault, {})
        overview = (vault / "Campaigns" / "Renown" / "Renown.md").read_text("utf-8")
    assert "## Deeds" in overview and "**Dragonslayer**" in overview


def test_groups_reach_the_vault(settings, tmp_path) -> None:
    from dndllm26.db.models import now_utc
    from dndllm26.game.factions import record_factions

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Standing")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            record_factions(session, campaign_id, ("City Watch: hostile - you fled a guard",))
            campaign = session.get(Campaign, campaign_id)
            campaign.updated_at = now_utc()
            session.add(campaign)
            session.commit()
        sync_all(engine, vault, {})
        overview = (vault / "Campaigns" / "Standing" / "Standing.md").read_text("utf-8")
    assert "## Groups" in overview and "**City Watch**: hostile (you fled a guard)" in overview


def test_portraits_reach_the_vault(settings, tmp_path) -> None:
    from dndllm26.db.models import Character
    from dndllm26.game.portraits import save_portrait

    png = b"\x89PNG\r\n\x1a\n" + b"\x01" * 32
    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Faces")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            hero = session.exec(
                select(Character).where(Character.campaign_id == campaign_id)
            ).first()
            name = hero.name
            save_portrait(session, settings.resolved_upload_dir, campaign_id, hero.id, png)
        sync_all(engine, vault, {}, portraits_dir=settings.resolved_upload_dir)
        base = vault / "Campaigns" / "Faces"
        note = (base / "Party" / f"{name}.md").read_text("utf-8")
        assert f"![[Portraits/{name}.png|240]]" in note
        assert (base / "Portraits" / f"{name}.png").read_bytes() == png


def test_a_night_called_shows_at_the_top_of_that_days_session_note(settings, tmp_path) -> None:
    from dndllm26.game.sessions import end_session

    vault = tmp_path / "vault"
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client, "Night Watch")
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            for text in ("I knock.", "I listen.", "I wait."):
                session.add(Turn(campaign_id=campaign_id, speaker="Player", content=text))
            session.add(
                GameEvent(
                    campaign_id=campaign_id,
                    event_type="quest_completed",
                    payload_json=json.dumps({"title": "Reach the gate"}),
                )  # fmt: skip
            )
            session.commit()
            since: dict = {}
            sync_all(engine, vault, since)
            end_session(session, campaign_id)
        sync_all(engine, vault, since)  # the night alone is enough to refresh the vault
        note = next((vault / "Campaigns" / "Night Watch" / "Sessions").glob("*.md")).read_text(
            "utf-8"
        )
    assert "## Tonight at the table" in note
    assert "3 moves" in note and "Reach the gate" in note
    assert note.index("## Tonight at the table") < note.index("I knock.")


def test_two_syncs_at_once_dont_trip_over_each_other(tmp_path) -> None:
    path = tmp_path / "Places" / "The Gull.md"
    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(lambda turn: write_note(path, f"# The Gull {turn}"), range(200)))
    assert len(done) == 200 and path.read_text(encoding="utf-8").startswith("# The Gull")
    assert [one.name for one in path.parent.iterdir()] == ["The Gull.md"]

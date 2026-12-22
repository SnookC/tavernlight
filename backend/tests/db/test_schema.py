from __future__ import annotations

from contextlib import closing
import sqlite3
from pathlib import Path

import pytest

from dndllm26.core.settings import Settings
from dndllm26.db.schema import SCHEMA_VERSION, validate_existing_database
from dndllm26.db.session import initialise_database


def test_fresh_database_is_versioned_and_constrained(tmp_path: Path) -> None:
    settings = Settings(
        app_root=tmp_path,
        database_url=f"sqlite:///{tmp_path / 'data' / 'test.db'}",
        data_dir=tmp_path / "data",
        upload_dir=tmp_path / "data" / "uploads",
        lancedb_dir=tmp_path / "data" / "lancedb",
    )
    engine = initialise_database(settings)
    engine.dispose()
    validate_existing_database(settings.database_path)
    connection = sqlite3.connect(settings.database_path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='pendingroll'"
        ).fetchone()[0]
        assert "ck_pending_roll_status" in sql
        assert "ck_pending_roll_dc" in sql
    finally:
        connection.close()


def test_old_database_is_rejected_without_modification(tmp_path: Path) -> None:
    database = tmp_path / "old.db"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE campaign (id INTEGER PRIMARY KEY)")
    connection.execute("PRAGMA user_version=2")
    connection.commit()
    connection.close()
    before = database.read_bytes()
    with pytest.raises(RuntimeError, match="Archive or remove"):
        validate_existing_database(database)
    assert database.read_bytes() == before


def test_schema_v7_is_rejected_without_modification(tmp_path: Path) -> None:
    settings = Settings(
        app_root=tmp_path,
        database_url=f"sqlite:///{tmp_path / 'data' / 'test.db'}",
        data_dir=tmp_path / "data",
        upload_dir=tmp_path / "data" / "uploads",
        lancedb_dir=tmp_path / "data" / "lancedb",
    )
    engine = initialise_database(settings)
    engine.dispose()
    connection = sqlite3.connect(settings.database_path)
    connection.execute("DROP TABLE campaignopening")
    connection.execute("PRAGMA user_version=7")
    connection.commit()
    connection.close()

    before = settings.database_path.read_bytes()
    with pytest.raises(RuntimeError, match=f"expected {SCHEMA_VERSION}"):
        initialise_database(settings)
    assert settings.database_path.read_bytes() == before


def test_current_database_with_missing_partial_index_is_rejected_read_only(tmp_path: Path) -> None:
    settings = Settings(
        app_root=tmp_path,
        database_url=f"sqlite:///{tmp_path / 'data' / 'test.db'}",
        data_dir=tmp_path / "data",
        upload_dir=tmp_path / "data" / "uploads",
        lancedb_dir=tmp_path / "data" / "lancedb",
    )
    engine = initialise_database(settings)
    engine.dispose()
    connection = sqlite3.connect(settings.database_path)
    connection.execute("DROP INDEX uq_character_campaign_protagonist")
    connection.commit()
    connection.close()
    before = settings.database_path.read_bytes()
    with pytest.raises(RuntimeError, match="structure is incompatible"):
        validate_existing_database(settings.database_path)
    assert settings.database_path.read_bytes() == before


def test_schema_eight_migrates_without_changing_existing_campaign(settings) -> None:
    from sqlmodel import Session

    from dndllm26.db.models import Campaign, RuntimePreference

    engine = initialise_database(settings)
    with Session(engine) as session:
        campaign = Campaign(title="Saved adventure")
        session.add(campaign)
        session.add(
            RuntimePreference(
                chat_model="old-chat", utility_model="old-rules", embed_model="old-embed"
            )
        )
        session.commit()
        campaign_id = campaign.id
    engine.dispose()
    with closing(sqlite3.connect(settings.database_path)) as db, db:
        db.execute("DROP TABLE modelprofilepreference")
        db.execute("DROP TABLE fallenhero")
        for table in ("adventuresection", "adventurebook", "campaignadventure", "npcmemory"):
            db.execute(f"DROP TABLE {table}")
        db.execute("PRAGMA user_version=8")
    migrated = initialise_database(settings)
    try:
        with Session(migrated) as session:
            assert session.get(Campaign, campaign_id).title == "Saved adventure"
            assert session.get(RuntimePreference, 1).chat_model == "old-chat"
        with closing(sqlite3.connect(settings.database_path)) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        migrated.dispose()


def test_schema_9_database_upgrades(settings) -> None:
    """A Tavernlight 0.1.0 save (schema 9) opens in 0.1.1 and gains the fallen-hero table."""
    from sqlmodel import Session

    from dndllm26.db.models import Campaign, FallenHero

    engine = initialise_database(settings)
    with Session(engine) as session:
        campaign = Campaign(title="Tavernlight 0.1.0 save")
        session.add(campaign)
        session.commit()
        campaign_id = campaign.id
    engine.dispose()
    with closing(sqlite3.connect(settings.database_path)) as db, db:
        db.execute("DROP TABLE fallenhero")
        for table in ("adventuresection", "adventurebook", "campaignadventure", "npcmemory"):
            db.execute(f"DROP TABLE {table}")
        db.execute("PRAGMA user_version=9")
    migrated = initialise_database(settings)
    try:
        with Session(migrated) as session:
            assert session.get(Campaign, campaign_id).title == "Tavernlight 0.1.0 save"
            session.add(FallenHero(campaign_id=campaign_id, name="Ash", cause="Killed by wolves."))
            session.commit()
        with closing(sqlite3.connect(settings.database_path)) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        migrated.dispose()


def test_schema_10_save_gains_the_adventure_tables(settings) -> None:
    """A Tavernlight 0.3.0 save (schema 10) opens in 0.4.0 with its campaign intact."""
    from sqlmodel import Session

    from dndllm26.db.models import AdventureBook, Campaign

    engine = initialise_database(settings)
    with Session(engine) as session:
        campaign = Campaign(title="The Shattered Gate")
        session.add(campaign)
        session.commit()
        campaign_id = campaign.id
    engine.dispose()
    with closing(sqlite3.connect(settings.database_path)) as db, db:
        for table in ("adventuresection", "adventurebook", "campaignadventure", "npcmemory"):
            db.execute(f"DROP TABLE {table}")
        db.execute("PRAGMA user_version=10")
    migrated = initialise_database(settings)
    try:
        with Session(migrated) as session:
            assert session.get(Campaign, campaign_id).title == "The Shattered Gate"
            assert session.get(AdventureBook, 1) is None
        with closing(sqlite3.connect(settings.database_path)) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == 12
    finally:
        migrated.dispose()


def test_schema_11_save_gains_npc_memory(settings) -> None:
    """A Tavernlight 0.6.0 save (schema 11) opens in 0.7.0 and can remember NPCs."""
    from sqlmodel import Session

    from dndllm26.db.models import Campaign, NpcMemory

    engine = initialise_database(settings)
    with Session(engine) as session:
        campaign = Campaign(title="The Shattered Gate")
        session.add(campaign)
        session.commit()
        campaign_id = campaign.id
    engine.dispose()
    with closing(sqlite3.connect(settings.database_path)) as db, db:
        db.execute("DROP TABLE npcmemory")
        db.execute("PRAGMA user_version=11")
    migrated = initialise_database(settings)
    try:
        with Session(migrated) as session:
            assert session.get(Campaign, campaign_id).title == "The Shattered Gate"
            session.add(NpcMemory(campaign_id=campaign_id, name="Mara", attitude="friendly"))
            session.commit()
        with closing(sqlite3.connect(settings.database_path)) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == 12
    finally:
        migrated.dispose()


def test_an_upgrade_keeps_a_backup_of_the_old_save(settings) -> None:
    """Before changing an older save's format, a copy of it is kept beside it."""
    from sqlmodel import Session

    from dndllm26.db.models import Campaign

    engine = initialise_database(settings)
    with Session(engine) as session:
        session.add(Campaign(title="The Shattered Gate"))
        session.commit()
    engine.dispose()
    with closing(sqlite3.connect(settings.database_path)) as db, db:
        db.execute("DROP TABLE npcmemory")
        db.execute("PRAGMA user_version=11")
    initialise_database(settings).dispose()
    backups = sorted(settings.database_path.parent.glob("*.before-v*.db"))
    assert [path.name for path in backups] == [
        f"{settings.database_path.stem}.before-v{SCHEMA_VERSION}.db"
    ]
    with closing(sqlite3.connect(backups[0])) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 11
        assert db.execute("SELECT title FROM campaign").fetchone()[0] == "The Shattered Gate"
    initialise_database(settings).dispose()  # already current: no second backup
    assert len(list(settings.database_path.parent.glob("*.before-v*.db"))) == 1

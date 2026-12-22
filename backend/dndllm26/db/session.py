from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from dndllm26.core.settings import Settings

from dndllm26.db.schema import SCHEMA_VERSION, validate_existing_database
from dndllm26.db import models as _models  # noqa: F401 - register SQLModel tables


def create_database_engine(settings: Settings) -> Engine:
    engine = create_engine(
        settings.resolved_database_url,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        **({"poolclass": StaticPool} if settings.database_path is None else {}),
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def _backup_before_upgrade(path: Path | None) -> None:
    """Keep a copy of an older save beside it before its format is upgraded."""
    import sqlite3
    from contextlib import closing

    if path is None or not path.exists():
        return
    with closing(sqlite3.connect(path)) as db:
        version = int(db.execute("PRAGMA user_version").fetchone()[0])
        if version >= SCHEMA_VERSION or version == 0:
            return
        target = path.with_name(f"{path.stem}.before-v{SCHEMA_VERSION}.db")
        if target.exists():
            return
        with closing(sqlite3.connect(target)) as copy:
            db.backup(copy)  # SQLite's own consistent copy, safe even with a WAL journal


BACKUPS_KEPT = 7


def daily_backup(path: Path | None, *, today: date | None = None) -> Path | None:
    """Copy the save into data/backups once a day; keep the newest seven."""
    import sqlite3
    from contextlib import closing

    if path is None or not path.exists():
        return None
    folder = path.parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"{path.stem}-{(today or date.today()).isoformat()}.db"
    made: Path | None = None
    if not target.exists():
        partial = target.with_suffix(".partial")
        with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(partial)) as copy:
            db.backup(copy)
        partial.replace(target)
        made = target
    old = sorted(folder.glob(f"{path.stem}-????-??-??.db"))
    for stale in old[:-BACKUPS_KEPT]:
        stale.unlink(missing_ok=True)
    return made


def initialise_database(settings: Settings) -> Engine:
    settings.prepare_filesystem()
    validate_existing_database(settings.database_path)
    _backup_before_upgrade(settings.database_path)
    engine = create_database_engine(settings)
    # Leave older saves intact if the additive migration fails.
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        SQLModel.metadata.create_all(connection)
        connection.exec_driver_sql(f"PRAGMA user_version={SCHEMA_VERSION}")
    with engine.begin() as connection:
        connection.execute(text("PRAGMA journal_mode=WAL"))
        connection.execute(text("PRAGMA synchronous=NORMAL"))
        enabled = connection.execute(text("PRAGMA foreign_keys")).scalar_one()
        if int(enabled) != 1:
            raise RuntimeError("SQLite foreign-key enforcement could not be enabled")
    try:
        daily_backup(settings.database_path)
    except OSError:
        pass  # a backup must never stop the game from starting
    return engine

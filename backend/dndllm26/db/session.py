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
    old = sorted(folder.glob(f"{path.stem}-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].db"))
    for stale in old[:-BACKUPS_KEPT]:
        stale.unlink(missing_ok=True)
    return made


SAVED_KEPT = 10


def backup_now(path: Path, *, now=None) -> Path:
    """A copy of the save made when the player asks (before a risky choice, say); the newest ten
    are kept, apart from the daily ones."""
    import sqlite3
    from contextlib import closing
    from datetime import datetime

    folder = path.parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y-%m-%d-%H%M%S")
    target, again = folder / f"{path.stem}-saved-{stamp}.db", 1
    while target.exists():  # two in the same second: neither takes the other's place
        again += 1
        target = folder / f"{path.stem}-saved-{stamp}_{again}.db"
    partial = target.with_suffix(".partial")
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(partial)) as copy:
        db.backup(copy)
    partial.replace(target)
    for stale in sorted(folder.glob(f"{path.stem}-saved-*.db"))[:-SAVED_KEPT]:
        stale.unlink(missing_ok=True)
    return target


RESTORE_REQUEST = "restore-request.txt"


def _backup_names(path: Path) -> list[Path]:
    folder = path.parent / "backups"
    if not folder.is_dir():
        return []
    return sorted(
        (item for item in folder.glob("*.db") if item.is_file()),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )


def list_backups(path: Path | None) -> list[dict[str, object]]:
    """Saved copies, newest first."""
    if path is None:
        return []
    return [
        {"name": item.name, "size": item.stat().st_size, "modified": item.stat().st_mtime}
        for item in _backup_names(path)
    ]


def request_restore(path: Path, name: str) -> None:
    """Ask for a backup to replace the save the next time the app starts."""
    if name not in {item.name for item in _backup_names(path)}:
        raise ValueError("That backup was not found.")
    (path.parent / RESTORE_REQUEST).write_text(name, encoding="utf-8")


def apply_pending_restore(path: Path | None) -> bool:
    """Before the database opens: keep the current save, then put the chosen backup in its place."""
    import shutil
    from datetime import datetime

    if path is None:
        return False
    request = path.parent / RESTORE_REQUEST
    if not request.exists():
        return False
    name = request.read_text(encoding="utf-8").strip()
    request.unlink(missing_ok=True)
    chosen = next((item for item in _backup_names(path) if item.name == name), None)
    if chosen is None:
        return False
    if path.exists():
        import sqlite3
        from contextlib import closing

        stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        keep = path.parent / "backups" / f"{path.stem}-before-restore-{stamp}.db"
        with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(keep)) as copy:
            db.backup(copy)  # reads any unsaved journal too
    for leftover in (path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm")):
        leftover.unlink(missing_ok=True)
    shutil.copy2(chosen, path)
    return True


def initialise_database(settings: Settings) -> Engine:
    settings.prepare_filesystem()
    apply_pending_restore(settings.database_path)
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

"""One copy of the save per day, the last seven kept, in data/backups."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from dndllm26.db.session import daily_backup


def _save(path: Path) -> None:
    with sqlite3.connect(path) as db:
        db.execute("create table t (x)")
        db.execute("insert into t values (1)")


def test_a_backup_is_made_once_a_day_and_holds_the_save(tmp_path: Path) -> None:
    save = tmp_path / "tavernlight.db"
    _save(save)
    made = daily_backup(save, today=date(2026, 12, 22))
    assert made == tmp_path / "backups" / "tavernlight-2026-12-22.db"
    with sqlite3.connect(made) as db:
        assert db.execute("select x from t").fetchone() == (1,)
    assert daily_backup(save, today=date(2026, 12, 22)) is None


def test_only_the_newest_seven_are_kept(tmp_path: Path) -> None:
    save = tmp_path / "tavernlight.db"
    _save(save)
    for day in range(1, 11):
        daily_backup(save, today=date(2026, 12, day))
    kept = sorted(p.name for p in (tmp_path / "backups").iterdir())
    assert kept == [f"tavernlight-2026-12-{day:02d}.db" for day in range(4, 11)]


def test_no_save_yet_means_no_backup(tmp_path: Path) -> None:
    assert daily_backup(tmp_path / "missing.db", today=date(2026, 12, 22)) is None
    assert daily_backup(None) is None

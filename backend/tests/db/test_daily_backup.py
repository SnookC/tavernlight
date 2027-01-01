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


def test_a_requested_restore_happens_at_the_next_start_and_keeps_the_current_save(
    tmp_path: Path,
) -> None:
    from dndllm26.db.session import apply_pending_restore, list_backups, request_restore

    save = tmp_path / "tavernlight.db"
    _save(save)
    daily_backup(save, today=date(2026, 12, 20))
    with sqlite3.connect(save) as db:
        db.execute("insert into t values (2)")
    (tmp_path / "tavernlight.db-wal").write_text("stale")
    assert [item["name"] for item in list_backups(save)] == ["tavernlight-2026-12-20.db"]
    request_restore(save, "tavernlight-2026-12-20.db")
    assert apply_pending_restore(save) is True
    with sqlite3.connect(save) as db:
        assert db.execute("select count(*) from t").fetchone() == (1,)
    assert not (tmp_path / "tavernlight.db-wal").exists()
    kept = [p.name for p in (tmp_path / "backups").iterdir() if "before-restore" in p.name]
    assert len(kept) == 1
    with sqlite3.connect(tmp_path / "backups" / kept[0]) as db:
        assert db.execute("select count(*) from t").fetchone() == (2,)
    assert apply_pending_restore(save) is False


def test_restore_refuses_names_outside_the_backups_folder(tmp_path: Path) -> None:
    import pytest

    from dndllm26.db.session import request_restore

    save = tmp_path / "tavernlight.db"
    _save(save)
    for bad in ("../tavernlight.db", "nope.db", "tavernlight-2026-12-20.db"):
        with pytest.raises(ValueError):
            request_restore(save, bad)


def test_a_backup_can_be_made_now_and_only_ten_are_kept(tmp_path: Path) -> None:
    from datetime import datetime

    from dndllm26.db.session import backup_now

    save = tmp_path / "tavernlight.db"
    _save(save)
    made = backup_now(save, now=datetime(2026, 12, 23, 4, 5, 6))
    assert made.name == "tavernlight-saved-2026-12-23-040506.db"
    with sqlite3.connect(made) as db:
        assert db.execute("select x from t").fetchone() == (1,)
    for second in range(12):
        backup_now(save, now=datetime(2026, 12, 23, 5, 0, second))
    kept = sorted((tmp_path / "backups").glob("tavernlight-saved-*.db"))
    assert len(kept) == 10 and kept[-1].name.endswith("050011.db")


def test_two_in_the_same_second_are_two(tmp_path) -> None:
    """Two campaigns deleted one right after the other: each has a backup from before it went."""
    import sqlite3
    from contextlib import closing
    from datetime import datetime

    from dndllm26.db.session import backup_now

    save, when = tmp_path / "save.db", datetime(2027, 1, 1, 6, 33, 45)
    with closing(sqlite3.connect(save)) as db:
        db.execute("create table t (n int)")
        db.execute("insert into t values (1)")
        db.commit()
        first = backup_now(save, now=when)
        db.execute("delete from t")
        db.commit()
    second = backup_now(save, now=when)
    assert first != second and sorted([first, second]) == [first, second]
    with closing(sqlite3.connect(first)) as db:
        assert db.execute("select count(*) from t").fetchone() == (1,)

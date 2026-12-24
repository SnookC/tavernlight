from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dndllm26.core.settings import Settings

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        app_root=tmp_path,
        database_url=f"sqlite:///{tmp_path / 'data' / 'test.db'}",
        data_dir=tmp_path / "data",
        upload_dir=tmp_path / "data" / "uploads",
        lancedb_dir=tmp_path / "data" / "lancedb",
        api_host="127.0.0.1",
        frontend_host="127.0.0.1",
    )


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    # Imported lazily so dependency-independent unit tests can run in minimal
    # environments. Normal project installs always include SQLModel.
    from dndllm26.db.session import initialise_database

    database_engine = initialise_database(settings)
    try:
        yield database_engine
    finally:
        database_engine.dispose()


# Fights in the tests open with the hero, so luck with initiative can't end one early. Tests about
# who goes first use the real rolls: mark them `@pytest.mark.real_initiative`.
def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "real_initiative: roll initiative for real")


@pytest.fixture(autouse=True)
def _heroes_go_first(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("real_initiative"):
        return
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "hero_initiative", lambda *_args, **_kwargs: 99)

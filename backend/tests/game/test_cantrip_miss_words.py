"""Sacred Flame and Vicious Mockery are saves, not attack rolls: when they fail the foe resists
rather than being "missed"."""

from __future__ import annotations

from types import SimpleNamespace

from dndllm26.game.combat import companion_cantrip_miss


def _line(klass: str) -> str:
    events: list[str] = []
    assert companion_cantrip_miss(klass, "Mara", SimpleNamespace(name="Bandit"), events)
    return events[0]


def test_save_cantrips_are_resisted() -> None:
    assert _line("Cleric") == "Bandit dodges the Sacred Flame Mara calls down."
    assert _line("Bard") == "Bandit shrugs off Mara's Vicious Mockery."


def test_attack_cantrips_still_miss() -> None:
    assert _line("Wizard") == "Mara's Fire Bolt misses Bandit."

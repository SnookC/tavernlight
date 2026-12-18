"""How strict the Game Master is: "true" (impartial, real death) or "easy" (0.1.0 behaviour)."""

from __future__ import annotations

_STYLES = ("true", "easy")
_current = "true"


def configure(value: str) -> None:
    global _current
    if value not in _STYLES:
        raise ValueError(f"GM style must be one of {_STYLES}")
    _current = value


def current() -> str:
    return _current


def is_true() -> bool:
    return _current == "true"

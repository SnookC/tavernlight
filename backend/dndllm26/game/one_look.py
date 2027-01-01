"""While a screen is drawn nothing changes. Where the party is, what time it is and whether there's a shop is asked
by every card on it, so within one look the first answer will do."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import Any, TypeVar

F = TypeVar("F", bound=Callable[..., Any])
_seen: ContextVar[dict[Any, Any] | None] = ContextVar("one_look", default=None)


@contextmanager
def one_look() -> Iterator[None]:
    """For reading only: whatever is written inside is not noticed until it's over."""
    if _seen.get() is not None:
        yield
        return
    token = _seen.set({})
    try:
        yield
    finally:
        _seen.reset(token)


def remembered(asked: F) -> F:
    """For questions with an answer that can't be changed by whoever gets it."""

    @wraps(asked)
    def answer(session: Any, *about: Any, **more: Any) -> Any:
        seen = _seen.get()
        if seen is None or more:
            return asked(session, *about, **more)
        key = (asked, id(session), *about)
        if key not in seen:
            seen[key] = asked(session, *about)
        return seen[key]

    return answer  # type: ignore[return-value]

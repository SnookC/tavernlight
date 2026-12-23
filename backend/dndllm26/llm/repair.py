"""Mend near-miss structured replies from small models.

A local model often gets the JSON shape right and one detail wrong: a DC of 30, a number written
as text, a monster that isn't one of ours, an extra key. Throwing the whole reply away sends the
game to its crude deterministic rules, so each such error is mended (clamped, converted, dropped)
and the reply validated again. Anything that can't be mended still fails.
"""

from __future__ import annotations

import json
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

Model = TypeVar("Model", bound=BaseModel)
_TRUE = {"true", "yes", "1"}
_FALSE = {"false", "no", "0"}


def _parse(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    try:
        data = json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except ValueError:
            return None
    return data if isinstance(data, dict) else None


def _parent(data: Any, loc: tuple[Any, ...]) -> tuple[Any, Any] | None:
    node = data
    for key in loc[:-1]:
        try:
            node = node[key]
        except (KeyError, IndexError, TypeError):
            return None
    return (node, loc[-1]) if loc else None


def _mend(data: dict[str, Any], error: dict[str, Any], schema: type[BaseModel]) -> bool:
    """Fix one validation error in place. False when it can't be fixed."""
    loc = tuple(error.get("loc", ()))
    kind = str(error.get("type", ""))
    found = _parent(data, loc)
    if found is None:
        return False
    parent, key = found
    try:
        value = parent[key]
    except (KeyError, IndexError, TypeError):
        value = None
    context = error.get("ctx") or {}
    if kind == "extra_forbidden":
        del parent[key]
        return True
    if kind in {"greater_than_equal", "greater_than"} and ("ge" in context or "gt" in context):
        parent[key] = context.get("ge", context.get("gt"))
        return True
    if kind in {"less_than_equal", "less_than"} and ("le" in context or "lt" in context):
        parent[key] = context.get("le", context.get("lt"))
        return True
    if kind in {"int_type", "int_parsing", "int_from_float"} and isinstance(value, str | float):
        try:
            parent[key] = int(float(value))
            return True
        except ValueError:
            pass
    if kind == "bool_type" and isinstance(value, str | int):
        word = str(value).strip().casefold()
        if word in _TRUE | _FALSE:
            parent[key] = word in _TRUE
            return True
    if kind == "string_type" and isinstance(value, int | float):
        parent[key] = str(value)
        return True
    if kind == "too_long" and isinstance(value, list | str) and "max_length" in context:
        parent[key] = value[: int(context["max_length"])]
        return True
    if isinstance(parent, list) and isinstance(key, int):
        del parent[key]  # a bad list item (a monster we don't have): drop it
        return True
    if len(loc) == 1 and key in schema.model_fields and not schema.model_fields[key].is_required():
        del parent[key]  # fall back to the field's default
        return True
    return False


def lenient_validate(schema: type[Model], raw: str, *, rounds: int = 12) -> Model | None:
    """The reply validated after mending what can be mended, or None."""
    data = _parse(raw)
    if data is None:
        return None
    for _ in range(rounds):
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            errors = exc.errors()
            if not errors:
                return None
            # Mend the deepest, last error first so list indices stay valid.
            _, worst = max(
                enumerate(errors), key=lambda pair: (len(pair[1].get("loc", ())), pair[0])
            )
            if not _mend(data, worst, schema):
                return None
    return None

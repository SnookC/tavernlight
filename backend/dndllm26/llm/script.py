"""Now and then a local model slips into another alphabet in the middle of a scene: the bargemen carry
the salt, and suddenly they do it in Chinese. The story stops before that, and it isn't told on from it.
A player who writes in that alphabet themselves gets it, of course."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

# Cyrillic, Hebrew, Arabic, Devanagari, Thai, Japanese, Chinese, Korean, and full-width punctuation.
_OTHER = re.compile(
    "[\u0400-\u04ff\u0590-\u06ff\u0900-\u097f\u0e00-\u0e7f\u3001-\u30ff\u3400-\u9fff\uac00-\ud7af"
    "\uff01-\uff60]"
)
_ENDS = re.compile(r"[.!?][\"”’']?(?=\s)")


def slip(text: str) -> int:
    """Where the first letter of another alphabet stands, or -1."""
    found = _OTHER.search(text)
    return found.start() if found else -1


def before_the_slip(text: str) -> str:
    """The whole sentences before it."""
    at = slip(text)
    if at < 0:
        return text
    ends = [one.end() for one in _ENDS.finditer(text[:at])]
    kept = text[: ends[-1]].rstrip() if ends else ""
    if kept.count("“") > kept.count("”"):
        kept = kept[: kept.rfind("“")].rstrip()
    elif kept.count('"') % 2:
        kept = kept[: kept.rfind('"')].rstrip()
    return kept


def without_slips(items: Iterable[str]) -> tuple[str, ...]:
    return tuple(one for one in items if slip(one) < 0)


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return before_the_slip(value)
    if isinstance(value, list):
        return [_clean(one) for one in value if not (isinstance(one, str) and slip(one) >= 0)]
    if isinstance(value, dict):
        return {key: _clean(one) for key, one in value.items()}
    return value


def clean_reply(raw: str) -> str:
    """A structured reply without the lines that slipped; as it is when it can't be read."""
    if slip(raw) < 0 and "\\u" not in raw:
        return raw
    try:
        return json.dumps(_clean(json.loads(raw)), ensure_ascii=False)
    except ValueError:
        return raw

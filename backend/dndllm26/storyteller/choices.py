"""Which storyteller suits which PC. All of them may be used for anything, also in something that's sold
(Apache License 2.0)."""

from __future__ import annotations

from dataclasses import dataclass

from dndllm26.storyteller.pc import GB, GIB, Card


@dataclass(frozen=True, slots=True)
class Choice:
    key: str
    name: str
    model: str
    size: int  # bytes to bring
    wants: float  # GiB on the graphics card, to be quick
    told: str


CHOICES = (
    Choice("big", "The big one", "qwen2.5:14b", 8_990_000_000, 11,
           "The one this game was made with. It remembers the most and mixes up the least."),
    Choice("middle", "The quick one", "qwen2.5:7b", 4_680_000_000, 6.5,
           "Half the size and about twice as fast. It forgets more, and its scenes are plainer."),
    Choice("small", "The little one", "qwen3.5:4b", 3_320_000_000, 4,
           "For a small graphics card. It tells a story, but you'll have to correct it more often."),
)  # fmt: skip
CHOICE = {one.key: one for one in CHOICES}
INDEX = (
    "nomic-embed-text"  # finds the right page in the rulebooks and adventures that a player adds
)
INDEX_SIZE = 274_000_000


def suits(card: Card | None) -> Choice:
    """The biggest that fits on the card with room for the story."""
    memory = card.memory / GIB if card else 0
    return next((one for one in CHOICES if memory >= one.wants), CHOICES[-1])


def warning(card: Card | None, choice: Choice) -> str:
    """What to expect when it doesn't fit, before anybody waits for nine gigabytes."""
    memory = card.memory / GIB if card else 0
    if memory >= choice.wants:
        return ""
    if memory < 2:
        return "There's no graphics card here that can help, so the processor does it all. A turn can take some minutes."
    return f"It doesn't fit on a card with {round(memory)} GB, so part of it runs on the processor. That's several times slower."


def gigabytes(size: int) -> str:
    return f"{size / GB:.1f} GB" if size < 10 * GB else f"{size / GB:.0f} GB"

"""The ready-made adventures, in the order they'd make one long tale from level 1 to the end."""

from __future__ import annotations

from dndllm26.game.stories import (
    ashfall_road,
    clockwork_abbey,
    drowned_bell,
    embers_of_empire,
    gilded_bazaar,
    green_king,
    hollow_crown,
    last_bridge,
    mire_of_whispers,
    pale_march,
    salt_and_lanterns,
    shattered_gate,
)
from dndllm26.game.stories.shape import Story

STORIES: tuple[Story, ...] = (
    shattered_gate.STORY,
    salt_and_lanterns.STORY,
    mire_of_whispers.STORY,
    clockwork_abbey.STORY,
    ashfall_road.STORY,
    pale_march.STORY,
    drowned_bell.STORY,
    gilded_bazaar.STORY,
    green_king.STORY,
    hollow_crown.STORY,
    last_bridge.STORY,
    embers_of_empire.STORY,
)
BY_NUMBER = {story.number: story for story in STORIES}


def story_of(document_id: int) -> Story | None:
    """The story a campaign's link points at. Its number is kept below zero there, so it can't be
    mistaken for a lore book."""
    return BY_NUMBER.get(-document_id)

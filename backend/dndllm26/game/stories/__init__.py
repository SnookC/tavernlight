"""The ready-made adventures, in the order they'd make one long tale from level 1 to the end."""

from __future__ import annotations

from dndllm26.game.stories import (
    ashfall_road,
    city_under_glass,
    clockwork_abbey,
    drowned_bell,
    embers_of_empire,
    gilded_bazaar,
    green_king,
    hollow_crown,
    last_bridge,
    laughing_cure,
    mire_of_whispers,
    night_mail,
    pale_march,
    salt_and_lanterns,
    seventh_course,
    shattered_gate,
    trolls_advocate,
    vacancy_in_hell,
    white_silence,
    wyrms_ledger,
)
from dndllm26.game.stories.shape import Story

STORIES: tuple[Story, ...] = (
    shattered_gate.STORY,
    salt_and_lanterns.STORY,
    mire_of_whispers.STORY,
    laughing_cure.STORY,
    night_mail.STORY,
    clockwork_abbey.STORY,
    ashfall_road.STORY,
    seventh_course.STORY,
    pale_march.STORY,
    drowned_bell.STORY,
    white_silence.STORY,
    trolls_advocate.STORY,
    gilded_bazaar.STORY,
    green_king.STORY,
    city_under_glass.STORY,
    hollow_crown.STORY,
    wyrms_ledger.STORY,
    last_bridge.STORY,
    vacancy_in_hell.STORY,
    embers_of_empire.STORY,
)
BY_NUMBER = {story.number: story for story in STORIES}


def story_of(document_id: int) -> Story | None:
    """The story a campaign's link points at. Its number is kept below zero there, so it can't be
    mistaken for a lore book."""
    return BY_NUMBER.get(-document_id)

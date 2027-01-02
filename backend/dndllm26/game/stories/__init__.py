"""The ready-made adventures, in the order they'd make one long tale from level 1 to the end."""

from __future__ import annotations

from dndllm26.game.stories import (
    ashfall_road,
    behind_the_ovens,
    city_under_glass,
    clockwork_abbey,
    crown_for_one_evening,
    drowned_bell,
    embers_of_empire,
    forgotten_wednesday,
    gilded_bazaar,
    goose_war,
    green_king,
    hollow_crown,
    last_bridge,
    laughing_cure,
    mire_of_whispers,
    night_mail,
    pale_march,
    salt_and_lanterns,
    seven_scarecrows,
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
    forgotten_wednesday.STORY,
    goose_war.STORY,
    behind_the_ovens.STORY,
    seven_scarecrows.STORY,
    crown_for_one_evening.STORY,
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
# What somebody feels like tonight, and the stories that are it. Most are two things.
MOODS: dict[str, frozenset[int]] = {
    "First evening": frozenset({1, 2, 21, 22, 23, 24, 25}),
    "Funny": frozenset({2, 13, 18, 19, 20, 21, 22, 25}),
    "Mystery": frozenset({1, 2, 4, 13, 14, 21, 24}),
    "Dungeon": frozenset({1, 4, 7, 16, 23}),
    "Spooky": frozenset({3, 6, 9, 13, 24}),
    "Schemes": frozenset({8, 10, 14, 17, 19, 20, 25}),
    "The long road": frozenset({5, 6, 11, 12, 15, 18}),
}


def moods_of(number: int) -> list[str]:
    return [mood for mood, numbers in MOODS.items() if number in numbers]


def story_of(document_id: int) -> Story | None:
    """The story a campaign's link points at. Its number is kept below zero there, so it can't be
    mistaken for a lore book."""
    return BY_NUMBER.get(-document_id)

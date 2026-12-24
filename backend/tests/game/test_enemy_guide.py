"""The referee is shown the monsters this party could meet, plus any the story names: with more
than a hundred to choose from, the whole list would slow every turn down."""

from __future__ import annotations

from dndllm26.game.prompts import _enemy_guide


def test_a_new_hero_sees_what_a_new_hero_might_meet() -> None:
    guide = _enemy_guide("", 1, "I walk down the road")
    assert "goblin (" in guide and "stirge (" in guide and "bandit (" in guide
    assert "lich (" not in guide and "adult_dragon (" not in guide and "troll (" not in guide


def test_a_seasoned_party_sees_far_more() -> None:
    guide = _enemy_guide("", 24, "I walk down the road")
    assert "lich (" in guide and "adult_dragon (" in guide


def test_a_monster_the_story_names_is_always_there() -> None:
    assert "lich (" in _enemy_guide("", 1, "I spit at the lich")
    assert "young_blue_dragon (" in _enemy_guide("", 1, "The blue dragon wakes. I draw my bow.")


def test_the_guide_stays_short_and_keeps_out_what_the_player_avoids() -> None:
    assert len(_enemy_guide("", 1, "")) < 2600
    assert "spider" not in _enemy_guide("spiders", 24, "")

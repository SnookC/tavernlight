from __future__ import annotations

from dndllm26.game.prompts import light_line
from dndllm26.game.types import CharacterSnapshot


def _hero(name: str, ancestry: str, inventory: tuple[str, ...] = ()) -> CharacterSnapshot:
    return CharacterSnapshot(
        name=name,
        ancestry=ancestry,
        character_class="Fighter",
        backstory="",
        role="protagonist",
        level=1,
        abilities=(("wisdom", 10),),
        current_hp=10,
        max_hp=10,
        armor_class=12,
        skills=(),
        inventory=inventory,
        conditions=(),
    )


def test_the_gm_knows_who_sees_in_the_dark_and_what_light_the_party_carries() -> None:
    line = light_line((_hero("Brann", "Dwarf"), _hero("Tess", "Human", ("torch (3)", "rope"))))
    assert "darkvision: Brann" in line and "light carried: torch (3)" in line
    assert "Tess" not in line.split("light carried")[0]


def test_a_party_with_no_darkvision_and_no_light_is_told_so() -> None:
    line = light_line((_hero("Tess", "Human", ("rope",)),))
    assert "no one has darkvision" in line and "no light source" in line

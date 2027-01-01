"""A blow of two kinds, of which the foe only minds one."""

from dndllm26.game.damage_types import temper, temper_line


def test_only_the_part_that_was_slowed_is_named() -> None:
    kinds = ("fire", "bludgeoning")
    through, verdict = temper("shambling_mound", 156, kinds)
    assert (through, verdict) == (117, "resists")
    line = temper_line("The mound", kinds, verdict, "shambling_mound")
    assert line == "The mound resists fire, and takes half of that."


def test_one_kind_reads_as_ever() -> None:
    assert (
        temper_line("The mound", ("fire",), "resists", "shambling_mound")
        == "The mound resists fire: half damage."
    )


def test_both_kinds_resisted_reads_as_ever() -> None:
    line = temper_line("The mound", ("fire", "cold"), "resists", "shambling_mound")
    assert line == "The mound resists fire and cold: half damage."


def test_immune_to_one_of_two() -> None:
    line = temper_line("The skeleton", ("poison", "piercing"), "resists", "skeleton")
    assert line == "The skeleton is immune to poison, and none of that gets through."

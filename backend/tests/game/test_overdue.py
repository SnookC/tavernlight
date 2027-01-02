"""What has been on its way for long enough arrives."""

from __future__ import annotations

from dndllm26.game.combat import assess_combat
from dndllm26.game.overdue import overdue_line

# What the storyteller wrote on the night of January 1, 2027, the newest first.
CRACK = [
    "Sergeant Pell watches you, her gaze steady. As you move closer, the skeleton’s fingers clench, pulling itself further from the ground.",
    "“Stay alert,” she warns. A skeleton, its bones creaking, emerges from the crack, its hands reaching out as if seeking help.",
    "A crowd has gathered around the oath-stone, where a skeleton is pulling itself out of the ground.",
]


def test_in_the_third_scene_it_is_here() -> None:
    line = overdue_line("I look at the chisel marks on the stone.", CRACK)
    assert (
        line.startswith("The skeleton has been on its way for 3 scenes now")
        and "attacks the hero" in line
    )


def test_whoever_stands_there_with_an_axe_waits_less() -> None:
    assert overdue_line("I grip my axe and step up to the stone.", CRACK[:2])
    assert not overdue_line("I look at the stone.", CRACK[:2])
    assert not overdue_line("I grip my axe.", CRACK[:1]), "it has only just been seen"


def test_whoever_goes_away_gets_away() -> None:
    assert not overdue_line("I retreat to the inn.", CRACK)
    assert not overdue_line("I run.", CRACK)


def test_nothing_is_coming() -> None:
    quiet = [
        "The ferry is late. “A skeleton crawled out of there once,” says Harrow, and spits."
    ] * 3
    assert not overdue_line("I draw my sword.", quiet)
    assert not overdue_line("I draw my sword.", [])


def test_and_then_there_is_a_fight() -> None:
    for told in ("The skeleton breaks free and swings its rusty blade at you.", "With a shriek the skeleton claws at you.", "The skeleton leaps at you.",
                 "It attacks you, and bites you in the arm.",
                 "The snake suddenly lunges, fangs bared and ready to strike.", "You narrowly avoid the venomous bite."):  # fmt: skip
        assert assess_combat("I wait.", told, context_text=CRACK[0]).starts, told
    for told in ("The skeleton swings on its rope.", "Mira grabs your favorite pie from the shelf.", "The goat goes for your hat, and misses.", "You narrowly avoid a puddle.", "The snake is coiled and ready to strike."):  # fmt: skip
        assert not assess_combat("I wait.", told).starts, told


def test_the_dead_soldiers_of_the_first_evening() -> None:
    scenes = [
        "The dead soldiers continue to rattle their bones, their hollow eyes fixed on you.",
        "The dead soldiers are now fully out of the crack, and their hollow eyes fix on you.",
        "Dead soldiers, in tattered city colors, are pulling themselves out of the ground.",
    ]
    assert overdue_line("I ask the sergeant about the stone.", scenes).startswith(
        "The skeleton has been on its way"
    )
    wolves = [
        "The howls of the wolves come closer, and something prowls at the edge of the light: a wolf."
    ] * 3
    assert overdue_line("I look for tracks.", wolves).startswith("The wolf")

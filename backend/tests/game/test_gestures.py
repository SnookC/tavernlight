"""The eyes narrow once, and not in every scene. Every scene here was written by the real storyteller, on the night of
January 1, 2027."""

from __future__ import annotations

import pytest

from dndllm26.game.gestures import gestures_in, nothing_twice, without_the_running_gag

GATE = (
    "Garret’s eyes narrow as he studies you. “I don’t have time for games,” he growls, stepping closer, his hand resting on the hilt of a "
    "rusted dagger. The mine entrance remains sealed, its secrets hidden behind the thick iron bars. His grip tightens on the dagger."
)


@pytest.mark.parametrize(
    ("scene", "mended"),
    [
        ("“Illusions won’t work on me,” he snarls, his grip tightening on his dagger. “I’ve seen too many tricks like that. If you’re up to no "
         "good, you’ll have to find another way in, and there isn’t one.”",
         "“Illusions won’t work on me,” he snarls. “I’ve seen too many tricks like that. If you’re up to no good, you’ll have to find another "
         "way in, and there isn’t one.”"),
        # Somebody has to be speaking, when the sentence that named them is gone.
        ("Garret’s grip tightens on his dagger as he peers at you skeptically. “I don’t care about your excuses,” he growls. “The mine is "
         "off-limits, and I’m not letting anyone in, no matter what they claim or who sent them.”",
         "“I don’t care about your excuses,” Garret growls. “The mine is off-limits, and I’m not letting anyone in, no matter what they claim "
         "or who sent them.”"),
        ("Garret’s eyes narrow as you hesitate, and he steps forward. “What are you planning?” he says. Mira, who had lingered nearby, comes "
         "over with a basket of bread and looks from one of you to the other.",
         "Garret steps forward. “What are you planning?” he says. Mira, who had lingered nearby, comes over with a basket of bread and looks "
         "from one of you to the other."),
        # What he sees is new, even if the eyes aren't.
        ("You hear the door creak again, and Finnick Bow reenters, his eyes narrowing as he spots the envelope and vial in your hand. “What’s "
         "that?” he demands, reaching for them across the table.",
         "You hear the door creak again, and Finnick Bow reenters and spots the envelope and vial in your hand. “What’s that?” he demands, "
         "reaching for them across the table."),
        ("A goat has got past the bars, and nobody knows how. It stands on the far side, as calm as a judge, and chews on a warning sign. The mine entrance remains "
         "sealed, its secrets hidden behind the barred gate, and Garret blocks your path.",
         "A goat has got past the bars, and nobody knows how. It stands on the far side, as calm as a judge, and chews on a warning sign."),
    ],
)  # fmt: skip
def test_what_has_been_shown_goes(scene, mended) -> None:
    assert nothing_twice(scene, [GATE]) == mended


@pytest.mark.parametrize(
    "scene",
    [
        # New here.
        "Mira crosses her arms, her brow furrowing. “You shouldn’t go in there,” she says. “My brother did, and he came back with somebody else’s boots on.”",
        # Said, and not shown.
        "“The mine entrance remains sealed, its secrets hidden behind the thick iron bars,” Mira reads from her notes, and puts them down on the wet table.",
        "“His eyes narrow, his grip tightening on the dagger, and that’s when I ran,” says Mira. She laughs so hard that she has to sit down on the steps.",
        # Somebody goes.
        "“Kellen might tell you more,” Mira whispers, her eyes narrowing before she turns to leave. The gate is as shut as it was, and the goat has the sign.",
        # Too little would be left.
        "Garret’s eyes narrow as you wait.",
        # Something happens in it.
        "The lamp goes out, and somebody swears. His hand resting on the hilt of a rusted dagger, Garret walks over to the gate and opens it for the two of you.",
    ],
)  # fmt: skip
def test_everything_else_stays(scene) -> None:
    assert nothing_twice(scene, [GATE]) == scene


def test_the_first_scene_is_left_alone() -> None:
    assert nothing_twice(GATE, []) == GATE


def test_gestures_are_known_in_every_form() -> None:
    for one in (
        "his eyes narrowing",
        "Her eyes narrow.",
        "narrows her eyes",
        "The old man’s eyes have narrowed",
    ):
        assert gestures_in(one) == {"eye narrow"}, one
    assert gestures_in("She crosses her arms, and the lantern casts long shadows.") == {
        "arm cros",
        "cast",
    }
    assert gestures_in("The ferry is late.") == set()


def test_it_isnt_always_the_eyes() -> None:
    """Narrowing, widening, darting: after two scenes of it, it's only eyes."""
    before = [
        "Jorin’s eyes dart around the clearing.",
        "“No,” says Jorin, his eyes widening.",
        "The rain falls.",
    ]
    scene = (
        "“Let’s be careful,” Jorin says, his eyes fixed on the prints, his voice trembling. “Whoever left these is in trouble, and whoever follows "
        "them will be.” You find a boot in the leaves, and the sole is worn through to the nail."
    )
    told = nothing_twice(scene, before)
    assert "eyes" not in told and "his voice trembling" in told, (
        "nothing has been said about a voice yet"
    )
    assert nothing_twice(scene, before[1:]) == scene, "once is no habit"


BOOT = (
    "“The gong goes for supper,” says Lady Crane. She holds out a page of notes, and there are more names on it than you have fingers. "
    "{boot} Somewhere below a door bangs, and forty voices begin to talk at once about the soup."
)
EARLIER = [
    "“Chin up,” says Basil. Under the bed, the boot shifts slightly, hinting at somebody who watches.",
    "“Just the cuff,” says Basil. Under the bed, the boot shifts again.",
]


def test_the_boot_under_the_bed_shifts_twice_and_no_more() -> None:
    told = BOOT.format(
        boot="Under the bed, the boot shifts again, but there's no further movement."
    )
    assert "boot" not in nothing_twice(told, EARLIER, "I read the notes.")
    assert "boot" in nothing_twice(told, EARLIER[:1], "I read the notes."), "once more is fine"
    asked = without_the_running_gag(told, EARLIER, "I look at the boot under the bed.")
    assert "boot" in asked
    found = BOOT.format(boot="Under the bed, the boot shifts, and now a hand comes out after it.")
    assert "a hand comes out" in nothing_twice(found, EARLIER, "I read the notes.")

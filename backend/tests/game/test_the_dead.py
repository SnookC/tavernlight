"""The dead stay dead, and a chest that nobody guards is a lid."""

from __future__ import annotations

import asyncio

import pytest

from dndllm26.game.narration import told_afresh
from dndllm26.game.the_dead import let_them_lie, lid_up, names_of, stays_shut, up_and_about

DEAD = ("Provost Ilme Carrow",)
UP = (
    "As you open the brass case, the mechanism resists. Provost Ilme Carrow's eyes narrow as she observes your "
    "futile efforts, a smirk curling her lips. “Such a pity,” she remarks coldly. The case stays shut, and the "
    "great glass turns a little by itself, toward a star that isn't there."
)


def test_only_the_slain_stay_away() -> None:
    assert names_of(("Vessa (slain)", "Rusk (captured)")) == ("Vessa",)


@pytest.mark.parametrize(
    ("told", "up"),
    [
        (UP, True),
        ("Ilme Carrow nods.", True),
        ("Provost Ilme Carrow lies motionless on the ground, her eyes on the glass.", False),
        ("“Provost Ilme Carrow smiles at nobody,” says Pim.", False),
        ("Her brother, Tam Carrow, looks up from the letter.", False),
        ("The guards look for whoever killed Provost Ilme Carrow.", False),
    ],
)
def test_who_is_up_and_about(told: str, up: bool) -> None:
    assert bool(up_and_about(told, DEAD)) is up


def test_whoever_is_called_back_may_come() -> None:
    assert up_and_about(UP, DEAD, "I cast Speak with Dead on the Provost.") == ""
    assert up_and_about(UP, ()) == ""


class Models:
    """Writes the scene that it was given, and remembers what it was asked."""

    def __init__(self, *scenes: str) -> None:
        self.scenes, self.asked = list(scenes), []

    async def stream_dm(self, system: str, prompt: str, *, narration_style: str):
        self.asked.append(prompt)
        yield self.scenes.pop(0)


def _again(models: Models, draft: str) -> str:
    return asyncio.run(
        told_afresh(models, "", "Go on.", draft, [], narration_style="focused", dead=DEAD)
    )


def test_the_scene_is_written_again_without_them() -> None:
    better = (
        "The lid gives, all at once. Inside there's a chart of a sky with one star too many in it."
    )
    models = Models(better)
    assert _again(models, UP) == better
    assert "Provost Ilme Carrow is dead." in models.asked[0]
    assert _again(Models(), better) == better  # nothing wrong with it, and nobody is asked


def test_when_they_are_up_again_they_are_taken_out() -> None:
    told = _again(Models(UP), UP)
    assert "Carrow" not in told and "toward a star that isn't there" in told
    assert let_them_lie("Ilme Carrow nods.", DEAD) == "Ilme Carrow nods."  # better than no scene


SHUT = (
    "As you attempt to open the brass case once more, the mechanism resists your efforts, rattling and clicking but "
    "refusing to budge. Linus holds the lantern higher. “It won't open,” he says."
)
INSIDE = "76,000 gp and a +3 rapier"


def _open(models: Models, draft: str) -> str:
    return asyncio.run(
        told_afresh(models, "", "Go on.", draft, [], narration_style="focused", inside=INSIDE)
    )


def test_a_lid_that_is_up_is_up() -> None:
    assert stays_shut(SHUT) and not stays_shut("“It won't open,” he says, and it opens.")
    better = (
        "The lid comes up without a sound, and the lantern finds gold, and a rapier on top of it."
    )
    models = Models(better)
    assert _open(models, SHUT) == better and INSIDE in models.asked[0]
    told = _open(Models(SHUT), SHUT)
    assert told.startswith(f"The lid comes up. In there: {INSIDE}.") and "resists" not in told
    assert "Linus holds the lantern higher." in told and lid_up(SHUT, INSIDE) == told


def test_a_shut_chest_may_stay_shut() -> None:
    told = asyncio.run(told_afresh(Models(), "", "Go on.", SHUT, [], narration_style="focused"))
    assert told == SHUT

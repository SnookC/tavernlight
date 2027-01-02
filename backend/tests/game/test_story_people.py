"""The keeper of the light is a woman, and alive, and the adventure says so."""

from __future__ import annotations

import asyncio

import pytest

from dndllm26.game.adventure_store import adventure_snapshot, begin_story
from dndllm26.game.narration import told_afresh
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.story_people import cast, found_dead, people_lines

SALT = next(number for number, story in BY_NUMBER.items() if story.title == "Salt and Lanterns")
DEAD = "The figure on the ground is Josune, pale and still, with a look of terror frozen on his face. The villagers stand around him and say nothing at all."
ALIVE = "The figure on the ground is a fisherman you have never seen, and he opens one eye. “Josune?” he says. “Gone since last night.”"


def test_an_adventure_knows_its_people() -> None:
    known = {name: (word, alive) for name, word, alive in cast(SALT)}
    assert known["Josune Hale"] == ("she", True) and known["Finnick Bow"][0] == "he"
    first = people_lines(SALT, BY_NUMBER[SALT].parts[0])
    assert any(one.startswith("Finnick Bow (a man) - ferryman") for one in first)
    assert any(one.startswith("Josune Hale (a woman) - only spoken of in this part") for one in first)  # fmt: skip


def test_every_story_has_people_with_proper_names() -> None:
    for number in BY_NUMBER:
        people = cast(number)
        assert people
        for name, word, _alive in people:
            assert name.split()[0] not in {"The", "Dr", "Friends"} and word in {"he", "she", ""}
        for part in BY_NUMBER[number].parts:
            assert len(people_lines(number, part)) >= len(part.people)


@pytest.mark.parametrize(
    ("told", "who"),
    [
        (DEAD, "Josune Hale"),
        ("The body of Josune Hale lies by the mill.", "Josune Hale"),
        ("They fear that Josune is dead.", ""),
        ("“Josune is dead,” he lies.", ""),
        ("Josune Hale is dead.", "Josune Hale"),
        ("There lies Josune, dead.", "Josune Hale"),
        ("Josune looks half-dead and very cross.", ""),
        ("Josune stands by the dead fire." , ""),
        ("A dead gull lies on the step.", ""),
    ],
)  # fmt: skip
def test_who_lies_there(told, who) -> None:
    assert found_dead(told, ("Josune Hale",)) == who


class _Teller:
    goes_on = False

    def __init__(self, *drafts: str) -> None:
        self.drafts, self.prompts = list(drafts), []

    async def stream_dm(self, _system, prompt, **_more):
        self.prompts.append(prompt)
        yield self.drafts.pop(0)


def _tell(teller, alive=("Josune Hale",)) -> str:
    return asyncio.run(told_afresh(teller, "s", "p", DEAD, [], narration_style="balanced", alive=alive))  # type: ignore[arg-type]  # fmt: skip


def test_nobody_finds_her_dead() -> None:
    teller = _Teller(ALIVE)
    assert _tell(teller) == ALIVE and "Josune Hale is alive" in teller.prompts[0]
    assert _tell(_Teller(DEAD)) == DEAD  # asked once, and no more
    assert _tell(_Teller(), alive=()) == DEAD


def test_the_gm_is_told(engine) -> None:
    from sqlmodel import Session

    from tests.game.test_jobs import _town

    with Session(engine) as session:
        cid = _town(session, level=1)
        begin_story(session, cid, BY_NUMBER[SALT], met=True)
        session.commit()
        adventure = adventure_snapshot(session, cid)
        assert "Josune Hale" in adventure.alive
        assert any("only spoken of in this part" in one for one in adventure.npcs)

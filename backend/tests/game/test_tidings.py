"""What the game settles between two scenes has to be told in the next one."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.tidings import since_the_last_scene, stays_here, tidings_line
from tests.game.test_crafting import _hero

LETTER = "A letter from Durra Sund (d20: 14). Silk: your 2,000 gp have become 2,100 gp. The coin is in the bag it came in."


def _turns(*rows: tuple[str, str]) -> list[SimpleNamespace]:
    return [SimpleNamespace(speaker=who, content=said) for who, said in rows]


@pytest.mark.parametrize(
    ("line", "news"),
    [
        (LETTER, True),
        ("The week's takings from your 20 businesses: 6,410 gp.", True),
        (
            "Trouble at The Gull: the beer is off. Mira sends for you, and nothing comes in until then.",
            True,
        ),
        (
            "The Pell sisters come for their money and take 220 gp. You're even. They look sad about it.",
            True,
        ),
        ("Jorah Saffron comes for the money: 22,000 gp. You're even.", True),
        (
            "Old Bert comes for the saffron you promised. There is none, so it's the money: 40 gp.",
            True,
        ),
        (
            "Wings over the roofs. The red dragon has counted its gold, and it is 9,000 gp short.",
            True,
        ),
        ("Sewer plague breaks out in Cora: a level of exhaustion.", True),
        ("Cora takes 7 damage (2d6: 3 + 4), a fall. HP 20/27.", False),
        ("Here for the taking: 200 gp and a pearl. Say what you take, or use the card.", False),
        ("Rest check: 4 on a d6.", False),
    ],
)
def test_what_is_news(line: str, news: bool) -> None:
    assert bool(since_the_last_scene(_turns(("DM", "It rains."), ("System", line)))) is news


def test_only_since_the_last_scene_and_without_the_dice() -> None:
    told = _turns(("System", LETTER), ("DM", "Durra laughs."), ("Player", "I wait."))
    assert tidings_line(told) == ""
    told = _turns(("DM", "It rains."), ("System", LETTER), ("Player", "I wait."))
    assert "2,100 gp" in tidings_line(told) and "d20" not in tidings_line(told)


def test_the_scene_stays_put() -> None:
    assert "at The Gull" in stays_here("I ask her about the silk.", "The Gull")
    assert stays_here("I leave the inn and go to the docks.", "The Gull") == ""
    assert stays_here("I ask her about the silk.", "") == ""


def test_the_gm_hears_of_it(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        session.add(Turn(campaign_id=cid, speaker="DM", content="Rain runs down the window."))
        session.flush()
        session.add(Turn(campaign_id=cid, speaker="System", content=LETTER))
        session.commit()
        ready = prepare_action(
            session, campaign_id=cid, idempotency_key="a", action="I greet Durra."
        )
        told = build_dm_prompt(ready.context, "I greet Durra.", [])[1]
        assert "This has reached the hero" in told and "your 2,000 gp have become 2,100 gp" in told
        assert "The scene stays where it is" in told

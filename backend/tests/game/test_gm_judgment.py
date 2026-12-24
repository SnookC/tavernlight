"""A real GM rolls only when failure matters, keeps a story moving on a miss, and varies its words.

The examples come from a real session: three fruitless book studies, a second Persuasion roll
straight after a successful one, and "the guard's patrol remains vigilant" over and over.
"""

from __future__ import annotations

import asyncio

import pytest

from dndllm26.game import style
from dndllm26.game.prompts import (
    build_dm_prompt,
    build_roll_decision_messages,
    build_roll_resolution_prompt,
    overused_phrases,
)
from dndllm26.game.rules import decide_roll
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.types import (
    CampaignContext,
    DiceRollSnapshot,
    PendingRollSnapshot,
    TurnSnapshot,
    WorldSnapshot,
)


@pytest.fixture(autouse=True)
def _true_style():
    style.configure("true")
    yield
    style.configure("true")


def _context(turns: tuple[TurnSnapshot, ...] = ()) -> CampaignContext:
    return CampaignContext(
        campaign_id=1,
        title="The Gate",
        setting="A walled city",
        tone="grim",
        characters=(),
        turns=turns,
        world=WorldSnapshot(
            current_location="Quiet thoroughfare",
            active_objective="Find the vault",
            scene_summary="A merchant hurries past.",
            choices=(),
            npcs=("Merchant", "Guard"),
        ),
        lore_documents=(),
    )


REPEATING = (
    TurnSnapshot("DM", "You study the books. The guard's patrol remains vigilant as dusk falls."),
    TurnSnapshot("Player", "Study again."),
    TurnSnapshot("DM", "Frustration gnaws at you. The guard's patrol remains vigilant nearby."),
    TurnSnapshot("Player", "Search the street."),
    TurnSnapshot(
        "DM", "Nothing turns up and frustration gnaws at you; the guard's patrol remains vigilant."
    ),
)


def test_phrases_the_gm_keeps_repeating_are_found() -> None:
    phrases = overused_phrases(REPEATING)
    assert any("patrol remains vigilant" in phrase for phrase in phrases)
    assert any("frustration gnaws" in phrase for phrase in phrases)
    assert all(len(phrase.split()) >= 2 for phrase in phrases)


def test_fresh_narration_has_nothing_to_avoid() -> None:
    turns = (
        TurnSnapshot("DM", "Rain hammers the slate roofs."),
        TurnSnapshot("DM", "A bell tolls twice."),
    )
    assert overused_phrases(turns) == []


def test_narrator_is_told_to_avoid_its_repeated_phrases() -> None:
    _system, user = build_dm_prompt(_context(REPEATING), "Look around.", [])
    assert "Avoid these phrases" in user and "patrol remains vigilant" in user
    _system, fresh = build_dm_prompt(_context(), "Look around.", [])
    assert "Avoid these phrases" not in fresh


def _resolution(outcome: str) -> str:
    pending = PendingRollSnapshot(
        id=1,
        campaign_id=1,
        action_request_id=1,
        action_text="Study the books.",
        formula="1d20+2",
        ability="Intelligence",
        skill="History",
        dc=15,
        reason="Recall lore",
        narration="",
        status="pending",
    )
    roll = DiceRollSnapshot(
        id=1,
        pending_roll_id=1,
        formula="1d20+2",
        rolls=(3,),
        modifier=2,
        total=5,
        dc=15,
        outcome=outcome,
        reason="Recall lore",
    )
    _system, user = build_roll_resolution_prompt(_context(REPEATING), pending, roll, [])
    return user


def test_the_gm_hears_only_the_half_that_counts() -> None:
    user = _resolution("success")
    assert "THE CHECK SUCCEEDED" in user and "THE CHECK FAILED" not in user


def test_a_failure_still_changes_the_situation() -> None:
    user = _resolution("failure")
    assert "nothing rescues it" not in user
    assert "THE CHECK FAILED" in user and "THE CHECK SUCCEEDED" not in user
    assert "Tell what goes wrong instead" in user
    assert "patrol remains vigilant" in user  # repeated phrases are avoided here too


def test_referee_knows_when_not_to_roll() -> None:
    _system, user = build_roll_decision_messages(_context(), "Take my time studying the books.")
    assert "no time pressure" in user
    assert "follow-up" in user


class FakeReferee:
    utility_model = "test"

    def __init__(self, decision: RollDecisionOutput) -> None:
        self.decision = decision

    async def chat_structured(self, *_args, **_kwargs) -> RollDecisionOutput:
        return self.decision


PERSUADE = RollDecisionOutput(
    requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="Coax more out of her"
)


def _after(roll_line: str) -> CampaignContext:
    return _context(
        (
            TurnSnapshot("Player", "Confront the merchant."),
            TurnSnapshot("Roll", roll_line),
            TurnSnapshot("DM", "She agrees to talk, though guarded."),
        )
    )


def test_no_second_roll_right_after_a_success_with_the_same_skill() -> None:
    context = _after("Charisma (Persuasion): 1d20-1 -> [16] -1 = 15 vs DC 15: success")
    decision = asyncio.run(
        decide_roll(FakeReferee(PERSUADE), context, "Ask merchant for more details.")
    )
    assert decision.requires_roll is False


def test_a_failed_or_different_check_still_rolls() -> None:
    failed = _after("Charisma (Persuasion): 1d20-1 -> [3] -1 = 2 vs DC 15: failure")
    assert (
        asyncio.run(decide_roll(FakeReferee(PERSUADE), failed, "Ask again.")).requires_roll is True
    )
    other = _after("Dexterity (Stealth): 1d20+5 -> [18] +5 = 23 vs DC 15: success")
    assert asyncio.run(decide_roll(FakeReferee(PERSUADE), other, "Ask her.")).requires_roll is True


def test_names_and_places_in_the_world_are_not_flagged() -> None:
    turns = (
        TurnSnapshot("Player", "Explore the quieter thoroughfare."),
        TurnSnapshot(
            "DM", "The key or seal is not here. The quieter thoroughfare is empty, no new leads."
        ),
        TurnSnapshot(
            "DM", "You think of the key or seal again. The quieter thoroughfare hums; no new leads."
        ),
    )
    phrases = overused_phrases(turns, known_words={"key", "seal"})
    assert phrases == ["no new leads"]


def test_curly_apostrophes_do_not_split_words() -> None:
    turns = (
        TurnSnapshot("DM", "The guard\u2019s patrol remains vigilant."),
        TurnSnapshot("DM", "Again the guard\u2019s patrol remains vigilant."),
    )
    assert "the guard's patrol remains vigilant" in overused_phrases(turns)

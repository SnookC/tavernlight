"""Small local models often get the shape right and a detail wrong (a DC of 30, a number as text,
a monster name that isn't one of ours, an extra key). Such replies are mended instead of thrown
away, so the GM's call stands rather than the game falling back to its crude rules."""

from __future__ import annotations

import json

from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.llm.repair import lenient_validate


def _decision(**changes) -> str:
    base = {
        "requires_roll": True,
        "narration": "",
        "formula": "1d20",
        "ability": "Dexterity",
        "skill": "Saving Throw",
        "dc": 14,
        "reason": "Falling rocks",
        "encounter_enemies": [],
        "encounter_names": [],
        "action_summary": "dodge",
        "lore_query": "rocks",
        "repeat_of_failed": False,
    }
    base.update(changes)
    return json.dumps(base)


def test_a_dc_out_of_range_is_clamped() -> None:
    assert lenient_validate(RollDecisionOutput, _decision(dc=30)).dc == 25
    assert lenient_validate(RollDecisionOutput, _decision(dc=2)).dc == 5


def test_numbers_and_flags_written_as_text_are_read() -> None:
    decision = lenient_validate(RollDecisionOutput, _decision(dc="15", requires_roll="true"))
    assert decision.dc == 15 and decision.requires_roll is True


def test_unknown_monsters_and_extra_keys_are_dropped() -> None:
    decision = lenient_validate(
        RollDecisionOutput,
        _decision(requires_roll=False, encounter_enemies=["bandit", "space_whale"], mood="tense"),
    )
    assert decision.encounter_enemies == ["bandit"]


def test_a_reply_wrapped_in_chatter_is_found() -> None:
    raw = "Sure! Here is the JSON:\n" + _decision() + "\nHope that helps."
    assert lenient_validate(RollDecisionOutput, raw).skill == "Saving Throw"


def test_nonsense_still_fails() -> None:
    assert lenient_validate(RollDecisionOutput, "the goblin laughs") is None
    assert lenient_validate(RollDecisionOutput, '{"requires_roll": "perhaps"}') is None

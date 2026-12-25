"""Out on the road, a real GM rolls for wandering trouble: more often at night, never in town chatter."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.road import is_travel, trouble_check
from tests.game.test_clock import _ready


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


def test_only_setting_out_on_a_journey_counts_as_travel() -> None:
    for text in (
        "We set off along the north road.",
        "I ride to Phandalin.",
        "Travel to the old mill",
        "We follow the trail into the hills",
        "I head east at first light.",
    ):
        assert is_travel(text), text
    for text in ("I walk to the bar.", "I ask Mara about the road.", "I search the crates."):
        assert not is_travel(text), text


def test_trouble_comes_on_an_18_by_day_and_a_16_by_night() -> None:
    assert trouble_check("day", Die(18)) == (18, True)
    assert trouble_check("day", Die(17)) == (17, False)
    assert trouble_check("night", Die(16)) == (16, True)
    assert trouble_check("evening", Die(15)) == (15, False)


def test_a_bad_roll_on_the_road_tells_the_gm_and_leaves_a_note(engine, monkeypatch) -> None:
    import dndllm26.game.play as play_module

    monkeypatch.setattr(play_module, "ROAD_DIE", Die(20))
    with Session(engine) as session:
        campaign_id = _ready(session)
        prep = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="trip",
            action="We set off along the north road.",
        )
        assert prep.context.world.trouble is True
        _system, story = build_dm_prompt(prep.context, prep.action_text, [])
        assert "Trouble on the road" in story or "On the road, the encounter check came up" in story
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert any(note.startswith("Encounter check: 20 on a d20") for note in notes)
        # A retry of the same move still knows trouble is coming.
        assert build_campaign_context(session, campaign_id, turn_limit=10).world.trouble is True


def test_a_quiet_road_or_an_ordinary_move_changes_nothing(engine, monkeypatch) -> None:
    import dndllm26.game.play as play_module

    monkeypatch.setattr(play_module, "ROAD_DIE", Die(3))
    with Session(engine) as session:
        campaign_id = _ready(session)
        prep = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="trip",
            action="We set off along the north road.",
        )
        assert prep.context.world.trouble is False
        _system, story = build_dm_prompt(prep.context, prep.action_text, [])
        assert "Trouble on the road" not in story
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert any("quiet" in note for note in notes)


def test_across_town_is_no_journey() -> None:
    out = "I set out for the job and climb down under the bathhouse."
    assert is_travel(out) and not is_travel(out, in_town=True)
    for far in ("I set out for the old quarry road.", "We leave town and ride north.",
                "I set out for the high pasture an hour north."):  # fmt: skip
        assert is_travel(far, in_town=True), far


def test_nobody_sneaks_without_saying_so() -> None:
    from dndllm26.game.rules import what_was_tried
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(
        action_summary="",
        requires_roll=True,
        ability="Dexterity",
        skill="Stealth",
        dc=15,
        reason="",
    )
    assert what_was_tried(check, "I climb down with my lantern.")["requires_roll"] is False
    assert what_was_tried(check, "I look around the baths carefully.")["skill"] == "Perception"
    assert what_was_tried(check, "I search the tiles carefully.")["skill"] == "Investigation"
    assert what_was_tried(check, "I sneak past the guard.") == {}
    trail = "I go back to the last footprint and follow the trail slowly."
    assert what_was_tried(check, trail)["skill"] == "Survival"
    assert not is_travel(trail, in_town=True) and is_travel(
        "I follow the trail north.", in_town=True
    )

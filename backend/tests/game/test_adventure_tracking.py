"""Each turn the game notes which part of the adventure the hero is in and whether they followed the plot."""

from __future__ import annotations

import asyncio

from sqlmodel import Session, select

from dndllm26.db.models import CampaignAdventure, GameEvent
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_world_update_messages
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.game.types import WorldSnapshot, WorldUpdate
from dndllm26.game.world import analyse_world_update
from tests.game.test_adventure_play import _adventure, _campaign


def _ready(session: Session) -> int:
    from dndllm26.db.models import CampaignOpening

    campaign_id = _campaign(session, _adventure(session))
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _turn(
    session: Session, campaign_id: int, key: str, *, part: str = "", on_plot: bool = False
) -> None:
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=key,
        action="Act.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    update = WorldUpdate(
        location="Road",
        objective="Go on",
        summary="Things happen.",
        choices=("Go on.",),
        adventure_part=part,
        on_plot=on_plot,
    )
    persist_narrative(session, request_id=action.request_id, dm_text="Story.", world_update=update)
    session.commit()


def test_reaching_a_new_part_moves_the_marker_and_resets_the_count(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "t-0001")
        _turn(session, campaign_id, "t-0002", part="phandalin")
        link = session.get(CampaignAdventure, campaign_id)
        assert (link.current_position, link.turns_off_plot) == (1, 0)
        event = session.exec(
            select(GameEvent).where(GameEvent.event_type == "adventure_part_reached")
        ).one()
        assert "Phandalin" in event.payload_json


def test_turns_away_from_the_plot_are_counted_and_plot_turns_reset_them(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        for number in range(3):
            _turn(session, campaign_id, f"r-000{number}")
        assert session.get(CampaignAdventure, campaign_id).turns_off_plot == 3
        _turn(session, campaign_id, "r-0009", on_plot=True)
        assert session.get(CampaignAdventure, campaign_id).turns_off_plot == 0


def test_an_unknown_part_name_leaves_the_marker_alone(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "u-0001", part="The Moon")
        link = session.get(CampaignAdventure, campaign_id)
        assert (link.current_position, link.turns_off_plot) == (0, 1)


def test_the_helper_model_sees_the_parts_and_reports_progress(engine) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, _ready(session), turn_limit=20)
    _system, user = build_world_update_messages(
        "You ride into town.", context.world, adventure=context.adventure
    )
    assert (
        "Goblin Arrows" in user
        and "Phandalin" in user
        and "adventure_part" in user
        and "on_plot" in user
    )

    class Helper:
        utility_model = "helper"

        async def chat_structured(self, *_args, **_kwargs):
            return WorldUpdateOutput(
                location="Phandalin",
                objective="Find Sildar",
                summary="Town.",
                choices=["Visit the inn."],
                adventure_part="Phandalin",
                on_plot=True,
            )

    snapshot = WorldSnapshot(
        current_location="Road", active_objective="Go", scene_summary="", choices=()
    )
    result = asyncio.run(
        analyse_world_update(Helper(), "You ride into town.", snapshot, adventure=context.adventure)  # type: ignore[arg-type]
    )
    assert (result.adventure_part, result.on_plot) == ("Phandalin", True)

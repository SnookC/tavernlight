"""Each turn, what the story says you gained or lost lands in the hero's inventory."""

from __future__ import annotations

import asyncio
import json

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, GameEvent
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_world_update_messages
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.game.types import WorldSnapshot, WorldUpdate
from dndllm26.game.world import analyse_world_update
from tests.game.party import make_party


class LootingModel:
    utility_model = "test"

    async def chat_structured(self, *_args, **_kwargs) -> WorldUpdateOutput:
        return WorldUpdateOutput(
            location="Archive",
            objective="Escape",
            summary="You pocket the coins.",
            choices=["Slip out the back."],
            items_gained=["12 gold pieces", "  ", "silver dagger"],
            items_lost=["healing potion"],
        )


def test_world_update_reports_items_gained_and_lost() -> None:
    current = WorldSnapshot(
        current_location="Archive", active_objective="Escape", scene_summary="", choices=()
    )
    result = asyncio.run(analyse_world_update(LootingModel(), "You find coins.", current))  # type: ignore[arg-type]
    assert result.items_gained == ("12 gold pieces", "silver dagger")
    assert result.items_lost == ("healing potion",)


def test_helper_model_is_asked_for_items_with_amounts() -> None:
    _system, user = build_world_update_messages("You find a purse.", None)
    assert "items_gained" in user and "items_lost" in user
    assert "amount" in user.casefold()


def _ready_party(session: Session) -> int:
    """A party whose opening scene is done and whose hero carries a known kit."""
    campaign_id = make_party(session)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).one()
    hero.inventory_json = json.dumps(
        ["longsword", "shield", "chain mail", "healing potion", "10 gp"]
    )
    session.add_all([opening, hero])
    session.commit()
    return campaign_id


def test_saving_a_turn_updates_only_the_protagonists_inventory(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready_party(session)
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="loot-0001",
            action="Search the chest.",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        update = WorldUpdate(
            location="Vault",
            objective="Leave",
            summary="You loot the chest.",
            choices=("Leave.",),
            items_gained=("12 gold pieces", "silver dagger"),
            items_lost=("healing potion",),
        )
        persist_narrative(
            session,
            request_id=action.request_id,
            dm_text="Twelve gold coins glitter.",
            world_update=update,
        )
        session.commit()
        characters = session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
        hero = next(c for c in characters if c.role == "protagonist")
        ally = next(c for c in characters if c.role != "protagonist")
        assert json.loads(hero.inventory_json) == [
            "longsword",
            "shield",
            "chain mail",
            "22 gp",
            "silver dagger",
        ]
        assert "silver dagger" not in json.loads(ally.inventory_json)
        event = session.exec(
            select(GameEvent).where(GameEvent.event_type == "inventory_changed")
        ).one()
        assert json.loads(event.payload_json) == {
            "character": hero.name,
            "gained": ["12 gold pieces", "silver dagger"],
            "lost": ["healing potion"],
        }


def test_turns_without_items_record_nothing(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready_party(session)
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="loot-0002",
            action="Wait.",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        update = WorldUpdate(
            location="Vault", objective="Leave", summary="Quiet.", choices=("Leave.",)
        )
        persist_narrative(
            session, request_id=action.request_id, dm_text="Nothing.", world_update=update
        )
        session.commit()
        assert (
            session.exec(
                select(GameEvent).where(GameEvent.event_type == "inventory_changed")
            ).first()
            is None
        )

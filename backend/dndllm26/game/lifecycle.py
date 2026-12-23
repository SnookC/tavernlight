from __future__ import annotations

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign


def playable_campaign(session: Session, campaign_id: int) -> Campaign:
    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise NotFoundError("Campaign not found.")
    if campaign.archived_at is not None:
        raise ConflictError("Restore this archived campaign before playing.")
    from dndllm26.game.history import needs_successor

    if needs_successor(session, campaign_id):
        raise ConflictError("Your hero has fallen. Choose a new hero to continue this story.")
    return campaign


def delete_campaign(session: Session, campaign_id: int) -> None:
    """Remove a campaign and everything that belongs to it. Heroes in the roster, lore and
    other campaigns are untouched. Links between rows are cut first so nothing is left dangling."""
    from sqlalchemy import text
    from sqlmodel import SQLModel

    from dndllm26.core.errors import NotFoundError

    if session.get(Campaign, campaign_id) is None:
        raise NotFoundError("Campaign not found.")
    params = {"c": campaign_id}
    statements = [
        "UPDATE actionrequest SET pending_roll_id = NULL, dice_roll_id = NULL, "
        "player_turn_id = NULL, dm_turn_id = NULL WHERE campaign_id = :c",
        "UPDATE turn SET action_request_id = NULL WHERE campaign_id = :c",
        "DELETE FROM combatant WHERE encounter_id IN "
        "(SELECT id FROM encounter WHERE campaign_id = :c)",
        "DELETE FROM gameevent WHERE campaign_id = :c",
        "DELETE FROM diceroll WHERE campaign_id = :c",
        "DELETE FROM pendingroll WHERE campaign_id = :c",
    ]
    for statement in statements:
        session.execute(text(statement), params)
    # Whatever else carries the campaign's id (the links between them are cut above).
    for table in SQLModel.metadata.tables.values():
        if table.name != "campaign" and "campaign_id" in table.columns:
            session.execute(text(f'DELETE FROM "{table.name}" WHERE campaign_id = :c'), params)
    session.execute(text("DELETE FROM campaign WHERE id = :c"), params)
    session.commit()

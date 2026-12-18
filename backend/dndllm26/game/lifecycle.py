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

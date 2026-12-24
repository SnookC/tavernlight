"""Nothing the game works out for the screen gets lost on the way out."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.api.schemas import CampaignDetailOut
from dndllm26.game.campaigns import campaign_detail
from tests.game.party import make_party


def test_the_answer_has_room_for_everything_in_the_campaign(engine) -> None:
    """The web answer keeps only the fields it lists: a new one must be listed or it vanishes."""
    with Session(engine) as session:
        campaign_id = make_party(session)
        found = campaign_detail(session, campaign_id, turn_limit=10)
        assert set(found) - set(CampaignDetailOut.model_fields) == set()

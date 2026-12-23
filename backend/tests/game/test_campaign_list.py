"""Every campaign stays in the list, however many there are: the list once stopped at 100, so
older campaigns (and the one the app had open) quietly disappeared from the sidebar."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Campaign
from dndllm26.game.campaigns import list_campaigns


def test_the_list_has_no_cap(engine) -> None:
    with Session(engine) as session:
        session.add_all(Campaign(title=f"Tale {n}") for n in range(130))
        session.commit()
        assert len(list_campaigns(session)) == 130

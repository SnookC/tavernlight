"""A check that fails goes wrong in a definite way, and in another one each time."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import PendingRoll
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_roll_resolution_prompt
from dndllm26.game.troubles import KNOWING, LOOKING, MOVING, TALKING, trouble_for
from dndllm26.game.types import DiceRollSnapshot, PendingRollSnapshot
from tests.game.test_jobs import _town


def test_none_of_it_comes_twice_in_an_evening() -> None:
    for skill, those in (("Investigation", LOOKING), ("Persuasion", TALKING), ("Stealth", MOVING), ("Arcana", KNOWING)):  # fmt: skip
        told = {trouble_for(skill, 7, at) for at in range(len(those))}
        assert len(told) == len(those) >= 12
        assert all(one[-1] in ".!?" and len(one.split()) <= 34 for one in those)
    assert trouble_for("Investigation", 7, 3) == trouble_for("investigation", 7, 3)
    assert trouble_for("", 7, 3) == trouble_for("Thieves' Tools", 7, 3) == ""


def _asked(context, outcome: str, skill: str = "Investigation") -> str:
    pending = PendingRollSnapshot(5, context.campaign_id, 1, "I search the cellar.", "1d20", "Intelligence", skill, 15, "", "", "resolved")  # fmt: skip
    fields = DiceRollSnapshot.__dataclass_fields__
    values = {"id": 1, "pending_roll_id": 5, "campaign_id": context.campaign_id, "formula": "1d20", "rolls": (4,), "modifier": 0, "total": 4, "dc": 15, "outcome": outcome, "reason": ""}  # fmt: skip
    roll = DiceRollSnapshot(**{name: values[name] for name in fields if name in values})
    return build_roll_resolution_prompt(context, pending, roll, [])[1]


def test_only_when_it_has_failed(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=1)
        context = build_campaign_context(session, cid, turn_limit=6)
        assert "This is what goes wrong here" in _asked(context, "failure")
        assert "This is what goes wrong here" not in _asked(context, "success")
        assert session.exec(select(PendingRoll)).first() is None

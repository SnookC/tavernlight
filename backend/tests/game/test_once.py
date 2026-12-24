"""Things are gained once, and what was sold is gone."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import ActionRequest, Character
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.types import WorldUpdate
from tests.game.test_crafting import _hero


def _turn(session: Session, cid: int, move: str, told: str, **more) -> list[str]:
    ready = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)
    update = WorldUpdate(
        location="Market square", objective="", summary="", choices=("Go.",), said=move, **more
    )
    persist_narrative(session, request_id=ready.request_id, dm_text=told, world_update=update)
    for one in session.exec(select(ActionRequest)).all():
        one.status = "complete"
        session.add(one)
    session.commit()
    return json.loads(
        session.exec(select(Character).where(Character.campaign_id == cid)).one().inventory_json
    )


def test_a_rapier_found_and_then_taken_is_one_rapier(engine) -> None:
    with Session(engine) as session:
        cid, _who = _hero(session, gold=10)
        found = "Inside the chest you find a finely crafted rapier and a scroll."
        pack = _turn(
            session,
            cid,
            "I open the chest.",
            found,
            items_gained=("finely crafted rapier", "scroll"),
        )
        assert "finely crafted rapier" in pack
        pack = _turn(session, cid, "I take the rapier and the scroll.", "You take the rapier and the scroll.",
                     items_gained=("a finely crafted rapier", "scroll"))  # fmt: skip
        assert pack.count("finely crafted rapier") == 1 and not any("(2)" in one for one in pack)
        pack = _turn(
            session,
            cid,
            "I buy another scroll.",
            "She hands you another scroll.",
            items_gained=("scroll",),
        )
        assert "scroll (2)" in pack


def test_the_painting_leaves_with_its_buyer(engine) -> None:
    with Session(engine) as session:
        cid, who = _hero(session, gold=10)
        who.inventory_json = json.dumps(["10 gp", "painting", "rapier"])
        session.add(who)
        session.commit()
        _turn(session, cid, "I let the bidding run.",
              'Marlon announces: "Sold to Lord Dorian!" The painting is handed over, and Lord Dorian rolls it up.')  # fmt: skip
        pack = _turn(session, cid, "I hold out my purse.",
                     "Marlon counts out 360 gold pieces from the sale and hands you the coins.",
                     items_gained=("360 gp",))  # fmt: skip
        assert pack == ["370 gp", "rapier"]


def test_coins_for_something_else_cost_no_painting(engine) -> None:
    with Session(engine) as session:
        cid, who = _hero(session, gold=10)
        who.inventory_json = json.dumps(["10 gp", "painting"])
        session.add(who)
        session.commit()
        pack = _turn(session, cid, "I ask for my wages.",
                     "He admires the painting on your back and hands you 5 gold pieces for the week.",
                     items_gained=("5 gp",))  # fmt: skip
        assert "painting" in pack

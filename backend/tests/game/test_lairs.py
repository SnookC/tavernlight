"""A dragon's nest full of gold: a thief gets some of it, a dragonslayer all of it, and dragons count."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, GameEvent, Turn, WorldState
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set as set_clock
from dndllm26.game.coins import _coin
from dndllm26.game.combat import _finish_victory, enemy_key, start_encounter
from dndllm26.game.finds import open_find
from dndllm26.game.lairs import dragon_for, lair_here, plunders
from dndllm26.game.prompts import build_dm_prompt
from tests.game.test_crafting import _hero, _pack
from tests.game.test_finds import _scene

NEST = (
    "As you approach the dragon’s nest, your lanterns reveal a vast expanse of glittering gold and jewels. The red "
    "wyrm is not present. The treasure is immense, with piles of gold coins and precious gems."
)
FILL = (
    "I sneak down into the nest and fill my bags with gold coins and jewels, as quietly as I can."
)


def _cliffs(session: Session, level: int = 20, told: str = NEST):
    cid, hero = _hero(session, level=level)
    hero.inventory_json = json.dumps(["rapier", "10 gp"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "Cliffs"
    session.add(Turn(campaign_id=cid, speaker="DM", content=told))
    session.commit()
    return cid, hero


def _gold(session: Session, hero) -> int:
    return sum(
        coin[1] or 0 for one in _pack(session, hero) if (coin := _coin(one)) and coin[0] == "gp"
    )


@pytest.mark.parametrize(
    ("move", "yes"),
    [
        (FILL, True),
        ("I take as much gold as I can carry.", True),
        ("I loot the lair.", True),
        ("I scoop up a few gems.", True),
        ("I only look: how much gold is there?", False),
        ("I don't touch the gold.", False),
        ("I look for the dragon.", False),
        ('"Take the gold and go!" I shout.', False),
    ],
)
def test_who_helps_himself(move: str, yes: bool) -> None:
    assert plunders(move) is yes


def test_a_thief_gets_what_the_bags_hold(engine) -> None:
    with Session(engine) as session:
        cid, hero = _cliffs(session)
        assert lair_here(session, cid) == {"who": "the red wyrm", "key": "adult_dragon"}
        ready = _scene(session, cid, FILL, "You fill your bags without a sound.", place="Cliffs")
        got = _gold(session, hero) - 10
        assert 12_000 <= got <= 120_000 and "gemstones" in _pack(session, hero)
        assert "in their bags now" in build_dm_prompt(ready.context, FILL, [])[1]
        _scene(
            session,
            cid,
            "I go back and fill my bags with gold again.",
            "More of it.",
            place="Cliffs",
        )
        assert _gold(session, hero) == got + 10


def test_and_hears_wings(engine) -> None:
    with Session(engine) as session:
        cid, hero = _cliffs(session)
        _scene(session, cid, FILL, "You fill your bags without a sound.", place="Cliffs")
        event = session.exec(select(GameEvent).where(GameEvent.event_type == "lair_robbed")).one()
        due = json.loads(event.payload_json)["due"]
        set_clock(session, cid, due, 0)
        session.commit()
        said = [turn.content for turn in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any(
            line.startswith("Wings over the roofs. The red wyrm has counted") for line in said
        )
        world = build_campaign_context(session, cid, turn_limit=20).world
        assert "comes TODAY" in world.foe_returns and "every coin back" in world.foe_returns
        set_clock(session, cid, due + 1, 0)
        session.commit()
        assert "TODAY" not in build_campaign_context(session, cid, turn_limit=20).world.foe_returns
        assert len([line for line in said if "Wings" in line]) == 1


def test_the_whole_hoard_for_whoever_slays_it(engine) -> None:
    with Session(engine) as session:
        cid, hero = _cliffs(session)
        encounter = start_encounter(session, cid, ("young_dragon",), ("Red Wyrm",))
        wyrm = session.exec(select(Combatant).where(Combatant.side == "enemy")).one()
        assert enemy_key(wyrm) == "adult_dragon"
        wyrm.current_hp, wyrm.defeated = 0, True
        session.add(wyrm)
        _finish_victory(session, encounter, [])
        session.commit()
        before = _gold(session, hero)
        _scene(session, cid, "I take all the gold of the hoard.", "It is yours.", place="Cliffs")
        assert _gold(session, hero) - before >= 60_000 and open_find(session, cid) == []
        assert not session.exec(
            select(GameEvent).where(GameEvent.event_type == "lair_robbed")
        ).all()


def test_no_dragon_no_hoard(engine) -> None:
    with Session(engine) as session:
        cid, hero = _cliffs(
            session, told="A gull sits on its nest. Down in the village somebody counts coins."
        )
        assert lair_here(session, cid) is None
        _scene(session, cid, "I take the gold coins from the table.", "He frowns.", place="Cliffs")
        assert _gold(session, hero) == 10


def test_a_dragon_is_as_old_as_makes_sense() -> None:
    assert dragon_for("red", 3) == "young_dragon" and dragon_for("", 20) == "adult_dragon"
    assert dragon_for("golden", 12) == "young_gold_dragon"
    assert dragon_for("white", 80) == "ancient_white_dragon"


def test_the_hunt_is_over_with_the_gold_in_the_bag(engine) -> None:
    from dndllm26.db.models import Quest

    with Session(engine) as session:
        cid, _hero_ = _cliffs(session)
        for title in ("Dragon's Treasure", "Investigate the boulder", "Find the dragon's egg"):
            session.add(Quest(campaign_id=cid, title=title, objective=title, status="active"))
        session.commit()
        _scene(session, cid, FILL, "You fill your bags without a sound.", place="Cliffs")
        done = {one.title for one in session.exec(select(Quest).where(Quest.status == "complete"))}
        assert "Dragon's Treasure" in done and done.isdisjoint(
            {"Investigate the boulder", "Find the dragon's egg"}
        )


def test_robbed_first_and_slain_later(engine) -> None:
    """The wyrm comes for its gold and falls: the rest of the hoard is still in the nest."""
    with Session(engine) as session:
        cid, hero = _cliffs(session)
        _scene(session, cid, FILL, "You fill your bags without a sound.", place="Cliffs")
        some = _gold(session, hero)
        encounter = start_encounter(session, cid, ("adult_dragon",), ("The red wyrm",))
        for foe in session.exec(select(Combatant).where(Combatant.side == "enemy")):
            foe.current_hp, foe.defeated = 0, True
            session.add(foe)
        events: list[str] = []
        _finish_victory(session, encounter, events)
        session.commit()
        assert "The rest of its hoard is nobody's now (Cliffs)." in events
        for day in range(2, 9):
            set_clock(session, cid, day, 0)
        session.commit()
        said = " ".join(turn.content for turn in session.exec(select(Turn)))
        assert "Wings over the roofs" not in said
        for number in range(5):
            _scene(session, cid, f"I walk on, {number}.", "The sea, the wind.", place="Cliffs")
        _scene(
            session, cid, "I climb down and take everything.", "It takes all day.", place="Cliffs"
        )
        assert _gold(session, hero) > some * 2

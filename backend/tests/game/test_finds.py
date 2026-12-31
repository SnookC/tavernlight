"""Treasure that lies there for the taking: a chamber full of chests once left a bag empty."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.coins import _coin
from dndllm26.game.finds import (
    _meant,
    contents,
    find_line,
    lies_here,
    named,
    open_find,
    opens,
    take,
)
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.treasury import identify
from dndllm26.game.types import WorldUpdate
from tests.game.test_crafting import _hero, _pack

CHAMBER = (
    "The tunnel widens into a hidden chamber full of cobwebs and chests, and something glitters in the "
    "lantern's light."
)
OPENED = (
    "You open the chests one by one. The first holds ancient coins and jewels, the second rare artifacts, "
    "a finely crafted amulet among them. Ral watches in amazement."
)


def _scene(
    session: Session, cid: int, move: str, told: str, place="Hidden cache tunnel", **changes
):
    ready = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)
    update = WorldUpdate(location=place, objective="", summary="", choices=("Go.",), said=move,
                         **changes)  # fmt: skip
    persist_narrative(session, request_id=ready.request_id, world_update=update, dm_text=told)
    session.commit()
    return ready


def _in_the_chamber(session: Session, level: int = 20, told: str = CHAMBER):
    cid, hero = _hero(session, level=level)
    hero.inventory_json = json.dumps(["rapier", "10 gp"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "Hidden cache tunnel"
    session.add(Turn(campaign_id=cid, speaker="DM", content=told))
    session.commit()
    return cid, hero


@pytest.mark.parametrize(
    ("move", "yes"),
    [
        ("I open the chests one by one, very carefully, and see what is worth the most.", True),
        ("I pry the coffer open with my dagger.", True),
        ("I take everything out of the strongbox.", True),
        ("I look at the chest from a distance. Is it trapped?", False),
        ("I put the gold in my own chest.", False),
        ('"Who hides a treasure here?" I ask him.', False),
        ("I walk on down the tunnel.", False),
        ("I look at the book from a distance and count: one book, one chest, one house.", False),
        ("I do not touch the book, the chest or anything else.", False),
        ("I count the chests.", False),
        ("I look into the chest.", True),
        ("I examine what is inside the chest.", True),
    ],
)
def test_what_opens_a_chest(move: str, yes: bool) -> None:
    assert opens(move) is yes


@pytest.mark.parametrize("level", [1, 5, 11, 17])
def test_a_chest_holds_what_the_level_is_worth(level: int) -> None:
    for seed in range(60):
        found = contents(level, [], random.Random(seed), small=False)
        assert _coin(found[0])[0] == "gp" and len(found) == len(set(found))
        for item in found[1:]:
            assert item == "gemstones" or item.startswith("scroll of") or identify(item), item
        assert len(contents(level, [], random.Random(seed), small=True)) == 1


def test_a_chest_is_opened_told_shown_and_taken(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session)
        inside = lies_here(session, cid)
        move = "I open the chests one by one, very carefully, and see what is worth the most."
        ready = _scene(session, cid, move, OPENED, items_gained=("ancient coins", "crafted amulet"))
        told = build_dm_prompt(ready.context, move, [])[1]
        assert "this is in it, exactly" in told and named(inside, 20) in told
        assert _pack(session, hero) == ["rapier", "10 gp"]  # seen, not taken
        assert open_find(session, cid) == inside
        card = campaign_detail(session, cid, turn_limit=10)["find"]
        assert [one["item"] for one in card["items"]] == inside
        said = [turn.content for turn in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any(line.startswith("Here for the taking") for line in said)

        move = (
            "I give Ral a handful of the coins, because a deal is a deal, and put all the rest in my bag: the "
            "coins, the jewels, the amulet, the gemstones and every scroll."
        )
        ready = _scene(session, cid, move, "Ral's eyes light up as you hand him the coins.",
                       items_gained=("ancient coins", "amulet"), items_lost=("500 gp",))  # fmt: skip
        assert "It is in the pack now" in build_dm_prompt(ready.context, move, [])[1]
        pack = _pack(session, hero)
        gold = _coin(inside[0])[1]
        assert f"{gold + 10} gp" in pack and all(item in pack for item in inside[1:])
        assert (
            open_find(session, cid) == []
            and campaign_detail(session, cid, turn_limit=10)["find"] is None
        )
        assert lies_here(session, cid) == []  # and the chests are empty


def test_opened_and_emptied_in_one_breath(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session, level=5)
        inside = lies_here(session, cid)
        _scene(session, cid, "I open the chest and stuff everything in my bag.", OPENED)
        assert all(item in _pack(session, hero) for item in inside[1:])
        assert open_find(session, cid) == []


def test_the_card_takes_one_thing_or_all(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session, level=5)
        _scene(session, cid, "I open the chest.", OPENED)
        inside = open_find(session, cid)
        take(session, cid, [inside[0]])
        assert open_find(session, cid) == inside[1:]
        if inside[1:]:
            take(session, cid)
        with pytest.raises(ConflictError, match="nothing left"):
            take(session, cid)


def test_a_chest_is_no_mint(engine) -> None:
    with Session(engine) as session:
        cid, _who = _in_the_chamber(session, level=5)
        _scene(session, cid, "I open the chest and take everything.", OPENED)
        _scene(session, cid, "I walk on.", CHAMBER, place="The deeper cave")
        assert len(lies_here(session, cid)) == 1  # another so soon holds what a pocket would


def test_a_strongbox_in_town_is_somebodys(engine) -> None:
    with Session(engine) as session:
        cid, _who = _in_the_chamber(session, told="The goldsmith leans on a strongbox and smiles.")
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Market square"
        session.commit()
        assert lies_here(session, cid) == []


def test_what_a_move_takes() -> None:
    here = ["24000 gp", "gemstones", "amulet of health", "scroll of fireball"]
    assert _meant("I take it all.", here) == here
    assert _meant("I take the coins.", here) == ["24000 gp"]
    assert _meant("I put the amulet round my neck.", here) == ["amulet of health"]
    assert _meant("I take the jewels and the scroll.", here) == ["gemstones", "scroll of fireball"]
    assert _meant("I sit down.", here) == []


def test_a_lid_that_stays_shut_shows_nothing() -> None:
    move = "I pry the coffer open."
    assert "exactly" in find_line(move, "80 gp", "")
    assert find_line(move, "80 gp", "", failed=True) == ""
    assert find_line("I walk on.", "80 gp", "") == ""


def test_what_the_story_pockets_by_itself_is_what_lies_here(engine) -> None:
    """A bandit fell, and "you gather the treasure": sixty-six thousand came from nowhere, and the
    seventy-four in the chest were still there."""
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session)
        _scene(session, cid, "I open the chest.", OPENED)
        inside = open_find(session, cid)
        told = "The bandit falls. You gather the treasure and slip the lid back into place, with your newfound wealth."
        _scene(
            session, cid, "I look around for more bandits.", told, items_gained=("gold", "10 sp")
        )
        pack = _pack(session, hero)
        assert f"{_coin(inside[0])[1] + 10} gp" in pack and "10 sp" in pack
        assert all(item in pack for item in inside[1:]) and open_find(session, cid) == []


def test_somebody_elses_coins_are_not_the_chests(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session)
        _scene(session, cid, "I open the chest.", OPENED)
        inside = open_find(session, cid)
        told = "Ral pays you the 25 gold pieces he owed you."
        _scene(session, cid, "I ask Ral for the money he owes me.", told, items_gained=("25 gp",))
        assert "35 gp" in _pack(session, hero) and open_find(session, cid) == inside


def test_a_disarmed_trap_stays_disarmed() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import _made_safe
    from dndllm26.game.schemas import RollDecisionOutput
    from dndllm26.game.types import TurnSnapshot

    said = "With my thieves' tools I block the pressure plate and cut the tripwire, slowly."
    won = "Dexterity (Sleight of Hand): 1d20+11 -> [9] +11 = 20 vs DC 15: success"
    lid = "The coast is clear. I open the chests one after the other and look at everything inside."
    check = RollDecisionOutput(
        requires_roll=True, ability="Dexterity", skill="Sleight of Hand", dc=15
    )

    def after(*turns: tuple[str, str]) -> SimpleNamespace:
        return SimpleNamespace(turns=tuple(TurnSnapshot(who, what) for who, what in turns))

    safe = after(
        ("Player", said),
        ("Roll", won),
        ("DM", "The wire falls."),
        ("Player", "I eat an apple."),
        ("DM", "A gull."),
    )
    assert _made_safe(check, lid, safe)  # type: ignore[arg-type]
    assert not _made_safe(check, "I pick the lock of the harbor office.", safe)  # type: ignore[arg-type]
    lost = after(("Player", said), ("Roll", won.replace("success", "failure")), ("DM", "Click."))
    assert not _made_safe(check, lid, lost) and not _made_safe(check, lid, after(("Player", lid)))  # type: ignore[arg-type]


def test_loading_salt_takes_nothing_from_the_chest(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session)
        _scene(session, cid, "I open the chest.", OPENED)
        inside = open_find(session, cid)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "The Spice Exchange"
        session.add(state)
        session.commit()
        for number, move in enumerate(
            (
                "Tam Weir gets 1,600 gold: load salt on my barges again.",
                "I put thirty gold in the poor box.",
            )
        ):
            _scene(session, cid, move, "Very well.", place="The Spice Exchange")
            assert open_find(session, cid) == inside, number
        _scene(session, cid, "I go back and take everything from the chest.", "It's still there.")
        assert open_find(session, cid) == [] and inside[1] in _pack(session, hero)


def test_the_part_of_a_move_that_takes_something() -> None:
    from dndllm26.game.finds import _taking

    assert (
        _taking("I put the gold in my bag. And the gems. Then we leave.")
        == "I put the gold in my bag. And the gems. Then we leave."
    )
    assert "1,600" not in _taking("Tam Weir gets 1,600 gold: load salt on my barges again.")


def test_an_older_chest_waits_where_it_was_left(engine) -> None:
    """Cora left 74,000 gp on a wreck, found 2,000 elsewhere, and came back to a chest full of nothing."""
    with Session(engine) as session:
        cid, hero = _in_the_chamber(session)
        _scene(session, cid, "I open the first chest.", OPENED)
        left = open_find(session, cid)
        take(session, cid, left[1:]) if left[1:] else None
        coins = left[0]
        _scene(session, cid, "I walk to the old mill.", "The mill is a ruin. In the cellar stands a small chest, "
               "hidden and forgotten.", place="Old mill")  # fmt: skip
        _scene(session, cid, "I open the small chest.", "It creaks open.", place="Old mill")
        few = open_find(session, cid)
        assert few and few != [coins]
        take(session, cid)
        assert open_find(session, cid) == []
        for number in range(8):
            _scene(session, cid, f"I wait, {number}.", "Nothing happens.", place="Old mill")
        _scene(session, cid, "I walk back to the tunnel.", "The chests stand as you left them.")
        assert open_find(session, cid) == [coins]
        ready = _scene(
            session,
            cid,
            "I open the chest and load all the gold that is left into my cart.",
            "You do.",
        )
        assert ready.request_id and open_find(session, cid) == []
        session.refresh(hero)
        assert [_coin(one) for one in _pack(session, hero) if _coin(one)][0][1] > _coin(coins)[1]


def test_an_open_chest_and_a_boat_at_the_docks_need_no_dice() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import _in_plain_sight, _lid_is_up
    from dndllm26.game.schemas import RollDecisionOutput
    from dndllm26.game.types import TurnSnapshot

    check = RollDecisionOutput(
        requires_roll=True, ability="Intelligence", skill="Investigation", dc=15
    )

    def at(here: str = "", *turns: tuple[str, str], trouble: str = "") -> SimpleNamespace:
        return SimpleNamespace(
            world=SimpleNamespace(find_here=here, trouble=trouble),
            turns=tuple(TurnSnapshot(who, what) for who, what in turns),
        )

    lid = "I open the chest and load all the silver that is left into the boat."
    assert _lid_is_up(check, lid, at("74,000 gp"))  # type: ignore[arg-type]
    assert _lid_is_up(check, lid, at("", ("System", "Cora takes 74,000 gp."), ("Player", lid)))  # type: ignore[arg-type]
    assert not _lid_is_up(check, lid, at())  # type: ignore[arg-type]
    boat = "I walk to the docks and look for a boat to the wreck, where the rest of the silver is."
    assert _in_plain_sight(check, boat, at())  # type: ignore[arg-type]
    assert _in_plain_sight(check, "I look around for a room for the night.", at())  # type: ignore[arg-type]
    for other in (
        "I look for a hidden boat under the pier.",
        "I look for the secret door to the shop.",
        "I search the room for clues.",
        "I sneak along the docks and look for a boat to steal.",
    ):
        assert not _in_plain_sight(check, other, at()), other  # type: ignore[arg-type]

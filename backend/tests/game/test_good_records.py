"""What changed hands, who answered, where the hero went: more of what Cora ran into."""

from __future__ import annotations

import asyncio

import pytest
from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prices import price_guide
from dndllm26.game.prompts import (
    build_dm_prompt,
    build_roll_resolution_prompt,
    build_world_update_messages,
)
from dndllm26.game.rules import decide_roll
from dndllm26.game.schemas import RollDecisionOutput, WorldUpdateOutput
from dndllm26.game.traders import moves_on
from dndllm26.game.types import DiceRollSnapshot, PendingRollSnapshot
from dndllm26.game.world import analyse_world_update
from dndllm26.llm.client import strict_schema
from tests.game.party import make_party
from tests.game.test_first_evening import Model


def _context(engine):
    with Session(engine) as session:
        return build_campaign_context(session, make_party(session, companions=0), turn_limit=5)


def _reply(**more) -> WorldUpdateOutput:
    return WorldUpdateOutput(location="Boutique", objective="o", summary="s",
                             choices=["Ask Lila.", "Look around."], **more)  # fmt: skip


def _update(engine, told: str, action: str = "I look around", *, failed: bool = False, **more):
    context, model = _context(engine), Model(_reply(**more))
    update = asyncio.run(analyse_world_update(
        model, told, context.world, action=action, party=context.characters, failed=failed))  # fmt: skip
    return update, model


# --- What changed hands ---------------------------------------------------------------------------


def test_a_purchase_moves_money_and_goods(engine) -> None:
    update, _ = _update(engine, "Elara hands you the boxes.", hero_got=["2 boxes of beads"],
                        hero_gave=["4 gold pieces", "healing potion"])  # fmt: skip
    assert update.items_gained == ("2 boxes of beads",)
    assert update.items_lost == ("4 gold pieces", "healing potion")


def test_what_goes_both_ways_goes_nowhere(engine) -> None:
    ring = ["silver ring"]
    update, _ = _update(engine, "She lets you hold it.", hero_got=ring, hero_gave=ring)
    assert not update.items_gained and not update.items_lost


def test_suggestions_start_with_a_capital(engine) -> None:
    context = _context(engine)
    reply = _reply().model_copy(update={"choices": ["climb back up the ladder", "Open the jar"]})
    update = asyncio.run(analyse_world_update(Model(reply), "A jar rattles.", context.world))
    assert update.choices == ("Climb back up the ladder", "Open the jar")


def test_the_model_must_say_what_changed_hands(engine) -> None:
    schema = strict_schema(WorldUpdateOutput.model_json_schema(), ("items_gained", "items_lost"))
    assert {"hero_got", "hero_gave"} <= set(schema["required"]) and "$defs" not in schema
    assert "items_gained" not in schema["properties"]
    _, model = _update(engine, "Nothing much.")
    assert {"items_gained", "items_lost"} <= set(model.left_out)


# --- Only what can matter is asked ----------------------------------------------------------------


@pytest.mark.parametrize(("told", "asked", "not_asked"), [
    ("Lila smiles and names her price.", (), ("harm", "healing", "companion_joined", "time_of_day")),
    ("You slip and fall hard on the stones.", ("harm",), ("healing", "companion_joined")),
    ("The potion mends the cut.", ("healing",), ("companion_joined",)),
    ("Night falls over the harbor.", ("time_of_day",), ("companion_joined",)),
    ("Mara shoulders her pack. She will travel with you.", ("companion_joined",), ("healing",)),
    ("The guild turns its back on you.", ("faction_standing",), ("healing",)),
])  # fmt: skip
def test_the_questions_follow_the_scene(engine, told, asked, not_asked) -> None:
    _, model = _update(engine, told)
    for field in asked:
        assert field not in model.left_out and f"\n{field}:" in model.user, field
    for field in not_asked:
        assert field in model.left_out and f"\n{field}:" not in model.user, field


def test_a_failed_roll_isnt_asked_about_inspiration(engine) -> None:
    assert "inspiration_awarded" in _update(engine, "She laughs.", failed=True)[1].left_out
    assert "inspiration_awarded" not in _update(engine, "She laughs.")[1].left_out


def test_every_question_has_its_answer_explained(engine) -> None:
    """Whatever the schema asks for, the prompt says how to fill in, in the same order."""
    _, user = build_world_update_messages("Story.", _context(engine).world)
    at = -1
    for field in WorldUpdateOutput.model_fields:
        if field in {"items_gained", "items_lost", "adventure_part", "on_plot"}:
            continue
        found = user.find(f"{field}:")
        assert found > at, field
        at = found


def test_a_day_of_honest_work_in_the_market(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Turn, WorldState
    from dndllm26.game.campaigns import campaign_detail
    from dndllm26.game.downtime import spend_downtime
    from tests.game.test_inventory_tracking import _ready_party

    def scene(place: str, told: str) -> dict:
        state.current_location = place
        session.add_all([state, Turn(campaign_id=cid, speaker="DM", content=told)])
        session.commit()
        return campaign_detail(session, cid, turn_limit=5)

    with Session(engine) as session:
        cid = _ready_party(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        shown = scene("Grand Market", "Merchants hawk their wares.")
        assert shown["can_downtime"] and not shown["safe_place"]
        assert "earned" in str(spend_downtime(session, cid, "work", 2)["note"])
        assert not scene("Deep Forest", "You walk into the forest.")["can_downtime"]
        assert scene("Lila's Boutique", "Lila looks up.")["safe_place"]


def test_ideas_come_from_what_is_there_not_from_talk() -> None:
    from dndllm26.game.text import scene_ideas

    assert scene_ideas('"I keep my goods safe behind that door," she says.') == []


# --- The storyteller ------------------------------------------------------------------------------


def test_going_somewhere_opens_the_scene_there(engine) -> None:
    context = _context(engine)
    there = "The move goes somewhere else"
    told = build_dm_prompt(context, "I go back to the stone formation with a torch", [])[1]
    assert there in told
    assert there not in build_dm_prompt(context, "I go talk to the button lady", [])[1]
    assert moves_on("I walk to the harbor") and not moves_on("I walk over to her stall")


def test_when_nothing_comes_of_it_something_gives(engine) -> None:
    from dndllm26.game.campaigns import add_event

    with Session(engine) as session:
        cid = make_party(session, companions=0)

        def scenes(*places: str) -> int:
            for place in places:
                add_event(session, cid, "choices_updated", {"location": place, "choices": []})
            session.flush()
            return build_campaign_context(session, cid, turn_limit=5).world.stalled

        assert scenes("Grand Bazaar", "Grand Bazaar") == 2
        assert scenes("Grand Bazaar") == 3
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I wait", [])[1]
        assert "Now something gives" in told
        assert scenes("Harbor") == 1
        assert scenes("Harbor", "Harbor", "Harbor") == 4
        add_event(session, cid, "inventory_changed", {"gained": ["5 gp"]})
        assert scenes("Harbor") == 1
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I wait", [])[1]
        assert "Now something gives" not in told


def test_questions_get_answers(engine) -> None:
    context = _context(engine)
    told = build_dm_prompt(context, "I smile. What do people here want? Is it far?", [])[1]
    assert 'The player asks: "What do people here want? Is it far?"' in told
    assert "The player asks" not in build_dm_prompt(context, "I smile.", [])[1]
    pending = PendingRollSnapshot(1, 1, 1, "I bow. Who rules here?", "1d20", "Charisma",
                                  "Persuasion", 10, "r", "", "resolved")  # fmt: skip
    roll = DiceRollSnapshot(1, 1, "1d20", (12,), 0, 12, 10, "success", "r")
    assert '"Who rules here?"' in build_roll_resolution_prompt(context, pending, roll, [])[1]


def test_a_blow_in_a_fight_lands_once(engine) -> None:
    """Grin's last blow took Cora to 0, and then the story's helper dealt it again."""
    context = _context(engine)
    model = Model(_reply(harm=["Cora: 7 - Grin's attack"], conditions_gained=["Cora: prone"]))
    told = "Grin hits you for 7 damage. You fall."
    update = asyncio.run(analyse_world_update(model, told, context.world, party=context.characters,
                                              authoritative_events=("Grin hits you for 7 damage.",)))  # fmt: skip
    assert update.harm == () and update.conditions_gained == ()
    assert "harm" in model.left_out and "\nharm:" not in model.user
    assert asyncio.run(analyse_world_update(model, told, context.world)).harm


def test_when_the_fight_is_over_nobody_hits_any_more(engine) -> None:
    context = _context(engine)
    pending = PendingRollSnapshot(
        1, 1, 1, "flee", "1d20", "Combat", "Flee", 10, "r", "", "resolved"
    )
    roll = DiceRollSnapshot(1, 1, "1d20", (7,), 0, 7, 10, "failure", "r")

    def told(fight: str) -> str:
        return build_roll_resolution_prompt(
            context, pending, roll, [], ("You fall.",), fight=fight
        )[1]

    assert "nobody attacks any more" in told("defeat") and "got away" in told("fled")
    assert "The fight is over" not in told("active")


# --- The referee ----------------------------------------------------------------------------------


def _roll(engine, action: str, skill: str = "Persuasion") -> bool:
    wanted = RollDecisionOutput(requires_roll=True, ability="Charisma", skill=skill, dc=15)
    return asyncio.run(decide_roll(Model(wanted), _context(engine), action)).requires_roll


def test_just_asking_takes_no_roll(engine) -> None:
    assert not _roll(
        engine, "I want to buy a shop of my own! where can I buy one and how much is it?"
    )
    assert not _roll(engine, "I count my gold, then ask Kael what's the cheapest thing he has")
    assert not _roll(engine, "I ask the old man about the stones")
    assert not _roll(engine, "who are you?", skill="Insight")
    key = (
        '"Somebody hides things in your warehouse, Mister Ashlock. Who has a key, apart from you?"'
    )
    assert not _roll(engine, key) and not _roll(engine, key, skill="Intimidation")
    # Wanting something out of somebody still does.
    assert _roll(engine, "can you give me a better price?")
    assert _roll(engine, "I lie to her: is that your brother in jail?", skill="Deception")
    assert not _roll(engine, "I bring the money back to Lila and show her I am honest")
    assert not _roll(engine, "I thank the old man and give him my bread")
    assert _roll(engine, "I shout FRESH HERBS! and sell as many bundles as I can")
    assert _roll(engine, "I ask Lila if I can come to her next party")
    assert _roll(engine, "I offer to work with him, he digs and I sell")
    assert _roll(engine, "I convince the guard to let me in, ok?")
    assert _roll(engine, "what do I hear behind the door?", skill="Perception")


def test_an_old_miner_isnt_a_hardened_thug() -> None:
    from dndllm26.game.combat import _enemy_template
    from dndllm26.game.prompts import _enemy_guide

    assert _enemy_template("Grin, a grizzled old miner") == "commoner"
    assert _enemy_template("the merchant's guard") == "guard"
    assert "commoner (ordinary people" in _enemy_guide("", 1)


# --- What a place of your own costs ---------------------------------------------------------------


def test_a_shop_isnt_a_hundred_gold() -> None:
    told = price_guide("I want to buy a shop of my own, how much does it cost?")
    assert "5,000 gp" in told and "keep" in told.casefold()
    assert "keep: 50,000" not in price_guide("I buy a rope").casefold()
    assert "10,000 gp" in price_guide("how much for a sailing ship?")


@pytest.mark.parametrize(("move", "plain"), [
    ("I ask Lila what people here like to buy", True),
    ("Hello! Who are you and what do you sell?", True),
    ("I walk back to the harbor", True),
    ("I go home to Thistledown Hall.", True),
    ("I sneak back to the harbor", False),
    ("I walk to the bridge and attack the toll keeper", False),
    ("I ask her to give me a better price, ok?", False),
    ("I head into the dark tunnel", False),
    ("I tell him I'm the king", False),
    ("What do I hear behind the door?", False),
    ("I look around", False),
])  # fmt: skip
def test_what_needs_no_referee(engine, move, plain) -> None:
    """The model isn't asked about a plain question or a walk, which saves seconds."""

    class Count(Model):
        asked = 0

        async def chat_structured(self, *args, **more):
            self.asked += 1
            return await super().chat_structured(*args, **more)

    model = Count(RollDecisionOutput(requires_roll=False))
    decision = asyncio.run(decide_roll(model, _context(engine), move))
    assert model.asked == (0 if plain else 1) and not decision.requires_roll


def test_a_skill_brings_its_own_ability() -> None:
    from dndllm26.game.schemas import normalise_roll_decision

    def ability(name: str, skill: str) -> str:
        wanted = RollDecisionOutput(requires_roll=True, ability=name, skill=skill)
        return normalise_roll_decision(wanted, action="I look").ability

    assert ability("Dexterity", "Perception") == "Wisdom"
    assert ability("Strength", "Intimidation") == "Strength"
    assert ability("Dexterity", "Saving Throw") == "Dexterity"


def test_a_payment_written_down_twice_is_one_payment(engine) -> None:
    told = 'She counts 140 gold pieces onto the counter, slowly. "Tell it that it may go."'
    update, _ = _update(engine, told, "I tell her about the fire.",
                        hero_got=["140 gp"], hero_gave=["140 gp"])  # fmt: skip
    assert update.items_gained == ("140 gp",) and update.items_lost == ()
    update, _ = _update(engine, "He pockets the gold.", "I pay him 20 gold.",
                        hero_got=["20 gp"], hero_gave=["20 gp"])  # fmt: skip
    assert update.items_gained == () and update.items_lost == ("20 gp",)

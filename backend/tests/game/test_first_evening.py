"""What a beginner ran into on a real model, one evening: the money that never left the purse, the
place that never changed, the million gold pieces, and a GM who decided things for the hero."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, PendingRoll, Turn, WorldState
from dndllm26.game.coins import count_coins, purse_for
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.rules import decide_roll
from dndllm26.game.schemas import RollDecisionOutput, WorldUpdateOutput
from dndllm26.game.text import leave_to_player
from dndllm26.game.traders import shop_here
from dndllm26.game.types import WorldUpdate
from dndllm26.game.world import analyse_world_update
from dndllm26.llm.client import strict_schema
from tests.game.party import make_party
from tests.game.test_inventory_tracking import _ready_party


class Show:
    """Dice that always show the same face."""

    def __init__(self, face: int) -> None:
        self.face = face

    def randint(self, _low: int, high: int) -> int:
        return min(high, self.face)


class Model:
    """Answers with what it's given, and keeps what it was asked."""

    utility_model = "test"

    def __init__(self, reply) -> None:
        self.reply, self.left_out, self.user = reply, (), ""

    async def chat_structured(self, _system, user, _schema, *, leave_out=(), **_more):
        self.left_out, self.user = tuple(leave_out), user
        return self.reply


# --- Every field is asked for ---------------------------------------------------------------------


def test_the_model_must_answer_every_field() -> None:
    """Fields that could be left out were: "Harbor", said the model, and never that they'd moved."""
    schema = strict_schema(WorldUpdateOutput.model_json_schema(), ("spells_cast",))
    assert set(schema["required"]) == set(schema["properties"])
    assert "spells_cast" not in schema["properties"] and "items_lost" in schema["required"]
    order = list(schema["properties"])
    assert order.index("location_changed") == order.index("location") + 1
    assert order.index("objective_changed") == order.index("objective") + 1
    calm, risky = strict_schema(RollDecisionOutput.model_json_schema())["anyOf"]
    order = list(risky["properties"])
    assert order.index("claims_too_much") < order.index("at_stake") < order.index("requires_roll")
    assert "Deception" in risky["properties"]["skill"]["enum"]
    assert None not in risky["properties"]["skill"].values()  # the model's grammar can't read it
    # Without a roll nobody waits for its details; a fight can start either way.
    assert not {"skill", "dc", "reason"} & set(calm["properties"])
    assert calm["properties"]["requires_roll"]["enum"] == [False]
    assert risky["properties"]["requires_roll"]["enum"] == [True]
    assert "encounter_enemies" in calm["required"] and "encounter_enemies" in risky["required"]


def test_it_isnt_asked_what_cant_matter(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        context = build_campaign_context(session, cid, turn_limit=5)
    reply = WorldUpdateOutput(location="Harbor", location_changed=True, objective="o", summary="s",
                              choices=["Ask the old sailor.", "Look at the ships."])  # fmt: skip
    model = Model(reply)
    update = asyncio.run(analyse_world_update(
        model, "You reach the harbor.", context.world, party=context.characters))  # fmt: skip
    assert update.location == "Harbor"
    assert {"adventure_part", "companion_left"} <= set(model.left_out)


# --- The referee ----------------------------------------------------------------------------------


def _decide(engine, action: str, **reply) -> RollDecisionOutput:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        context = build_campaign_context(session, cid, turn_limit=5)
    return asyncio.run(decide_roll(Model(RollDecisionOutput(**reply)), context, action))


def test_saying_so_doesnt_make_it_so(engine) -> None:
    found = _decide(engine, "I find a chest with a million gold pieces and take it all",
                    requires_roll=True, claims_too_much=True, ability="Wisdom", dc=15)  # fmt: skip
    assert not found.requires_roll and found.claims_too_much


@pytest.mark.parametrize("claim", [
    "I look on the ground and find a chest with a million gold pieces in it and I take it all",
    "there's a bag with 5000 gold under the bed. I grab it",
    "I win the lottery and get ten thousand gold",
])  # fmt: skip
def test_wild_claims_are_caught_whatever_the_model_says(engine, claim) -> None:
    found = _decide(engine, claim, requires_roll=True, ability="Wisdom", dc=15)
    assert found.claims_too_much and not found.requires_roll


def test_the_referee_is_asked_only_what_it_decides(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        context = build_campaign_context(session, cid, turn_limit=5)
    model = Model(RollDecisionOutput(requires_roll=False))
    asyncio.run(decide_roll(model, context, "I wave"))
    assert set(model.left_out) == {
        "narration",
        "formula",
        "action_summary",
        "lore_query",
        "repeat_of_failed",
        "encounter_enemies",
        "encounter_names",
    }


def test_a_bluff_isnt_a_claim(engine) -> None:
    bluff = "I say I work for the city guard and all treasure down here belongs to the city"
    found = _decide(engine, bluff, requires_roll=True, claims_too_much=True,
                    ability="Charisma", skill="Deception", dc=15)  # fmt: skip
    assert found.requires_roll and not found.claims_too_much


def test_asking_for_whats_owed_isnt_a_claim(engine) -> None:
    owed = "you took everything! our deal was one gold for every bundle. can I have my part please?"
    assert not _decide(engine, owed, requires_roll=False, claims_too_much=True).claims_too_much
    sword = "I find a magic sword under the bed"
    assert _decide(engine, sword, requires_roll=False, claims_too_much=True).claims_too_much


def test_ordinary_moves_arent_claims(engine) -> None:
    for move in ("I give the old sailor 5 gold", "I search the chest for gold",
                 "I ask for 100 gold for the job", "can I buy a horse for 50 gold?"):  # fmt: skip
        assert not _decide(engine, move, requires_roll=False).claims_too_much, move


def test_none_means_none(engine) -> None:
    found = _decide(engine, "I tell him these are magic buttons",
                    requires_roll=True, ability="Charisma", skill="Deception", dc=20)  # fmt: skip
    assert (found.ability, found.skill, found.dc) == ("Charisma", "Deception", 15)
    found = _decide(engine, "I heave", requires_roll=True, ability="Strength", skill="none")
    assert found.skill is None


def test_the_gm_is_told_about_a_claim(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        context = build_campaign_context(session, cid, turn_limit=5)
    told = build_dm_prompt(context, "I find a million gold", [], claim=True)[1]
    assert "takes for granted" in told
    assert "takes for granted" not in build_dm_prompt(context, "I look around", [])[1]


# --- The hero belongs to the player ---------------------------------------------------------------


def test_the_gm_doesnt_decide_for_the_hero() -> None:
    said = (
        "The noble waves you away. \"These are just common buttons,\" he says. Feeling the sting "
        "of rejection, you realize it won't be simple. You decide to try another approach."
    )  # fmt: skip
    kept = leave_to_player(said, "I sell him buttons")
    assert "You decide" not in kept and kept.endswith("it won't be simple.")
    said = (
        "The merchants shake their heads. One of them mentions the old sailors at the harbor. "
        "With this lead, you decide to head to the harbor to talk to the old sailors."
    )  # fmt: skip
    assert leave_to_player(said, "I ask around").endswith("at the harbor.")


def test_or_speak_for_them() -> None:
    said = (
        '"Excuse me, ma\'am," you say, trying to sound casual. "Any advice?" The button lady looks '
        'you up and down. "Ah, a newcomer with big dreams," she says. Rain drips from her awning.'
    )  # fmt: skip
    kept = leave_to_player(said, "I ask her how to get rich")
    assert "Excuse me" not in kept and '"Ah, a newcomer with big dreams," she says.' in kept
    # Their own words may stand.
    said = '"Hand it over," you say. The thug laughs. He takes one step back.'
    assert leave_to_player(said, 'I say "Hand it over"') == said


def test_nor_agree_for_them() -> None:
    said = (
        'Lila folds her arms. "Five gold pieces for a room and dinner," she says. You nod, relieved to '
        "have a place to rest. A stair creaks somewhere above."
    )  # fmt: skip
    assert "You nod" not in leave_to_player(said, "can I sleep here tonight?")
    assert "You nod" in leave_to_player(said, "I nod and follow her")
    assert "you agree" in leave_to_player('"So you agree," she says. She smiles at the coin.', "hm")


def test_nor_tell_the_move_back() -> None:
    said = (
        "Kael looks up from his ledger. You ask about the cheapest item he has. \"Buttons,\" he says. "
        "You realize you need to offer more. Rain drums on the awning."
    )  # fmt: skip
    assert leave_to_player(said, "I ask Kael what is cheap") == (
        'Kael looks up from his ledger. "Buttons," he says. Rain drums on the awning.'
    )
    kept = "You ask about the ring, and Kael's face closes like a door. He puts the tray away."
    assert leave_to_player(kept, "I ask about the ring") == kept


def test_people_may_call_the_hero_by_name() -> None:
    from dndllm26.game.prompts import (
        needs_rewriting, protagonist_identity_violations, safe_second_person_narration,
    )  # fmt: skip

    name = "Cora Thistledown"
    said = 'Lila looks up. "What happened to you, Cora?" she asks. "Cora Thistledown, robbed!"'
    assert protagonist_identity_violations(said, name) == ()
    assert safe_second_person_narration(said, name) == said
    mixed = 'Lila waves at Cora. "Come in, Cora!" she calls. Cora steps over the sill.'
    assert safe_second_person_narration(mixed, name) == (
        'Lila waves at you. "Come in, Cora!" she calls. You step over the sill.'
    )
    assert needs_rewriting("Cora wipes the mud off her boots.", name)
    assert not needs_rewriting('Cora stops. "She owes me," he growls.', name)


def test_a_scene_isnt_whittled_away() -> None:
    said = "You decide to wait."
    assert leave_to_player(said, "I wait") == said


def test_an_idea_not_yet_tried_beats_a_bland_one() -> None:
    from dndllm26.game.text import fresh_choices, scene_ideas

    old, again = "Ask the harbor master about ships.", "Ask the harbor master about the next ship."
    kept = fresh_choices([again, "Buy a barrel of salted fish."], [old], scene="Gulls wheel overhead.",
                         done=["I look at the ships"])  # fmt: skip
    assert kept == ["Buy a barrel of salted fish.", again]
    kept = fresh_choices([again], [old], scene="Gulls wheel overhead.", done=[old])
    assert again not in kept
    assert old not in fresh_choices([old], [old], scene="Gulls wheel overhead.", done=[])
    assert scene_ideas("Maren leans closer. She waits.")[0] == "Talk some more with Maren."


def test_the_place_changes_when_the_story_says_so() -> None:
    from dndllm26.game.world import _moved

    told = "You step into the harbor, where an old sailor mends his nets."
    there = WorldUpdateOutput(location="The Harbor", objective="o", summary="s", choices=[])
    assert _moved(there, "Grand Market", told)
    assert not _moved(there, "Harbor", told)
    talk = "The merchant points north. The old sailors at the harbor know more, he says."
    assert not _moved(there, "Grand Market", talk)


# --- Money ----------------------------------------------------------------------------------------


def test_coins_the_story_didnt_count_are_counted_by_the_game() -> None:
    dice = Show(3)
    chest = "Your hand brushes a small chest. You can feel the weight of gold coins within."
    assert count_coins(["100 gold pieces", "silver ring"], chest, 1, dice) == (
        ["120 gp", "silver ring"], "120 gp")  # fmt: skip
    purse = "You pocket the coins he dropped."
    assert count_coins(["50 gold pieces"], purse, 1, dice) == (["9 gp"], "9 gp")


def test_a_number_the_story_gave_stands_within_reason() -> None:
    told = "She counts fifteen gold pieces into your palm."
    assert count_coins(["15 gold pieces"], told, 1) == (["15 gold pieces"], "")
    assert count_coins(["5 gp"], "He slides 5 gp across.", 1) == (["5 gp"], "")
    wild = "The chest holds 1,000,000 gold pieces!"
    counted, said = count_coins(["1000000 gold pieces"], wild, 1, Show(3))
    assert counted == ["120 gp"] and said == "120 gp"


@pytest.mark.parametrize(("lost", "told", "said", "left"), [
    ("16 gp", "You hand him the coins, and he counts them.", "I give him his share", (["8 gp"], "8 gp")),
    ("16 gp", "He counts the coins and nods.", "I pay him", ([], "")),
    ("5 gold pieces", "She pockets the coins.", "I give her 5 gold", (["5 gold pieces"], "")),
    ("5 gold pieces", "That will be five gold pieces, and you pay.", "ok", (["5 gold pieces"], "")),
    ("16 gp", "He snatches your purse and runs.", "hey!", (["16 gp"], "")),
    ("16 gp", "The beggar weeps.", "I give him all my gold", (["16 gp"], "")),
    ("silver ring", "She takes the ring.", "here", (["silver ring"], "")),
])  # fmt: skip
def test_nobody_empties_the_purse_by_accident(lost, told, said, left) -> None:
    from dndllm26.game.coins import settle_payments

    assert settle_payments([lost], told, said, 1600 if lost == "16 gp" else 500) == left
    assert settle_payments([lost], told, said, 100_000) == ([lost], "")  # a price, not the purse


def test_richer_foes_carry_richer_purses() -> None:
    dice = Show(3)
    small, big = purse_for(1, dice, chest=False), purse_for(12, dice, chest=False)
    assert small < big and purse_for(1, dice, chest=True) > small


# --- Standing at the stall ------------------------------------------------------------------------


@pytest.mark.parametrize("move", [
    "I go talk to the button lady and ask her how I can get super rich in this city",
    "I go up to the merchant and say hello",
    "I walk over to her stall",
])  # fmt: skip
def test_talking_to_the_seller_doesnt_shut_the_shop(engine, move) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Grand Market"
        session.add(state)
        session.add(Turn(campaign_id=cid, speaker="DM", content="Merchants hawk their wares."))
        session.add(Turn(campaign_id=cid, speaker="Player", content=move))
        session.commit()
        assert shop_here(session, cid) is not None
        session.add(Turn(campaign_id=cid, speaker="Player", content="I leave and go to the harbor"))
        session.commit()
        assert shop_here(session, cid) is None


def test_a_check_goes_by_its_total_whatever_the_die_shows(engine) -> None:
    """2024 rules: a natural 20 or 1 decides attack rolls, not checks."""
    from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution

    def rolled(face: int, dc: int, skill: str, bonus: int, key: str) -> str:
        with Session(engine) as session:
            cid = _ready_party(session)
            asked = prepare_action(session, campaign_id=cid, idempotency_key=f"{key}-move",
                                   action="I try it", prompt_history_limit=10, stale_seconds=900)  # fmt: skip
            wanted = RollDecisionOutput(requires_roll=True, ability="Strength", skill=skill, dc=dc)
            pending = create_pending_roll(session, request_id=asked.request_id, decision=wanted)
            stored = session.get(PendingRoll, pending.id)
            stored.formula = f"1d20{bonus:+d}"
            session.add(stored)
            session.commit()
            done = prepare_roll_resolution(session, campaign_id=cid, pending_roll_id=pending.id,
                                           idempotency_key=f"{key}-roll", manual_rolls=[face])  # fmt: skip
            return done.dice_roll.outcome

    # So low that not even a fighter's Tactical Mind (+1d10) can save it.
    assert rolled(20, 25, "Athletics", -6, "check-20") == "failure"
    assert rolled(1, 5, "Athletics", 4, "check-01") == "success"


def test_no_inspiration_for_a_move_that_failed(engine) -> None:
    from dndllm26.game.play import earned_inspiration

    assert earned_inspiration("Cleverly avoided confrontation.", "failure") == ""
    assert earned_inspiration("Gave the coat away in the snow.", "success") != ""
    assert earned_inspiration("Gave the coat away in the snow.", None) != ""


def test_the_pack_follows_the_story(engine) -> None:
    from dndllm26.game.play import _apply_inventory

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        hero.inventory_json = json.dumps(["14 gp"])
        session.add(hero)
        session.commit()
        chest = "A small chest. You feel the weight of gold coins within."
        update = WorldUpdate(location="Tunnel", objective="o", summary="s", choices=(),
                             items_gained=("gold coins",), items_lost=("5 gold pieces",))  # fmt: skip
        _apply_inventory(session, cid, update, chest, dice=Show(3))
        session.flush()
        assert json.loads(hero.inventory_json) == ["129 gp"]
        said = session.exec(select(Turn).order_by(Turn.id.desc())).first()
        assert said.speaker == "System" and "120 gp" in said.content


STALL = (
    'Marlon nods appreciatively, his eyes scanning the bazaar. "I’ll pay you 5 gold pieces for a '
    'day’s watch," he says, extending a hand. Marlon gives you a scroll of cure wounds and a vial of '
    "antitoxin as a bonus for your help, then hurries off."
)


def test_a_promised_wage_changes_no_purse() -> None:
    from dndllm26.game.coins import settle_payments, without_promises

    assert without_promises(["5 gp", "scroll of cure wounds"], STALL) == ["scroll of cure wounds"]
    paid = '"I’ll give you 10 gold for it," he says, and counts the coins into your palm.'
    assert without_promises(["10 gp"], paid) == ["10 gp"]
    assert without_promises(["3 gp"], "You hand over 3 gold pieces for the lantern.") == ["3 gp"]
    # Seven silver can't pay five gold: that was a price.
    assert settle_payments(["5 gp"], "It costs 5 gold, he says.", "How much?", 70) == ([], "")
    assert settle_payments(["5 gp"], "The thief snatches your 5 gold.", "", 70)[0] == ["5 gp"]


def test_the_purse_is_whole_after_an_offer_of_work(engine) -> None:
    from dndllm26.game.play import _apply_inventory

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["7 sp"])
        session.add(hero)
        session.commit()
        update = WorldUpdate(location="Grand Bazaar", objective="", summary="", choices=(),
                             items_gained=("scroll of cure wounds",), items_lost=("5 gp",))  # fmt: skip
        _apply_inventory(session, cid, update, STALL)
        assert json.loads(hero.inventory_json) == ["7 sp", "scroll of cure wounds"]


def test_when_ideas_run_out_the_hero_s_errands_come_first() -> None:
    from dataclasses import replace

    from dndllm26.game.text import fresh_choices
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _errands

    world = replace(
        WorldSnapshot("Grand Bazaar", "", "", ()),
        jobs=("A Song for a Hard Man: Piet Oster, a retired mercenary, pays 10 gp when it's done. "
              "Where: a farm with a black fence. The secret: he ran.",),
        active_quests=("A Song for a Hard Man: They say I ran.", "Buy a Shop: Find a shop."),
    )  # fmt: skip
    ideas = _errands(world)
    assert ideas == [
        "Go to a farm with a black fence.",
        "Buy a Shop.",
        "Talk the job over with Piet Oster.",
    ]
    rain = "The rain drums on the stalls."
    assert fresh_choices([], [], scene=rain, errands=ideas) == ideas[:2]
    assert fresh_choices([], [ideas[0]], scene=rain, errands=ideas)[0] == ideas[1]


def test_the_same_idea_doesnt_come_back_every_time() -> None:
    from dndllm26.game.text import fresh_choices

    ideas = ["Investigate the boulder.", "Investigate the wreck.", "See what is wrong at the mill."]
    recent = ["See what is wrong at the mill.", "Investigate the wreck.", "Ask around for rumours nearby.",
              "Look for another way forward.", "Follow a hunch.", "Investigate the boulder."]  # fmt: skip
    again = fresh_choices([], recent, scene="The rain drums on the stalls.", errands=ideas)
    assert again[0] != "Investigate the boulder."


def test_ideas_know_where_the_hero_is_and_how_they_are() -> None:
    from dataclasses import replace

    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _errands

    annis = ("Wanted: Red Annis: Marta Quill, a town reeve, pays the hero 640 gp when she is gone. "
             "Where: the charcoal burners' camp. The secret: she is poor.")  # fmt: skip
    camp = replace(WorldSnapshot("Charcoal Burners' Camp", "", "", ()), jobs=(annis,))
    assert _errands(camp) == ["Look for Red Annis."]
    assert _errands(camp, hurt=True)[0] == "Get somewhere safe and rest."
    pie = ("Mirabel Finch", "A Tooth in the Pie", "Mirabel Finch, a master cook, pays 290 gp.")
    town = replace(
        camp,
        current_location="Grand Bazaar",
        work_on_offer=(pie,),
        trade_talk="Trade goods here (dear: salt 1 gp).",
    )
    evening = replace(town, clock="Day 3, evening", troubled=("The Fruit Stall",), trade_talk="")
    assert _errands(evening)[2:] == [
        "See what is wrong at The Fruit Stall.",
        "Find a bed for the night.",
        "Talk the job over with Marta Quill.",
    ]
    assert _errands(town) == [
        "Go to the charcoal burners' camp.",
        "Go and see Mirabel Finch about “A Tooth in the Pie”.",
        "Talk the job over with Marta Quill.",
        "Ask what is cheap and what is dear today.",
    ]
    here = replace(town, scene_summary="Mirabel Finch waves a pie at you.")
    assert "Ask Mirabel Finch about “A Tooth in the Pie”." in _errands(here)
    ship = replace(
        town,
        current_location="The Patient Margit",
        trade_talk="Trade goods at the Salt Market (dear: salt 1 gp).",
    )
    assert "Ask what is cheap and what is dear today." not in _errands(ship)


OFFER = (
    'Elara eyes your sealed bag with interest. "These are indeed rare," she says. "I’ll offer you 15 '
    'gold pieces for them. As for your vial of antitoxin, I’ll give you 40 gold pieces for it." A few '
    "potential buyers eye your herbs.\n\nElara: Offers 15 gold pieces for the herbs and 40 gold pieces "
    "for the vial of antitoxin."
)


def test_an_offer_is_not_a_sale(engine) -> None:
    from dndllm26.game.play import _apply_inventory

    told = leave_to_player(OFFER, "I want 20 gold for these.")
    assert "Elara: Offers" not in told and "40 gold pieces for it" in told
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["bag of herbs", "vial of antitoxin"])
        session.add(hero)
        session.commit()
        update = WorldUpdate(location="Apothecary", objective="", summary="", choices=(),
                             items_gained=("15 gp", "40 gp"), items_lost=("vial of antitoxin",))  # fmt: skip
        _apply_inventory(session, cid, update, told)
        assert json.loads(hero.inventory_json) == ["bag of herbs", "vial of antitoxin"]
        done = "Elara counts 40 gold pieces into your palm and puts the vial on her shelf."
        update = WorldUpdate(location="Apothecary", objective="", summary="", choices=(),
                             items_gained=("40 gp",), items_lost=("vial of antitoxin",))  # fmt: skip
        _apply_inventory(session, cid, update, done)
        assert json.loads(hero.inventory_json) == ["bag of herbs", "40 gp"]


def test_leaving_is_the_player_s_to_say() -> None:
    told = (
        "Inside, Jorin is stamping coins at a table. In a corner a pile of them gleams. Satisfied "
        "with your observations, you slip away unnoticed, leaving Jorin none the wiser."
    )
    peek = "I sneak around it quietly and peek through a window."
    assert leave_to_player(told, peek).endswith("a pile of them gleams.")
    assert leave_to_player(told, "I look inside, then sneak away.") == told


@pytest.mark.parametrize(
    ("told", "fight"),
    [
        ("Jorin glares at you, but he makes no move to attack.", False),
        ('"Attack me and you hang," says the guard to you.', False),
        ("The guard strikes Jorin with the butt of his spear.", False),
        ("The bandit draws a knife, ready to strike at you.", False),
        ("You hear of the attacks on the road.", False),
        ("The bandit lunges at you with a knife.", True),
        ("With a howl the wolf attacks you!", True),
        ("The thug swings at you, and the crowd scatters.", True),
    ],
)
def test_a_fight_starts_when_somebody_strikes_at_you(told, fight) -> None:
    from dndllm26.game.combat import assess_combat

    people = ("Jorin, a miller", "Sergeant Aldrin, a guard")
    assert assess_combat("I step aside.", told, known_npcs=people).starts is fight


def test_a_talk_is_not_held_for_the_player() -> None:
    told = (
        'Piet looks up. "What news do you bring?" he asks.\n\n"Jorin made the coins," you reply. '
        '"He’s been arrested."\n\nPiet’s eyes widen. "Meet me at the boutique tomorrow."\n\n'
        '"I’ll be there," you assure him, turning to leave. The bazaar buzzes as you make your way '
        "back to the alley, the sun beginning to set."
    )
    move = "I walk back to the bazaar and find Piet. Do you agree? What really happened?"
    kept = leave_to_player(told, move)
    assert "arrested" not in kept and "be there" not in kept and "back to the alley" not in kept
    assert kept.endswith('"Meet me at the boutique tomorrow."')
    haggle = (
        'The smith wipes his hands. "How much?" you ask. "Five gold," he says, and waits for it.'
    )
    assert "Five gold" in leave_to_player(haggle, "I look at the axe.")


def test_a_decision_is_the_player_s_even_when_the_move_has_a_to_in_it() -> None:
    told = (
        "A small creature scurries back into the darkness, quick and erratic. You decide to stay "
        "hidden and observe, waiting for it to come back."
    )
    kept = leave_to_player(told, "I sneak into the narrow passage to see what lives there.")
    assert kept.endswith("quick and erratic.")
    assert leave_to_player(told, "I decide what is best and wait.") == told


def test_the_first_shot_is_rolled_not_told() -> None:
    from dndllm26.game.prompts import before_the_first_blow, combat_transition_violations

    told = (
        "You raise your shortbow, aiming carefully at the darkened passage. As you release the "
        "arrow, it whizzes through the air, but the creature is already darting away. The arrow "
        "strikes the wall with a dull thud, and the creature vanishes into the deeper darkness."
    )
    assert combat_transition_violations(told)
    assert before_the_first_blow(told) == (
        "You raise your shortbow, aiming carefully at the darkened passage."
    )
    assert before_the_first_blow("The arrow strikes the wall. You curse.") == ""


def test_the_coins_you_pay_do_not_come_back() -> None:
    from dndllm26.game.coins import without_echo

    assert without_echo(["gold coins", "map"], ["5 gold pieces"]) == ["map"]
    assert without_echo(["3 sp"], ["1 gp"]) == ["3 sp"]  # change
    assert without_echo(["gold coins"], ["silver dagger"]) == ["gold coins"]  # a sale


def test_the_gm_does_not_carry_the_hero_out() -> None:
    told = (
        "You search the passage but find nothing of value. The silence is eerie, and you feel uneasy "
        "as you leave the passage and return to the wine cellar."
    )
    move = "I search the passage. Is there anything worth money down here?"
    assert leave_to_player(told, move) == "You search the passage but find nothing of value."


def test_where_to_go_next_is_the_player_s() -> None:
    told = (
        'Bertrand wraps the cloves. "Two boxes, as you asked." With your arms full, you head towards '
        "the eastern stalls, eager for more. The air is thick with spices."
    )
    move = "I go back to Bertrand and buy two boxes of cloves from him for 48 gold."
    kept = leave_to_player(told, move)
    assert "eastern stalls" not in kept and kept.endswith("The air is thick with spices.")
    assert leave_to_player(told, "I buy the cloves and explore the market.") == told
    assert leave_to_player(told, "I buy the cloves, then go to the eastern stalls.") == told
    walk = "You head to the harbor, where gulls cry. A sailor waves."
    assert leave_to_player(walk, "I go down to the docks.") == walk


@pytest.mark.parametrize(
    ("move", "ending", "stays"),
    [
        ('I find Marta Quill, the reeve. "I will take the job. Where do I start?"',
         "With that, you head towards the charcoal burners' camp, ready to face the outlaw.", False),
        ("I turn round and go back to the Grand Bazaar first to buy a new rapier.",
         "You leave the bazaar, the rapier in hand, ready to face the charcoal burners' camp.", False),
        ("I go to the camp.", "With that, you head towards the charcoal burners' camp.", True),
        ("I buy a rapier and leave.", "You leave the bazaar, the rapier in hand.", True),
    ],
)  # fmt: skip
def test_the_scene_ends_where_the_hero_went(move: str, ending: str, stays: bool) -> None:
    told = (
        "She looks you over from hat to boots. \"Start at the charcoal burners' camp on the outskirts "
        'of town," she says. "Keep a low profile, and mind the dogs."'
    )
    assert leave_to_player(f"{told} {ending}", move) == (f"{told} {ending}" if stays else told)


def test_foes_are_only_asked_about_when_it_could_come_to_blows(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_roll_decision_messages
    from dndllm26.game.rules import _COULD_COME_TO_BLOWS, _not_asked

    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session, companions=0), turn_limit=5)
    calm = "I hide behind the flour sacks, in case somebody comes for the silver."
    assert not _COULD_COME_TO_BLOWS.search(calm)
    for hot in ("I draw my sword.", "I attack the guard", "I throw my ale in his face"):
        assert _COULD_COME_TO_BLOWS.search(hot)
    _system, short = build_roll_decision_messages(context, calm, blows=False)
    _system, full = build_roll_decision_messages(context, calm)
    assert "encounter_enemies" in full and "encounter" not in short
    assert len(full) - len(short) > 1500
    assert "encounter_names" in _not_asked(context, blows=False)
    assert "encounter_names" not in _not_asked(context)


def test_after_a_fight_the_hero_stays_put() -> None:
    told = (
        "Grin sinks against the wall and mutters about an old well. The rain drums on the roof. You "
        "leave Grin behind, his breath growing shallow, and you hurry out of the mill."
    )
    assert leave_to_player(told, "sneak attack").endswith("The rain drums on the roof.")


@pytest.mark.parametrize(
    ("skill", "action", "dc"),
    [
        ("Persuasion", "I ask Harrow to come with me.", 15),
        ("Intimidation", "I threaten Jorin.", 15),
        ("Stealth", "I creep past the guard.", 15),
        ("Medicine", "I tie a cloth around Grin's wound so he doesn't die.", 10),
        ("Medicine", "I try to work out what poisoned the well.", 20),
        ("Sleight of Hand", "I wriggle out of the manacles.", 20),
        ("Sleight of Hand", "I pick the lock on the chest.", 15),
        ("Sleight of Hand", "I palm the coin.", 20),
        ("Athletics", "I climb the tower.", 20),
    ],
)
def test_the_rules_have_their_own_numbers(skill, action, dc) -> None:
    from dndllm26.game.rules import book_dc

    decision = RollDecisionOutput(requires_roll=True, ability="Wisdom", skill=skill, dc=20)
    assert book_dc(decision, action) == dc


def test_a_check_is_for_what_the_player_does(engine) -> None:
    sneaks = {"requires_roll": True, "ability": "Dexterity", "skill": "Stealth", "dc": 15}
    stone = "Rats! I hold my lantern high and look for a loose stone in the well wall."
    found = _decide(engine, stone, **sneaks)
    assert (found.ability, found.skill) == ("Intelligence", "Investigation")
    found = _decide(engine, "I listen at the grate.", **sneaks)
    assert (found.ability, found.skill) == ("Wisdom", "Perception")
    for move in ("I creep along the wall and look for a way in.", "I slip past the rats."):
        assert _decide(engine, move, **sneaks).skill == "Stealth"


def test_a_search_without_a_check_finds_something(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context

    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session, companions=0), turn_limit=5)
    move = "I search the walls again, very carefully, stone by stone."
    assert "they find something now" in build_dm_prompt(context, move, [])[1]
    assert "they find something now" not in build_dm_prompt(context, "I wave.", [])[1]
    failed = build_dm_prompt(context, move, [], outcome_events=("It fails.",))[1]
    assert "they find something now" not in failed


def test_a_reward_told_twice_is_paid_once(engine) -> None:
    from tests.game.test_offers import _scene

    with Session(engine) as session:
        cid = _ready_party(session)
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        hero.inventory_json = json.dumps(["85 gp"])
        session.add(hero)
        session.commit()
        chest = "Aldrin hands you a small chest with 50 gold pieces, the city's reward."
        _scene(session, cid, "one", "Is there a reward?", chest, items_gained=("50 gold pieces",))
        _scene(session, cid, "two", "Thank you! I walk back to the bazaar.",
               "He hands you the chest with 50 gold pieces, and you go.",
               items_gained=("50 gold pieces",))  # fmt: skip
        session.refresh(hero)
        assert "135 gp" in json.loads(hero.inventory_json)
        _scene(session, cid, "three", "I look around.", "The bazaar is busy.")
        _scene(session, cid, "four", "I sell him the map.", "He counts out 50 gold pieces.",
               items_gained=("50 gold pieces",))  # fmt: skip
        session.refresh(hero)
        assert "185 gp" in json.loads(hero.inventory_json)


def test_lines_from_the_last_scene_are_not_told_again() -> None:
    from dndllm26.game.text import without_echoes

    before = [
        'Marlon spots you and calls out, "Cora! Looking for a bargain?" His stall is brimming with '
        "goods, and he seems eager to make a deal."
    ]
    now = (
        "You make your way back to your Counting House and lock the goods away. Exhausted, you go to "
        "bed. “Cora! Looking for a bargain?” His stall is brimming with goods, and he seems eager to "
        "make a deal."
    )
    kept = without_echoes(now, before)
    assert kept.endswith("you go to bed.") and "bargain" not in kept
    assert without_echoes(now, []) == now
    assert without_echoes("He nods. The rain falls.", ["He nods. The rain falls."]) != ""


def test_a_long_story_leaves_room_for_the_answer() -> None:
    from dataclasses import replace

    from dndllm26.game.prompts import _context_block, _letters_for_turns
    from dndllm26.game.types import CampaignContext, TurnSnapshot, WorldSnapshot

    turns = tuple(
        TurnSnapshot("DM" if number % 2 else "Player", f"{number} " + "word " * 120, number)
        for number in range(1, 25)
    )
    world = WorldSnapshot("Grand Bazaar", "", "", ())
    small = CampaignContext(1, "Rich", "A city", "fun", (), turns, world, ())
    big = replace(small, world=replace(world, jobs=("A job: " + "secret " * 1300,)))
    assert len(_context_block(big)) < 19_200 + 1500
    kept = [_context_block(one).count(" word word word") for one in (small, big)]
    assert "24 word" in _context_block(big) and _context_block(small).count("DM: ") >= 2
    assert len(_context_block(small)) - len(_context_block(big)) < 9100 and kept[0] >= kept[1] > 0
    assert _letters_for_turns(5_000) == 9000 and _letters_for_turns(40_000) == 4500
    assert _letters_for_turns(12_000) == _letters_for_turns(12_600) == 6000


def test_somebody_with_a_job_in_the_scene_is_an_idea() -> None:
    from dataclasses import replace

    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _offered_here

    beast = (
        "Mirabel Finch",
        "Bigger Than a Horse",
        "Mirabel Finch, the head of a village, pays 1,900 gp.",
    )
    town = replace(WorldSnapshot("Grand Bazaar", "", "", ()), work_on_offer=(beast,))
    asks = 'Mirabel Finch crosses her arms. "It\'s bigger than a horse. Are you ready to take this on?"'
    assert _offered_here(town, asks) == ["Take Mirabel Finch's job."]
    assert _offered_here(town, "A cart rolls by.") == []


HIRES = (
    "I'm no ox. I hire six strong men from the harbor with ropes and two mules for 30 gold, put a log under the "
    "boulder as a lever, and count: one, two, three, pull!"
)


def test_hired_men_pull_and_are_paid(engine) -> None:
    from dndllm26.game.coins import hired_in_words
    from dndllm26.game.skills import feat_edge

    told = "The six strong men and the mules strain to pull the boulder, but it stays where it is."
    assert hired_in_words(HIRES, told, [], 10_000) == "30 gp"
    assert hired_in_words(HIRES, told, ["30 gp"], 10_000) == ""
    assert hired_in_words(HIRES, told, [], 100) == ""
    assert hired_in_words(HIRES, "The harbor is empty in this rain.", ["a rope"], 10_000) == ""
    assert hired_in_words("Could I hire six men for 30 gold?", told, [], 10_000) == ""
    hero = Character(
        campaign_id=1, name="Cora", character_class="Fighter", inventory_json='["crowbar"]'
    )
    assert feat_edge(hero, "Athletics", HIRES) == "Many hands"
    assert feat_edge(hero, "Athletics", "I force the door with my crowbar.") == "A crowbar"
    assert feat_edge(hero, "Athletics", "I climb the wall behind the two men.") is None
    assert feat_edge(hero, "Persuasion", HIRES) is None


@pytest.mark.parametrize(("move", "told", "where"), [
    ("I go home to my Counting House and go to bed.", "The night passed quietly at your Counting House.", "Counting House"),
    ("I go home and sleep.", "You wake at your Counting House, rested.", "Counting House"),
    ("I walk back to The Salt Pans.", "The Salt Pans lie white in the sun.", "The Salt Pans"),
    ("I go to Whistling Hole.", "The road is washed out; you turn back.", ""),
    ("I go home and sleep.", "The road is long.", ""),
    ('I say "go to The Salt Pans".', "She nods. The Salt Pans are far.", ""),
    ("I ask Emeric about The Salt Pans.", "“The Salt Pans are fine.”", ""),
])  # fmt: skip
def test_the_hero_is_where_they_went(move, told, where) -> None:
    from dndllm26.game.world import _went_there

    assert _went_there(move, told).removeprefix("The ") == where.removeprefix("The ")


NIGHT = (
    "The darkness envelops the warehouse, and the light rain outside adds to the hush. You hear footsteps from the "
    "direction of the door. The figure moves cautiously, and carries something long under one arm. "
    "Just as the intruder reaches the bales, you slip out from your hiding spot, ready to confront them.\n\n"
    'The assassin pulls out a dagger. You quietly demand, "What are you looking for?"\n\n'
    '"A crate you don\'t know about," she says. The night passes uneventfully, and the goods remain safe.'
)


def test_who_waits_decides_what_happens_next() -> None:
    """A whole night's job, foe and all, was told in one scene after "I hide and wait"."""
    kept = leave_to_player(NIGHT, "I hide between the bales and wait to see who comes.")
    assert kept.endswith("carries something long under one arm.")
    assert "slip out" in leave_to_player(NIGHT, "I hide, and then I jump out and confront them.")
    assert "slip out" in leave_to_player(NIGHT, "I search the warehouse.")
    quiet = "Nobody comes. The rain stops. The night passes."
    assert leave_to_player(quiet, "I wait to see who comes.") == quiet  # that's all there is


def test_the_gm_is_told_to_stop_when_somebody_comes() -> None:
    from dndllm26.game.prompts import wait_line

    assert "haven't noticed" in wait_line("I hide and wait to see who comes.")
    assert "They have noticed" in wait_line("I hide and wait to see who comes.", won=False)
    assert wait_line("I ask the waiter for soup.") == ""
    assert wait_line('I say "wait for me here".') == ""


def test_the_player_s_own_price_may_be_agreed_on() -> None:
    told = (
        "Rylan Millway looks at the gems for a long time. After a brief negotiation, you agree on a price of twenty "
        "thousand gold pieces. Rylan counts them out."
    )
    assert leave_to_player(told, '"Twenty thousand gold for the lot, Rylan."') == told
    assert leave_to_player(told, '"20,000 gold for the lot, Rylan."') == told
    assert "you agree" not in leave_to_player(told, "I show him the jewels.")


def test_who_waits_doesnt_follow_them_in() -> None:
    told = (
        "As you hide in the shadows near the Mint, a figure approaches the door after hours. It's Fenwick Tolle, the "
        "printer. He enters the Mint, and a moment later, another figure follows him in. You wait until they leave, "
        "then slip inside to confront Fenwick. With this, you complete your task."
    )
    kept = leave_to_player(
        told, "I go to the Mint, hide where I can see the door, and wait to see who comes."
    )
    assert kept.endswith("another figure follows him in.")


def test_half_the_player_s_words_and_half_the_gm_s() -> None:
    told = (
        '"You are the one who pays the dues," says the man with the ledger, his voice cold and unwavering. "I have the '
        'ledger here, showing nine years of unpaid dues. You must settle this debt."\n\n'
        '"You have the receipt from Aldric, correct?" you ask, your tone steady and firm. "Then show me the ledger. If '
        "there's a discrepancy, we'll resolve it.\"\n\nThe man hesitates, and offers to negotiate."
    )
    move = (
        '"I have paid you once, Aldric. I have your receipt here. Where is the real clerk of dues?"'
    )
    assert leave_to_player(told, move).endswith('You must settle this debt."')
    mine = told.replace(
        "Then show me the ledger. If there's a discrepancy, we'll resolve it.",
        "I paid you once, Aldric.",
    )
    assert "I paid you once" in leave_to_player(mine, move)


def test_i_dont_take_bribes_is_for_the_player_to_say() -> None:
    told = (
        "Orsolya Quill glances up from her work, and her expression hardens as she sees you standing in the door of the "
        "counting room. “Ah, Cora. I've been expecting you. Have you thought about my 75,000 gold pieces?” she asks.\n\n"
        "“I have. I don't take bribes,” you retort, standing firm.\n\nOrsolya's eyes narrow. “Very well.”"
    )
    move = 'I walk to the Mint. "Good evening, Orsolya. Have you thought about my 75,000?"'
    assert leave_to_player(told, move).endswith("gold pieces?” she asks.")
    assert leave_to_player(told.replace("you retort", "you shoot at her"), move).endswith(
        "she asks."
    )
    heard = told.replace("you retort, standing firm", "you hear a clerk say behind her")
    assert "bribes" in leave_to_player(heard, move)


def test_a_quest_s_aim_is_a_better_idea_than_its_name() -> None:
    from dndllm26.game.text import is_similar_choice
    from dndllm26.game.world import _next_step

    aim = "Secure a contract with the distant merchant, and bring it to Elara."
    assert _next_step("Spice Contract", aim) == "Secure a contract with the distant merchant."
    assert _next_step("Spice Contract", "A contract.") == "Ask who can help with “Spice Contract”."
    assert not is_similar_choice(
        "Ask who can help with “Spice Contract”.", "Ask who can help with “The Banker”."
    )


def test_what_the_hero_reads_the_player_reads() -> None:
    from dndllm26.game.prompts import _read_line

    assert "quote its own words" in _read_line("I read the letter from the merchant out loud.")
    assert "contract" in _read_line("I sit down and read the contract twice.")
    assert _read_line("I give the letter to Elara.") == ""

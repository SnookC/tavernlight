"""What a druid of level 1 met on her first day in Lanternmouth."""

from __future__ import annotations

from dataclasses import replace

import pytest
from sqlmodel import Session

from dndllm26.db.models import Quest, Turn
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.no_magic import nothing_comes
from dndllm26.game.play import _been_there, _met, _paid_already
from dndllm26.game.prompts import _give_line
from dndllm26.game.rules import _invited, _no_call_for_it, _snatched, _with_the_employer
from dndllm26.game.schemas import RollDecisionOutput, fallback_roll_decision
from dndllm26.game.text import leave_to_player
from dndllm26.game.types import AdventureSnapshot, TurnSnapshot, WorldSnapshot
from dndllm26.game.world import _errands
from tests.game.party import make_party

MILL = (
    "Stepping out with your hands raised, you call out, \"I'm Nissa. Someone sent me a note to meet here. Was it "
    'you?" A figure steps forward from the shadows, a lantern in one hand and a small sack in the other. "I\'m Mira," '
    'she says, her voice low and cautious. "I was expecting a messenger, not a druid. Did you bring what we need?"'
)
HER_ANSWER = (
    " You shake your head. \"I don't have anything, but I heard about the old mill from Finnick Bow. He said the crew "
    'left clues here." Mira’s eyes narrow. "The crew? What do you know?" she asks, clearly skeptical.'
)
STEPS_OUT = "I step out with my hands up and say I'm Nissa, somebody sent me a note to meet here. Was it you?"


def test_the_scene_ends_where_the_hero_would_answer() -> None:
    assert leave_to_player(MILL + HER_ANSWER, STEPS_OUT).endswith('Did you bring what we need?"')


@pytest.mark.parametrize(
    "goes_on",
    [
        ' You nod. "I can take you there," she says.',
        ' You hesitate. "I understand," Mira replies, and waits.',
        ' You shrug. "Follow me."',
        ' You step closer. "I would watch your feet if I were you."',
    ],
)
def test_what_others_say_after_a_nod_stays(goes_on: str) -> None:
    # The nod itself may go: that's for the player to decide. What's said stays.
    assert leave_to_player(MILL + goes_on, STEPS_OUT).endswith(goes_on[goes_on.index('"') :])


ON_THE_HILL = 'Gil Merriweather grins. "Well done, miss!" he says, handing you the promised twenty gold pieces.'
AT_THE_QUAY = "You spot Gil Merriweather near the fish quay. He smiles at you and hands over the twenty gold pieces."


def _paid_once(session: Session) -> int:
    cid = make_party(session, companions=0)
    for move in ("I bring Gil the kite", "I look at the sea", "I look at the sky", "I whistle"):
        add_event(session, cid, "player_action", {"content": move})
        if "kite" in move:
            add_event(session, cid, "inventory_changed", {"gained": ["20 gp"], "lost": []})
    session.add(Turn(campaign_id=cid, speaker="DM", content=ON_THE_HILL))
    session.commit()
    return cid


@pytest.mark.parametrize(
    ("gained", "said", "told", "same"),
    [
        (["20 gp"], "I go back to town for a hot meal.", AT_THE_QUAY, ["20 gp"]),
        (["20 gp"], "I do another job for him and collect.", AT_THE_QUAY, []),
        (
            ["30 gp"],
            "I go back to town for a hot meal.",
            AT_THE_QUAY.replace("twenty", "thirty"),
            [],
        ),
        (
            ["20 gp"],
            "I go back to town.",
            "Odile Crake hands you twenty gold pieces for your trouble.",
            [],
        ),
        (["a kite"], "I go back to town.", AT_THE_QUAY, []),
    ],
)
def test_the_same_coins_arent_paid_twice(engine, gained, said, told, same) -> None:
    with Session(engine) as session:
        cid = _paid_once(session)
        assert _paid_already(session, cid, gained, said, told) == same


@pytest.mark.parametrize(
    ("said", "plain"),
    [
        ("I bring the kite back to Gil and ask for my 20 gold", True),
        ("I bring the kite back to Gil and ask for 40 gold", False),
        ("Give me 20 gold, Gil", False),
    ],
)
def test_what_the_story_promised_needs_no_roll(engine, said: str, plain: bool) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        told = 'Gil nods. "You\'ll get twenty gold pieces when you bring the kite to me."'
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=5)
        check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion")
        assert _with_the_employer(check, said, context) is plain


NOT_READY = "Nissa Tumbledown doesn't have Detect Magic ready. No magic comes."


def test_a_spell_that_isnt_ready_doesnt_shimmer() -> None:
    told = (
        "You concentrate, casting *Detect Magic*, and the air around you seems to shimmer slightly. Mira watches you "
        "closely, her grip on the lantern tightening. “You’re not the only one who can spot a trick,” she mutters."
    )
    scene = nothing_comes(told, [NOT_READY])
    assert scene.startswith("You reach for Detect Magic, and nothing comes")
    assert "shimmer" not in scene and scene.endswith("she mutters.")
    assert nothing_comes(told, []) == told
    assert nothing_comes(told, ["Nissa casts Druidcraft. What it does, exactly: a flower."]) == told
    honest = "You say the words, but nothing happens. Mira raises an eyebrow."
    assert nothing_comes(honest, [NOT_READY]) == honest


@pytest.mark.parametrize(
    ("told", "said", "skill", "free"),
    [
        ('"We need someone like you. Are you in?"', "I say yes, I'll help, and I follow Mira. What ritual?", "Persuasion", True),
        ('"We need someone like you. Are you in?"', "Yes, if you pay me 50 gold.", "Persuasion", False),
        ("She nods toward the trapdoor. “Follow me.”", "I follow her up the ladder but keep my staff ready", "Stealth", True),
        ("She nods toward the trapdoor. “Follow me.”", "I follow her quietly, out of sight", "Stealth", False),
        ("A hooded man hurries away.", "I follow him", "Stealth", False),
    ],
)  # fmt: skip
def test_whoever_is_asked_along_goes_along(
    engine, told: str, said: str, skill: str, free: bool
) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=5)
        check = RollDecisionOutput(requires_roll=True, ability="Dexterity", skill=skill)
        assert _invited(check, said, context) is free


@pytest.mark.parametrize(
    ("action", "what"),
    [
        ("im bored of talking, I grab the sack and run!", "the sack"),
        ("I snatch the lantern out of her hands", "the lantern"),
        ("I steal the key from Mira's belt and smile", "the key"),
        ("I grab her and run", ""),
        ("I grab my pack and run", ""),
        ("I grab a drink from the bar", ""),
        ('I say "grab the sack and run!"', ""),
    ],
)
def test_taking_things_under_their_nose_takes_a_quick_hand(engine, action: str, what: str) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        session.add(
            Turn(campaign_id=cid, speaker="DM", content='"Can you keep a secret?" Mira asks.')
        )
        session.commit()
        assert _snatched(action, build_campaign_context(session, cid, turn_limit=5)) == what
        session.add(
            Turn(campaign_id=cid, speaker="DM", content="The mill is empty. A sack stands there.")
        )
        session.commit()
        assert _snatched(action, build_campaign_context(session, cid, turn_limit=5)) == ""


@pytest.mark.parametrize(
    ("action", "skill", "free"),
    [
        ("fine. I go through the small door with her. I have a torch in one hand", "Insight", True),
        ("This sounds fishy. I want to check if she is lying", "Insight", False),
        ("I look her in the eyes. Is she hiding something?", "Insight", False),
        ("I look inside the sack. What's in it?", "Investigation", True),
        ("I open the letter and read it", "Investigation", True),
        ("I read her journal without her noticing", "Investigation", False),
        ("I search the room for the sack", "Investigation", False),
        ("I check the sack for traps", "Investigation", False),
        ("I read the book in the strange language", "Arcana", False),
    ],
)
def test_no_dice_for_what_anybody_can_do(engine, action: str, skill: str, free: bool) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        session.add(
            Turn(campaign_id=cid, speaker="DM", content='"This is where we go," Mira says.')
        )
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=5)
        check = RollDecisionOutput(requires_roll=True, ability="Wisdom", skill=skill)
        assert _no_call_for_it(check, action, context) is free


TALK = '"I was expecting a messenger," she says.'


@pytest.mark.parametrize(
    ("title", "aim", "place", "hour", "told", "done"),
    [
        ("Meet at the old mill", "Meet the note's sender at the old mill at midnight", "Old mill", "night", TALK, True),
        ("Meet at the old mill", "Meet the note's sender at the old mill at midnight", "Old mill", "afternoon", TALK, False),
        ("Meet at the old mill", "At midnight", "old mill", "night", "Nobody is here.", False),
        ("Meet at the old mill", "At midnight", "harbour", "night", TALK, False),
        ("Meet Mira at the old mill by midnight", "", "the old mill", "night", TALK, True),
        ("Travel to the lighthouse", "Go up to the lighthouse.", "The Lighthouse", "morning", "Gulls.", True),
        ("Visit the abbey", "Visit the abbey and learn who rings the bell.", "the abbey", "morning", TALK, False),
        ("Salt and Lanterns", "Find out what came in with the ghost ship.", "harbour", "morning", TALK, False),
    ],
)  # fmt: skip
def test_a_meeting_kept_is_done(title, aim, place, hour, told, done) -> None:
    assert _been_there(Quest(campaign_id=1, title=title, objective=aim), place, hour, told) is done


def test_ideas_dont_send_the_hero_where_they_are() -> None:
    mill = WorldSnapshot(
        "Old Mill", "", "", (), active_quests=("Meet at the old mill",), clock="Day 1, night",
        quest_aims=("Meet at the old mill: Meet the note's sender at the old mill at midnight",),
    )  # fmt: skip
    assert _errands(mill) == []
    quay = replace(mill, current_location="The fish quay", clock="Day 1, afternoon")
    assert _errands(quay) == ["Find somewhere to wait until nightfall."]
    assert _errands(replace(quay, clock="Day 1, night")) == ["Meet at the old mill."]


def test_when_nothing_moves_the_book_s_next_lead_comes_out(engine) -> None:
    lead = "The lantern stamp is the lamplighters' own mark"
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        context = build_campaign_context(session, cid, turn_limit=5)
    assert _give_line(context) == ""
    stuck = replace(context, world=replace(context.world, stalled=3))
    assert _give_line(stuck) and lead not in _give_line(stuck)
    book = AdventureSnapshot(
        "Salt and Lanterns", ("One", "Two"), 0, "One", hooks=(lead, "The lighthouse was dark")
    )
    assert lead in _give_line(replace(stuck, adventure=book))
    told = TurnSnapshot(
        "DM", "“That stamp is a lantern: the lamplighters' own mark,” says Finnick."
    )
    assert "The lighthouse was dark" in _give_line(replace(stuck, adventure=book, turns=(told,)))


@pytest.mark.parametrize(
    ("action", "fight"),
    [
        ("I hit the cultist with my quarterstaff", True),
        ("I whack him with my staff", True),
        ("I swing my staff at the cultist", True),
        ("I throw a dagger at the smuggler", True),
        ("I hit Pim", True),
        ("I hit the wall with my hammer", False),
        ("I hit the road", False),
        ("I hit it off with her", False),
        ("I beat the drum", False),
        ("Should I hit the guard?", False),
        ("I club together with the sailors", False),
    ],
)
def test_a_blow_at_somebody_is_a_fight(action: str, fight: bool) -> None:
    assert bool(fallback_roll_decision(action, ("Pim, the cook's boy",)).encounter_enemies) is fight


def test_who_is_only_spoken_of_hasnt_been_met() -> None:
    told = '"I don’t know who sent the letter about Sabine Thorne, miss," Pim says.'
    assert not _met("Meet Sabine Thorne", told)
    assert _met("Meet Sabine Thorne", '"You came," says Sabine Thorne, and puts down the kite.')


@pytest.mark.parametrize(
    ("action", "fight"),
    [
        ("I hit the cultist with my quarterstaff", True),
        ("I whack him with my staff", True),
        ("I throw a dagger at the cultist who is coming at me", True),
        ("I hit the road", False),
        ("I hit the gong with my staff", False),
        ("I want to hit him, but I don't", False),
    ],
)
def test_the_blow_really_begins_the_fight(action: str, fight: bool) -> None:
    """1.58 said that it did, and the last gate before the fight still said no."""
    from dndllm26.game.combat import assess_combat

    found = assess_combat(
        action, model_enemy_keys=["cultist"], context_text="A cultist comes at you."
    )
    assert found.starts is fight


def test_nobody_hears_you_where_nobody_is(engine) -> None:
    from dndllm26.game.delves.told import RoomTold

    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session, companions=0), turn_limit=3)
    check = RollDecisionOutput(requires_roll=True, ability="Dexterity", skill="Stealth")
    for alone in (True, False):
        room = RoomTold("the Mirror Shop", "black glass", ("south",), True, alone=alone)
        there = replace(context, world=replace(context.world, delve_room=room))
        assert _no_call_for_it(check, "I sneak west through the door", there) is alone
    assert not _no_call_for_it(check, "I sneak past the guard", context)


def test_down_there_the_ideas_stay_about_the_room() -> None:
    from dndllm26.game.text import fresh_choices

    moves = ["Go east, through an arch.", "Search this room for anything hidden."]
    told = fresh_choices([], [*moves, "Go back and try another way."], errands=moves, nobody=True)
    assert told == moves


def test_no_wings_before_level_8(engine) -> None:
    from sqlmodel import select

    from dndllm26.game.no_magic import nobody_changed
    from dndllm26.game.wild_shape import shape_in_words, story_shape
    from tests.game.test_crafting import _hero

    with Session(engine) as session:
        cid, hero = _hero(session, klass="Druid", level=2, prepared=[], copied=[])
        told = shape_in_words(
            session, cid, "I use Wild Shape to turn into a bird and fly around the lighthouse"
        )
        assert "come at level 8" in told and story_shape(hero) is None
        session.commit()
        shown = session.exec(
            select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System")
        ).all()
        assert any("stays in their own shape" in one and "Known shapes" in one for one in shown)
    scene = (
        "You transform into a bird, your body shrinking and your wings unfurling as you take flight. From the air, you "
        "notice a small cleft in the rocks. Tobiah Wren watches from the door. “You shouldn’t be doing that,” he mutters."
    )
    after = nobody_changed(scene, told)
    assert after.startswith(
        "You reach for the shape, and nothing happens: beasts with wings come at level 8."
    )
    assert "flight" not in after and "From the air" not in after and after.endswith("he mutters.")
    assert nobody_changed(scene, "") == scene

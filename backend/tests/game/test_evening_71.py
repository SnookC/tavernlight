"""What four more evenings on the player's own PC turned up."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.combat import npc_attacks
from dndllm26.game.honest import only_walks_up, wants_nothing
from dndllm26.game.in_the_dark import who_it_is
from dndllm26.game.job_list import BY_KEY
from dndllm26.game.jobs import TAKEN, _here
from dndllm26.game.missed import nobody_says_what_was_missed
from dndllm26.game.plain_air import PlainAir, plain_air, whole_again
from dndllm26.game.rules import _SOFT_WORDS
from dndllm26.game.wanted import turns_up, wanted
from tests.game.test_jobs import _town
from tests.game.test_messenger import _with_jobs


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("The air is thick with the scent of wet earth.", "It smells of wet earth."),
        ("Inside, the air is thick with the smell of stew and the sound of worried murmurs.", "Inside, it smells of stew, and there are the sound of worried murmurs."),
        ("The air is heavy with the musty scent of old grain and the faint sound of dripping water.", "It smells of old grain, and there's the faint sound of dripping water."),
        ("You find yourself in the bustling kitchens of Castle Varrenhold.", "You’re in the bustling kitchens of Castle Varrenhold."),
        ("You find yourself standing at a crossroads.", "You’re standing at a crossroads."),
        ("You trudge along the road, the air thick with an unspoken tension, and a figure steps out.", "You trudge along the road, and a figure steps out."),
        ("The shop is full of tools, the air thick with the smell of smoke and metal.", "The shop is full of tools, the air smelling of smoke and metal."),
        ("You will find yourself in a cell.", "You will find yourself in a cell."),
        ("You find yourself a seat by the fire.", "You find yourself a seat by the fire."),
        ("“The air is thick with the smell of fish,” she says.", "“The air is thick with the smell of fish,” she says."),
    ],
)  # fmt: skip
def test_plain_air(before, after) -> None:
    assert plain_air(before) == after.replace("there are the sound of", "there's the sound of")


def _streamed(text: str, size: int = 7) -> str:
    air = PlainAir()
    return "".join(air.feed(text[at : at + size]) for at in range(0, len(text), size)) + air.rest()


def test_the_same_while_it_is_written() -> None:
    told = (
        "The air is thick with the scent of rain. Edmund Tallow stands in the door.\n\nThe tension is palpable as he looks at you. "
        "“The air is thick with the smell of them. They come closer every night,” he says. “Look!” He points.\n\nA hat moves."
    )
    for size in (1, 7, 40, 900):
        assert _streamed(told, size) == (
            "It smells of rain. Edmund Tallow stands in the door.\n\n"
            "“The air is thick with the smell of them. They come closer every night,” he says. “Look!” He points.\n\nA hat moves."
        ), size
    assert _streamed("The tension is palpable.") == "The tension is palpable.", (
        "a scene needs words"
    )
    plain = "You open the door. “Who's there?” a voice asks. \n\nNobody answers. It costs 3.5 gp."
    assert _streamed(plain, 3) == plain


def test_half_a_sentence() -> None:
    assert whole_again("As the storm continues to rage. You can feel the weight of the night.") == "As the storm continues to rage, you can feel the weight of the night."  # fmt: skip
    for fine in ("As you wish. The door opens.", "While away. You hear steps.", "He waits. You nod. The door opens.", "“As the storm rages. You see?”"):  # fmt: skip
        assert whole_again(fine) == fine


@pytest.mark.parametrize(
    "action",
    [
        'I sit across from Thaddeus and say, "Can I help with anything?" with concern in my voice.',
        "I nod to Edmund, my eyes scanning the field. 'I'll keep watch tonight, Edmund. Get some rest, you look exhausted.'",
        "I approach the corner where the hooded figure stood earlier, trying to catch their eye and ask for a word.",
        "I thank the miller and wish him a good evening.",
    ],
)
def test_whoever_means_well_needs_no_dice(action) -> None:
    assert wants_nothing("Persuasion", action)
    assert not wants_nothing("Stealth", action)


@pytest.mark.parametrize(
    "action",
    [
        'I approach the hooded figure, holding out a hand: "Greetings. I am here to help. May I enter the mine?"',
        '"Good evening. Could you let us have the room for less gold?"',
        "I greet the guard and assure him that the seal is real.",
        "I thank them, and beg them to stop the fight.",
        '"Hear me! I will help, if both sides put down their weapons!"',
    ],
)
def test_whoever_wants_something_rolls(action) -> None:
    assert not wants_nothing("Persuasion", action)


def test_walking_up_to_somebody() -> None:
    assert only_walks_up("Persuasion", "I set down my lute and approach Peg, my hand on the hilt of my dagger, ready to protect but not to harm.")  # fmt: skip
    assert not only_walks_up("Persuasion", "I approach the wolf slowly with open hands.")
    assert not only_walks_up(
        "Persuasion", "I approach the captain and convince her to let us pass."
    )
    assert not only_walks_up("Stealth", "I approach the captain.")
    assert _SOFT_WORDS.search("I quietly observe the crowd from the corner.")


def test_who_has_seen_the_dice() -> None:
    assert nobody_says_what_was_missed("“And you failed to convince me,” they say.") == "“And you haven’t convinced me,” they say."  # fmt: skip


def test_ready_to_strike_is_not_a_blow() -> None:
    assert not npc_attacks("The snake hisses but doesn't attack, sensing your readiness to strike.")
    assert not npc_attacks("He waits for a chance to strike at you.")
    assert npc_attacks("The snake strikes at you.")


def _with_job(session: Session, key: str, twist: int | None = None) -> tuple[int, dict]:
    cid, (job,) = _with_jobs(session, key)
    if twist is not None:
        row = session.exec(select(GameEvent).where(GameEvent.campaign_id == cid, GameEvent.event_type == TAKEN)).first()  # fmt: skip
        row.payload_json = json.dumps({**json.loads(row.payload_json), "twist": BY_KEY[key].twists[twist]})  # fmt: skip
        session.add(row)
        session.flush()
    for hero in session.exec(select(Character).where(Character.campaign_id == cid)).all():
        hero.level = 4
        session.add(hero)
    session.flush()
    return cid, job


def test_what_growls_in_a_cellar_is_what_lives_there(engine) -> None:
    with Session(engine) as session:
        cid, job = _with_job(session, "cellar")
        world = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        session.add(Turn(campaign_id=cid, speaker="DM", content="A low growl echoes from the darkness."))  # fmt: skip
        assert who_it_is(session, cid, ["shadow"], ["Shadow"])[0] != ["shadow"], "a beast, anywhere"
        world.current_location = job["spot"]
        session.add(world)
        session.flush()
        keys, names = who_it_is(session, cid, ["shadow"], ["Shadow"])
        assert (
            keys
            and len(set(keys)) == 1
            and keys[0].replace("_", " ").split()[-1][:3] in job["foes"]
        )
        assert names == ()
        assert who_it_is(session, cid, ["bandit"], ["Ulric"]) == (["bandit"], ["Ulric"])


def test_a_man_on_a_rope_is_no_ghost(engine) -> None:
    with Session(engine) as session:
        cid, _job = _with_job(session, "theater", twist=1)
        assert who_it_is(session, cid, ["ghost"], ["Ghost"]) == (["thug"], ["False Ghost"])
    with Session(engine) as session:
        cid, _job = _with_job(session, "theater", twist=0)
        assert who_it_is(session, cid, ["ghost"], ["Ghost"]) == (["ghost"], ["Ghost"])
        session.add(Turn(campaign_id=cid, speaker="DM", content="“But the ghost isn't a spirit; it's a man on a rope.”"))  # fmt: skip
        session.flush()
        assert who_it_is(session, cid, ["specter"], ["Ghost"])[1] == ["False Ghost"]


def test_a_living_shadow_stays_one(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=1)
        session.add(Turn(campaign_id=cid, speaker="DM", content="It has no face, and where it touches the wall the color drains away."))  # fmt: skip
        session.flush()
        assert who_it_is(session, cid, ["shadow"], ["Shadow"])[0] == ["shadow"]


GUARDED = (
    "Inside, you find two bandits guarding an ornate strongbox, their eyes narrowing as you approach. “Who are you?” one of them demands. "
    "You notice the strongbox is the size of a pig, just as {who} described."
)


def test_a_box_that_is_guarded_is_not_in_the_pack(engine) -> None:
    with Session(engine) as session:
        cid, job = _with_job(session, "strongbox")
        told = GUARDED.format(who=job["who"])
        left = turns_up(session, cid, f"I go to {job['spot']}.", job["spot"], told, ["ornate strongbox"], won=False, failed=False)  # fmt: skip
        assert left == [], "it isn't the hero's, and nobody writes it down"
        assert not wanted(session, cid)[0].held
        assert not _here(job["who"], told, f"I go to {job['spot']}."), "only spoken of"
        assert _here(job["who"], f"{job['who']} looks up from the ledger.", "I go back.")
        turns_up(session, cid, "I take the strongbox and run.", job["spot"], "You lift the strongbox and run.", ["ornate strongbox"], won=True, failed=False)  # fmt: skip
        assert wanted(session, cid)[0].held
        assert session.exec(select(Character).where(Character.campaign_id == cid)).first()


def test_a_ghost_that_is_only_spoken_of_is_not_there(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.in_the_dark import nobody_there

    with Session(engine) as session:
        cid = _town(session, level=4)
        told = "Lorcan Blythe steps forward. “There's a ghost in my theater, and it has notes,” he says, and wrings his hands."
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        session.flush()
        context = build_campaign_context(session, cid, turn_limit=6)
        assert nobody_there("I attack the ghost!", context)
        for fine in ("I attack the dragon!", "I attack the guard!", "I ask about the ghost.", "I draw my sword."):  # fmt: skip
            assert not nobody_there(fine, context), fine
        session.add(
            Turn(
                campaign_id=cid,
                speaker="DM",
                content="Something pale comes through the curtain: the ghost.",
            )
        )
        session.flush()
        assert not nobody_there(
            "I attack the ghost!", build_campaign_context(session, cid, turn_limit=6)
        )


def test_the_boar_s_head_and_the_door() -> None:
    from dndllm26.game.combat import assess_combat
    from dndllm26.game.honest import looks_out_for_it
    from dndllm26.game.spoken import addressed_rightly

    scene = "The boar snorts and charges toward the bridge."
    found = assess_combat("I roar and swing my warhammer, aiming for the boar's head to stun it and stop the chaos.", context_text=scene)  # fmt: skip
    assert found.starts and found.enemy_keys == ("boar",)
    assert not assess_combat("I swing my axe at the door.", context_text=scene).starts
    assert not assess_combat("I swing my legs over the wall.", context_text=scene).starts
    assert addressed_rightly("“Good sir, or ma'am,” he begins.", "") == "“Friend,” he begins."
    look = "I grip my greataxe, eyes scanning the bridge for signs of struggle or tracks, ready to charge."
    assert looks_out_for_it("Athletics", look) and not looks_out_for_it("Investigation", look)
    assert not looks_out_for_it("Athletics", "I climb the wall and look for signs of them.")

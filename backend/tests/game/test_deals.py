"""Deals said in the story are the deals in the Journal."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, GameEvent, Quest, Turn
from dndllm26.game import deals
from dndllm26.game.holdings import holdings_view, owned
from dndllm26.game.jobs import jobs_view, open_jobs
from dndllm26.game.offers import without_settled
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.types import WorldUpdate
from dndllm26.game.ventures import at_work, ventures_view
from tests.game.test_crafting import _hero, _pack


def _say(session: Session, cid: int, move: str):
    return prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)


def test_money_put_in_is_a_venture_and_is_paid_once(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=8)
        one = ventures_view(session, cid)["offers"][1]
        move = f"Sounds good! I put 200 gold into {one['who']}'s plan."
        ready = _say(session, cid, move)
        assert [(each["key"], each["stake"]) for each in at_work(session, cid)] == [
            (one["key"], 200)
        ]
        assert _pack(session, hero) == ["800 gp"]
        assert "The move closes a deal" in build_dm_prompt(ready.context, move, [])[1]
        update = WorldUpdate(location="Market square", objective="", summary="", choices=("Go.",),
                             items_lost=("200 gp",))  # fmt: skip
        persist_narrative(session, request_id=ready.request_id, world_update=update,
                          dm_text="You hand over 200 gold pieces.")  # fmt: skip
        session.commit()
        assert _pack(session, hero) == ["800 gp"]


def test_a_business_can_be_bought_in_a_sentence(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session)
        one = holdings_view(session, cid)["for_sale"][0]
        _say(session, cid, f"Deal! I buy {one['title']} for {one['price']} gold.")
        assert [each["key"] for each in holdings_view(session, cid)["owned"]] == [one["key"]]
        assert _pack(session, hero) == [f"{1000 - one['price']} gp"]


def test_a_job_is_taken_by_name(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        one = jobs_view(session, cid)["offers"][0]
        _say(session, cid, f"I'll take {one['who']}'s job.")
        assert [each["title"] for each in open_jobs(session, cid)] == [one["title"]]
        assert (
            one["title"] in session.exec(select(Quest.title).where(Quest.campaign_id == cid)).all()
        )


@pytest.mark.parametrize(
    "words",
    [
        "Should I put 200 gold into {who}'s plan?",
        "I ask {who} about investing 200 gold.",
        "Maybe I put 200 gold into {who}'s plan.",
        "I put {who}'s letter away.",
        "I put 200 gold on the table.",
        "I give {who} my hand.",
        "I put 90,000 gold into {who}'s plan.",
    ],
)
def test_talk_is_no_deal(engine, words: str) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=8)
        who = ventures_view(session, cid)["offers"][1]["who"]
        _say(session, cid, words.format(who=who))
        assert not at_work(session, cid) and _pack(session, hero) == ["1000 gp"]


def test_only_the_coins_that_went_are_forgiven(engine) -> None:
    from dndllm26.game.deals import _paid

    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        _paid(session, cid, 200)
        session.flush()
        gained, lost = without_settled(session, cid, ["note"], ["200 gp", "5 gp", "coins", "rope"])
        assert gained == ["note"] and lost == ["5 gp", "rope"]
        assert without_settled(session, cid, [], ["200 gp"])[1] == ["200 gp"]


def _offer(session: Session, cid: int):
    from dndllm26.game.jobs import on_offer

    return on_offer(session, cid)[0]


def test_whoever_has_work_says_what_the_board_says(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        who, title, _line = _offer(session, cid)
        for move in (f"I look for {who}. I heard there's work?", "Is there any work here for me?"):
            context = _say(session, cid, move).context
            told = build_dm_prompt(context, move, [])[1]
            assert title in told and "nothing is agreed until the hero says yes" in told
            _finish(session, cid)
        context = _say(session, cid, "I look at the sky.").context
        assert title not in build_dm_prompt(context, "I look at the sky.", [])[1]


def _finish(session: Session, cid: int) -> None:
    from dndllm26.db.models import ActionRequest

    for one in session.exec(select(ActionRequest)).all():
        one.status = "complete"
        session.add(one)
    session.commit()


@pytest.mark.parametrize(
    ("answer", "taken"),
    [
        ("Deal! I'll do it.", True),
        ("250 gold? Yes! But who are you fighting, and why?", True),
        ("Sure.", True),
        ("Yes, but not today.", False),
        ("What does it pay?", False),
    ],
)
def test_yes_is_said_to_whoever_asked(engine, answer: str, taken: bool) -> None:
    from dndllm26.db.models import Turn

    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        who, title, _line = _offer(session, cid)
        session.add(Turn(campaign_id=cid, speaker="DM", content=f'{who} nods. "Will you do it?"'))
        session.commit()
        _say(session, cid, answer)
        assert [each["title"] for each in open_jobs(session, cid)] == ([title] if taken else [])


def test_nobody_needs_persuading_to_give_you_their_job(engine) -> None:
    from dndllm26.game.rules import _with_the_employer
    from dndllm26.game.schemas import RollDecisionOutput

    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        who, _title, line = _offer(session, cid)
        pay = line.split("Pays ")[1].split(" gp")[0]
        check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion")
        context = _say(session, cid, "I look around.").context
        assert _with_the_employer(check, f"I hear you pay {pay} gold, {who}? What is it?", context)
        assert not _with_the_employer(check, f"Make it 900 gold, {who}, and I'm yours.", context)
        assert not _with_the_employer(check, f"I threaten {who}.", context)


def test_a_job_on_the_board_is_no_second_quest(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        who, title, _line = _offer(session, cid)
        ready = _say(session, cid, f"I ask {who} what the trouble is.")
        update = WorldUpdate(location="Market square", objective="", summary="", choices=("Go.",),
                             quest_started=f"Help with {title}", quest_objective="Do it.")  # fmt: skip
        persist_narrative(session, request_id=ready.request_id, world_update=update,
                          dm_text=f'{who} explains it all. "Will you?"')  # fmt: skip
        session.commit()
        titles = session.exec(select(Quest.title).where(Quest.campaign_id == cid)).all()
        assert f"Help with {title}" not in titles


@pytest.mark.parametrize(
    ("move", "skill"),
    [
        (
            "Before it starts I look at the other man's blade. Is anything wrong with it?",
            "Investigation",
        ),
        ("I examine the lock.", "Investigation"),
        ("I check his pockets and take the key.", None),
        ("I pick the lock.", None),
    ],
)
def test_looking_takes_eyes_and_not_fingers(move: str, skill: str | None) -> None:
    from dndllm26.game.rules import what_was_tried
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(requires_roll=True, ability="Dexterity", skill="Sleight of Hand")
    assert what_was_tried(check, move).get("skill") == skill


@pytest.mark.parametrize(
    ("move", "skill"),
    [
        ("I lie to the guard: the captain sent me.", "Deception"),
        ("I pretend to be the new cook.", "Deception"),
        ("Tell me where he is, or else!", "Intimidation"),
        ("I sing them a song about home.", "Performance"),
        ("I kneel down by the goat, and feed it while I talk to it softly.", "Animal Handling"),
        ("I walk out on the stage and tell my story.", "Performance"),
        ("I tell a story to the whole tavern.", "Performance"),
        ("I calm the frightened horse with an apple.", "Animal Handling"),
        ("I ask him nicely to let us in.", None),
        ("I don't believe his lie. I ask again.", None),
    ],
)
def test_the_way_you_say_it_is_the_check(move: str, skill: str | None) -> None:
    from dndllm26.game.rules import what_was_tried
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion")
    assert what_was_tried(check, move).get("skill") == skill


@pytest.mark.parametrize(
    ("move", "skill"),
    [
        ("I wake Jorun up and tell him everything: the pipe, the cloak, the door.", "Persuasion"),
        ("I tell her that her brother is dead.", "Persuasion"),
        ("I know what you did. Pay him, otherwise the whole guild hears it.", None),
        ("I put my dagger on the table and look at him.", None),
    ],
)
def test_hard_news_is_no_threat(move: str, skill: str | None) -> None:
    from dndllm26.game.rules import what_was_tried
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Intimidation")
    assert what_was_tried(check, move).get("skill") == skill


@pytest.mark.parametrize(
    ("key", "words"),
    [
        (
            "outlaw",
            'I find Marta Quill, the reeve. "I\'ll take the Red Annis job. 640 gold. Where do I start?"',
        ),
        ("outlaw", "I'll take the Red Annis job."),
        ("outlaw", 'I walk up to {who}. "I\'ll take the job."'),
    ],
)
def test_a_job_is_known_by_its_title_too(engine, key: str, words: str) -> None:
    from dndllm26.game import jobs

    with Session(engine) as session:
        cid, _hero_ = _hero(session, level=9)
        one = next(one for one in jobs.JOBS if one.key == key)
        board = [{"key": key, "title": one.title, "who": "Marta Quill"}]
        assert deals._which_job(board, words.format(who="Marta Quill")) == key
        board.append({"key": "feast", "title": "A Tooth in the Pie", "who": "Mirabel Finch"})
        assert deals._which_job(board, words.format(who="Marta Quill")) == key
        assert deals._which_job(board, "I'll take the job.") == ""
        assert deals._which_job(board, "I ask Marta Quill about the job.") == ""


def test_the_job_is_whoevers_was_just_speaking(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session, level=9)
        one = jobs_view(session, cid)["offers"][0]
        session.add(Turn(campaign_id=cid, speaker="DM", content=f"{one['who']} waits for you."))
        session.commit()
        _say(session, cid, "I'll take the job.")
        assert [each["title"] for each in open_jobs(session, cid)] == [one["title"]]


def test_the_job_takes_over_what_the_story_began(engine) -> None:
    from dndllm26.game.jobs import on_offer
    from dndllm26.game.play import _same_subject

    assert _same_subject("Handle Red Annis", "Wanted: Red Annis")
    assert not _same_subject("Handle Red Annis", "Help Mirabel Finch")
    assert not _same_subject("The Warm Baths", "The Warm Welcome")
    with Session(engine) as session:
        cid, _hero_ = _hero(session, level=9)
        who, title, _line = on_offer(session, cid)[0]
        begun = Quest(campaign_id=cid, title=f"Handle {title}", objective="See to it.")
        session.add(begun)
        session.add(Quest(campaign_id=cid, title="Buy a boat", objective="Any boat."))
        session.commit()
        _say(session, cid, f"I'll take {who}'s job.")
        active = session.exec(select(Quest.title).where(Quest.campaign_id == cid)).all()
        assert sorted({*active} - {"Answer the opening call"}) == sorted([title, "Buy a boat"])


def test_the_outlaw_on_the_notice_is_the_one_you_fight(engine) -> None:
    import random

    from dndllm26.game import jobs
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        cid, hero = _hero(session, level=9)
        offer = jobs._offer(jobs.BY_KEY["outlaw"], [hero], random.Random(1))
        assert offer["foes"].startswith("Red Annis herself")
        jobs.give(session, cid, offer, milestone=1)
        session.commit()
        key = jobs.muster(jobs.Foe("raiders", "", boss=True), 9, 1)[0]
        fight = start_encounter(session, cid, [key], ["Gladiator"])
        names = session.exec(
            select(Combatant.name).where(
                Combatant.encounter_id == fight.id, Combatant.side == "enemy"
            )
        ).all()
        assert names == ["Red Annis"] and "Red Annis" in fight.name


def test_one_move_can_close_more_than_one_deal(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=9)
        hero.inventory_json = json.dumps(["1500 gp"])
        session.add(hero)
        session.commit()
        venture = ventures_view(session, cid)["offers"][0]
        place = min(holdings_view(session, cid)["for_sale"], key=lambda one: one["price"])
        job = next(one for one in jobs_view(session, cid)["offers"])
        price = place["price"]
        _say(session, cid, f"I buy {place['title']} from {place['who']} for {price} gold. Then I put 600 gold "
             f"into {venture['who']}'s plan, and I take {job['who']}'s job about the trouble there.")  # fmt: skip
        assert [one["key"] for one in at_work(session, cid)] == [venture["key"]]
        assert [one["title"] for one in open_jobs(session, cid)] == [job["title"]]
        assert len(owned(session, cid)) == 1
        left = 1500 - price - 600
        assert _pack(session, hero)[0] == f"{left} gp"
        # The scene tells of the coins again, one by one or all together.
        for told in ([f"{price} gp", "600 gp"], [f"{price + 600} gp"]):
            session.exec(select(GameEvent)).all()
            settled = session.exec(
                select(GameEvent).where(GameEvent.event_type == "offer_settled")
                .order_by(GameEvent.id.desc())
            ).first()  # fmt: skip
            settled.payload_json = json.dumps({**json.loads(settled.payload_json), "told": False})
            session.add(settled)
            session.flush()
            assert without_settled(session, cid, [], told)[1] == []


def test_money_the_story_takes_for_a_venture_is_in_it(engine) -> None:
    from dndllm26.game.deals import into_ventures

    with Session(engine) as session:
        cid, hero = _hero(session, level=9)
        one = ventures_view(session, cid)["offers"][0]
        said = "Fine, you've talked me round: here, my 200 gold for your plan!"
        told = f"{one['who']} counts the coins twice and shakes your hand."
        assert into_ventures(session, cid, "I buy a round.", told, ["2 gp"]) == ["2 gp"]
        assert into_ventures(session, cid, said, told, ["200 gp", "rope"]) == ["rope"]
        assert [each["stake"] for each in at_work(session, cid)] == [200]
        assert _pack(session, hero) == ["800 gp"]


def test_what_is_for_sale_is_known_on_the_way_there(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.campaigns import add_event

    with Session(engine) as session:
        cid, _hero_ = _hero(session, level=9)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        add_event(session, cid, "choices_updated", {"location": "Grand Bazaar"})
        add_event(session, cid, "choices_updated", {"location": "Charcoal Burners' Camp"})
        state.current_location = "Charcoal Burners' Camp"
        session.add(state)
        session.commit()
        move = (
            "I go back to the Grand Bazaar. Who is looking for money today, and what is for sale?"
        )
        context = prepare_action(
            session, campaign_id=cid, idempotency_key="way", action=move, prompt_history_limit=5,
            stale_seconds=900,
        ).context  # fmt: skip
        told = build_dm_prompt(context, move, [])[1]
        assert "Businesses for sale in town" in told and "Looking for money" in told
        assert (
            context.world.work_on_offer
            and context.world.current_location == "Charcoal Burners' Camp"
        )
        session.refresh(state)
        assert state.current_location == "Charcoal Burners' Camp"


def test_a_deal_can_be_closed_on_arriving_in_town(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.campaigns import add_event

    with Session(engine) as session:
        cid, hero = _hero(session, level=9)
        one = ventures_view(session, cid)["offers"][0]
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        add_event(session, cid, "choices_updated", {"location": "Grand Bazaar"})
        add_event(session, cid, "choices_updated", {"location": "Old Oak Tree"})
        state.current_location = "Old Oak Tree"
        session.add(state)
        session.commit()
        _say(session, cid, f"I go back to the Grand Bazaar. I find {one['who']}: \"Are you still looking for "
             "money? I put 300 gold in it.\"")  # fmt: skip
        assert [each["stake"] for each in at_work(session, cid)] == [300]
        assert _pack(session, hero) == ["700 gp"]
        session.refresh(state)
        assert state.current_location == "Old Oak Tree"  # the scene will say when they are there


def test_far_from_town_nothing_is_bought(engine) -> None:
    from dndllm26.db.models import WorldState

    with Session(engine) as session:
        cid, hero = _hero(session, level=9)
        one = ventures_view(session, cid)["offers"][0]
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Old Oak Tree"
        session.add(state)
        session.commit()
        _say(session, cid, f"I put 300 gold into {one['who']}'s plan.")
        assert not at_work(session, cid) and _pack(session, hero) == ["1000 gp"]


@pytest.mark.parametrize(
    ("move", "skill"),
    [
        ('"Myles had such neat handwriting." I watch his face when I say the name.', "Insight"),
        ("I ask him again and try to see whether he is lying.", "Insight"),
        ('"Trust me," I say, and look at the ledger.', None),
    ],
)
def test_watching_a_face_is_insight(move: str, skill: str | None) -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import what_was_tried

    check = SimpleNamespace(skill="Persuasion", ability="Charisma", reason="")
    assert what_was_tried(check, move).get("skill") == skill


def test_tracks_are_survival() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import what_was_tried

    check = SimpleNamespace(skill="Perception", ability="Wisdom", reason="")
    assert what_was_tried(check, "I look for the beast's tracks.")["skill"] == "Survival"
    assert what_was_tried(check, "I look for the beast.") == {}


def test_looking_for_loose_boards_is_investigation() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import what_was_tried

    check = SimpleNamespace(skill="Sleight of Hand", ability="Dexterity", reason="")
    move = "I walk to the old barn, go in with a lit lantern, and look for loose boards."
    assert what_was_tried(check, move)["skill"] == "Investigation"
    assert what_was_tried(check, "I pick the lock and look for the ledger.") == {}
    traps = "I open the chest myself, checking it for traps first."
    assert what_was_tried(check, traps)["skill"] == "Investigation"
    assert what_was_tried(check, "I disarm the trap on the chest.") == {}


def test_nobody_sneaks_by_saying_hush() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import what_was_tried

    check = SimpleNamespace(skill="Stealth", ability="Dexterity", reason="")
    said = '"Cora. Mirabel hired me. Quiet, please, it can hear us! Which way did it go?"'
    assert what_was_tried(check, said)["requires_roll"] is False
    assert what_was_tried(check, f"{said} I creep on.") == {}


def test_a_question_in_quotes_is_a_question() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import _only_asks

    check = SimpleNamespace(skill="Persuasion", ability="Charisma", reason="")
    assert _only_asks(check, 'I climb up to Lena. "Who did he want to meet, Lena?"')
    assert not _only_asks(check, '"Will you come with me, Lena?"')
    dragon = '"One more thing: did you ever see a dragon, or hear of one that sits on gold near here?" We row back.'
    assert _only_asks(check, dragon)
    assert not _only_asks(check, '"Do you know who I am? Pay me or I tell the guard!"')


def test_nothing_was_taken_when_the_hand_was_seen() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import not_taken_after_all

    def after(roll: str):
        return SimpleNamespace(turns=[
            SimpleNamespace(speaker="Player", content="I pick his pockets."),
            SimpleNamespace(speaker="Roll", content=f"Dexterity (Sleight of Hand): 1d20+5 -> [6] = 11 vs DC 15: {roll}"),
            SimpleNamespace(speaker="DM", content="He glances down at his pockets."),
        ])  # fmt: skip

    move = "Outside, under a lamp, I look at what I took from him."
    assert not_taken_after_all(move, after("failure"))
    assert not not_taken_after_all(move, after("success"))
    assert not not_taken_after_all("I look at the lamp.", after("failure"))


def test_what_is_bought_can_be_named_before_it_is_said(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session)
        one = holdings_view(session, cid)["for_sale"][0]
        _say(session, cid, f'I go to {one["who"]}. "I\'ll buy it for {one["price"]} gold, today!"')
        assert [each["key"] for each in holdings_view(session, cid)["owned"]] == [one["key"]]
        assert _pack(session, hero) == [f"{1000 - one['price']} gp"]


def test_showing_a_visitor_around_takes_no_dice() -> None:
    from dndllm26.game.rules import _only_asks
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion", dc=15)
    assert _only_asks(check, "I say hello, tell her who I am, and ask her to show me around.")
    assert not _only_asks(check, "I ask her to show me around, and pretend to be the new owner.")
    assert not _only_asks(check, "I ask the guard to let me in.")


GLASS = (
    '"Three hundred a week, forever? I like glass. Here, I put 3,000 gold pieces in your blue glass." '
    "I count it out on the table and shake her hand."
)


@pytest.mark.parametrize(
    ("said", "sums"),
    [
        (GLASS, {3000}),
        ("I put 200 gold into the caravan and 50 gp in the box.", {200, 50}),
        ("Should I put 200 gold into it?", set()),
        ("I might pay 200 gold for that.", set()),
        ("She pays me 200 gold.", set()),
    ],
)
def test_sums_laid_on_the_table(said: str, sums: set[int]) -> None:
    from dndllm26.game.coins import laid_down

    assert laid_down(said) == sums


def test_money_put_in_never_comes_back_as_a_find() -> None:
    """Cora paid a glassblower 3,000 gold, and her purse went up by 3,000."""
    from dndllm26.game.coins import right_way_round

    told = (
        "Mirela Osk’s face brightens. “You should see 300 gold pieces per week,” she says. She carefully "
        "counts out the 3,000 gold pieces you’ve provided, nodding."
    )
    assert right_way_round([], ["3000 gp"], told, GLASS) == ([], ["3000 gp"])
    assert right_way_round(["3000 gp"], [], told, GLASS) == ([], ["3000 gp"])
    assert right_way_round(["3000 gp"], ["3000 gp"], told, GLASS) == ([], ["3000 gp"])
    paid = "He counts out 2,400 gold pieces and hands them to you."
    assert right_way_round([], ["2400 gp"], paid, "I give Lucan the drawing.") == (["2400 gp"], [])


def test_a_venture_too_many_is_said_and_costs_nothing(engine) -> None:
    from dndllm26.game.ventures import MOST

    with Session(engine) as session:
        cid, hero = _hero(session, level=20)
        hero.inventory_json = json.dumps(["90000 gp"])
        session.commit()
        for _each in range(MOST):
            one = ventures_view(session, cid)["offers"][0]
            deals.close_in_words(session, cid, f"I put 100 gold into {one['who']}'s plan.")
        before = _pack(session, hero)
        one = ventures_view(session, cid)["offers"][0]
        move = f"Here, I put 3,000 gold pieces in {one['who']}'s plan."
        ready = _say(session, cid, move)
        assert len(at_work(session, cid)) == MOST and _pack(session, hero) == before
        assert "No coin changes hands" in build_dm_prompt(ready.context, move, [])[1]
        update = WorldUpdate(location="Market square", objective="", summary="", choices=("Go.",),
                             items_gained=("3000 gp",), said=move)  # fmt: skip
        persist_narrative(session, request_id=ready.request_id, world_update=update,
                          dm_text="She counts out the 3,000 gold pieces you've provided.")  # fmt: skip
        session.commit()
        assert _pack(session, hero) == before
        said = [turn.content for turn in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any("ventures running" in line and "No gold" in line for line in said)


SILK = (
    "The next silk buyer in the hall, a plump merchant, looks at you with interest. “I’ll give you half the price "
    "now and take first pick of your silk when it arrives.” He reaches into his pouch and counts out five thousand "
    "gold pieces, placing them in your hand. “Come back in ten days,” he says with a warm smile."
)


@pytest.mark.parametrize(
    "listed",
    ["gold pieces", "5000 gold pieces (half payment)", "payment for silk (5000 gp)", "5,000 gp"],
)
def test_a_sum_told_in_words_is_the_sum(listed: str) -> None:
    """Fourteen thousand came into the purse, because "gold pieces" was all the list said."""
    from dndllm26.game.coins import count_coins

    said = "I offer him first pick of my silk, if he pays me five thousand gold right now."
    kept, counted = count_coins([listed], SILK, 20, said=said)
    assert not counted and [_coins(item) for item in kept] == [5000]


def _coins(item: str) -> int:
    from dndllm26.game.inventory import parse_entry

    parsed = parse_entry(item.replace(",", ""))
    assert parsed and parsed[0] == "gp"
    return parsed[1]


@pytest.mark.parametrize(
    ("told", "figures"),
    [
        ("five thousand gold pieces", "5000 gold pieces"),
        ("a hundred gold.", "100 gold."),
        ("two hundred and fifty gold coins", "250 gold coins"),
        ("one gold ring", "one gold ring"),
        ("a gold ring", "a gold ring"),
        ("five men in silver mail", "five men in silver mail"),
    ],
)
def test_sums_in_words_become_figures(told: str, figures: str) -> None:
    from dndllm26.game.coins import in_figures

    assert in_figures(told) == figures


def test_a_plain_question_needs_no_dice() -> None:
    from dndllm26.game.rules import _only_asks
    from dndllm26.game.schemas import RollDecisionOutput

    check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion", dc=15, reason="asks")  # fmt: skip
    said = 'I sit by the fire and dry my socks. "Elara, what is wrong at Tansy\'s? Tell me while I eat."'
    assert _only_asks(check, said)
    assert not _only_asks(
        check, '"What if I told you the king sent me?" I lie, and lean on the door.'
    )


def test_good_manners_are_no_condition(engine) -> None:
    """Thirty thousand went to a gnome for a ride in her barrel, because of "if I may sit in it once"."""
    from dndllm26.game.ventures import _offers

    with Session(engine) as session:
        cid, hero = _hero(session, gold=1000, level=8, place="Grand Bazaar")
        one = _offers(session, cid)[0]
        _say(
            session,
            cid,
            f'"Does it work, {one.who.split()[0]}?" I put 300 gold in {one.title}, if I may have a look at it once.',
        )
        assert [each["stake"] for each in at_work(session, cid)] == [300] and "700 gp" in _pack(
            session, hero
        )


def test_coins_for_a_venture_by_name_are_a_stake(engine) -> None:
    from dndllm26.game.ventures import _offers

    with Session(engine) as session:
        cid, _ = _hero(session, gold=1000, level=8, place="Grand Bazaar")
        one = _offers(session, cid)[0]
        said = f"I'd like to know more about {one.title}. Here are 300 gold."
        assert (
            deals.into_ventures(session, cid, said, f"{one.who} takes the coins.", ["300 gp"]) == []
        )
        assert [each["stake"] for each in at_work(session, cid)] == [300]


def test_one_handshake_closes_one_deal(engine) -> None:
    """The harbour was bought with "Deal!", and the same "Deal!" took a job hunting a mad doctor."""
    with Session(engine) as session:
        cid, _hero_ = _hero(session)
        job = jobs_view(session, cid)["offers"][0]
        session.add(Turn(campaign_id=cid, speaker="DM", content=f"{job['who']} looks up. “Will you help me?”"))  # fmt: skip
        session.commit()
        place = holdings_view(session, cid)["for_sale"][0]
        from dndllm26.game.deals import close_in_words

        close_in_words(session, cid, f"I'll buy {place['title']} for {place['price']} gold. Deal!")
        assert len(owned(session, cid)) == 1 and not open_jobs(session, cid)
        close_in_words(session, cid, "Deal!")
        assert [one["title"] for one in open_jobs(session, cid)] == [job["title"]]


KITE = {
    "key": "kite",
    "title": "The Highest Kite",
    "who": "Gil Merriweather",
    "pitch": "It's on top of the Old Finger. It's red.",
    "spot": "a rock spire above the sheep path",
}


@pytest.mark.parametrize(
    ("move", "goes"),
    [
        ("Sure kid, I'll get your kite. Where is the Old Finger and how do I get up there?", True),
        ("I go to the Old Finger and look up at it. Is anything up there?", True),
        ("I head for the rock spire above the sheep path.", True),
        ("Let me fetch the kite for you!", True),
        ("Maybe I'll get your kite later.", False),
        ("I'll get your kite for 30 gold.", False),
        ("Can I get your kite?", False),
        ("I go to the harbor office.", False),
        ("I'll find the crew first.", False),
    ],
)
def test_a_yes_without_the_word(move: str, goes: bool) -> None:
    assert deals._goes_for_it(KITE, move) is goes


def test_off_to_where_the_job_is_takes_it(engine) -> None:
    from dndllm26.game.jobs import open_offers

    with Session(engine) as session:
        cid, _hero_ = _hero(session, level=9)
        one = open_offers(session, cid)[0]
        session.add(
            Turn(campaign_id=cid, speaker="DM", content=f'{one["who"]} explains: "{one["pitch"]}"')
        )
        session.commit()
        _say(session, cid, f"I go to {one['spot']}.")
        assert [each["title"] for each in open_jobs(session, cid)] == [one["title"]]

"""Work for hire: jobs in town, and being paid what was promised."""

from __future__ import annotations

import asyncio
import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, GameEvent, Quest, Turn, WorldState
from dndllm26.game import jobs
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.combat import _enemy_template
from dndllm26.game.job_list import BY_KEY, JOBS
from dndllm26.game.jobs import (
    PAY,
    _here,
    _offer,
    after_advances,
    ask_for_more,
    collect,
    give,
    jobs_view,
    open_jobs,
    owed,
    pay_for,
    take_job,
)
from dndllm26.game.market import purse_copper
from dndllm26.game.progression import complete_quest, finish_quest
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.schemas import ComeTrueOutput, WorldUpdateOutput
from dndllm26.game.stories.shape import LADDERS
from dndllm26.game.world import analyse_world_update
from tests.game.party import make_party
from tests.game.test_first_evening import Show
from tests.game.test_inventory_tracking import _ready_party


def _in(session: Session, cid: int, place: str) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    session.commit()


def _town(session: Session, level: int = 1) -> int:
    cid = _ready_party(session)
    for one in session.exec(select(Character).where(Character.campaign_id == cid)).all():
        one.level = level
        session.add(one)
    _in(session, cid, "Town of Eldoria")
    return cid


def _hero(session: Session, cid: int) -> Character:
    return session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()


def _day(session: Session, cid: int, day: int) -> None:
    add_event(session, cid, "clock", {"day": day, "time": "morning"})
    session.commit()


def test_every_job_is_whole() -> None:
    assert len(JOBS) >= 40 and len(BY_KEY) == len(JOBS)
    assert len({job.title for job in JOBS}) == len(JOBS)
    for job in JOBS:
        assert job.ladder in {"", *LADDERS} and job.risk in (0, 1, 2)
        assert (job.risk == 0) == (job.ladder == ""), job.key
        assert len(job.spots) >= 2 and len(job.twists) >= 2, job.key
        assert job.pitch.endswith((".", "?")) and not job.done.endswith("."), job.key
        assert all(twist.endswith(".") for twist in job.twists), job.key
        assert len(job.title) <= 60 and len(job.pitch) <= 200, job.key


def test_a_widow_is_a_woman_and_one_danger_is_enough(engine) -> None:
    from dndllm26.game.job_list import MEN, WOMEN
    from dndllm26.game.jobs import _offer
    import random

    with Session(engine) as session:
        cid = _town(session)
        party = [_hero(session, cid)]
        for seed in range(20):
            dice = random.Random(seed)
            assert _offer(BY_KEY["parrot"], party, dice)["who"] in WOMEN
            assert _offer(BY_KEY["bride"], party, dice)["who"] in MEN
            assert _offer(BY_KEY["crate"], party, dice)["who"] == "A stranger"
        for day in range(1, 60, 3):
            _day(session, cid, day)
            risks = [one["risk"] for one in jobs_view(session, cid)["offers"]]
            assert len(risks) == 4 and risks.count("Dangerous") <= 1, day


def test_work_is_found_in_town_and_changes_with_the_days(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        board = jobs_view(session, cid)
        assert board["in_town"] and len(board["offers"]) == 4
        assert any(one["risk"] == "No fighting expected" for one in board["offers"])
        assert "twist" not in json.dumps(board) and "Only you know" not in json.dumps(board)
        assert jobs_view(session, cid) == board
        seen = campaign_detail(session, cid, turn_limit=5)["jobs"]
        assert {key: seen[key] for key in board} == board
        _day(session, cid, 9)
        assert jobs_view(session, cid)["offers"] != board["offers"]
        _in(session, cid, "Deep Forest")
        assert jobs_view(session, cid)["offers"] == []
        with pytest.raises(ConflictError, match="in town"):
            take_job(session, cid, board["offers"][0]["key"])


def test_a_job_taken_is_a_quest_the_gm_knows_all_about(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=3)
        offer = next(o for o in jobs_view(session, cid)["offers"] if BY_KEY[o["key"]].ladder)
        said = take_job(session, cid, offer["key"])
        assert offer["who"] in said["note"] and f"{offer['pay']} gp" in said["note"]
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        twists = BY_KEY[offer["key"]].twists
        assert quest.milestone_reward == 1 and not any(one in quest.objective for one in twists)
        session.add(Turn(campaign_id=cid, speaker="DM", content="They tell you where to go."))
        session.commit()
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I go", [])[1]
        assert any(one in told for one in twists) and "exactly these" in told
        job = open_jobs(session, cid)[0]
        assert _enemy_template(job["foes"]) in LADDERS[BY_KEY[offer["key"]].ladder]
        view = jobs_view(session, cid)
        assert offer["title"] not in [one["title"] for one in view["offers"]]
        assert [one["title"] for one in view["taken"]] == [offer["title"]]
        with pytest.raises(NotFoundError):
            take_job(session, cid, offer["key"])
        take_job(session, cid, view["offers"][0]["key"])
        with pytest.raises(ConflictError, match="Finish one first"):
            take_job(session, cid, jobs_view(session, cid)["offers"][0]["key"])


def test_done_means_paid_once(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        before = purse_copper(_hero(session, cid))
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        complete_quest(session, cid, quest.id)
        assert purse_copper(_hero(session, cid)) == before + offer["pay"] * 100
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any(f"{offer['pay']} gp for the job" in line for line in said)
        assert pay_for(session, cid, offer["title"]) == ""
        assert pay_for(session, cid, "Some other quest") == ""


def test_money_the_story_counted_out_isnt_paid_again(engine) -> None:
    from dndllm26.game.loot import without_paid_loot

    with Session(engine) as session:
        cid = _town(session)
        first, second = jobs_view(session, cid)["offers"][:2]
        for offer in (first, second):
            take_job(session, cid, offer["key"])
        campaign = session.get(Campaign, cid)
        before = purse_copper(_hero(session, cid))
        add_event(session, cid, "dm_response", {})
        add_event(session, cid, "inventory_changed", {"gained": [f"{first['pay']} gold pieces"]})
        quests = {q.title: q for q in session.exec(select(Quest)).all()}
        finish_quest(session, campaign, quests[first["title"]])
        assert purse_copper(_hero(session, cid)) == before
        # Paid by the game, then told about in the next scene.
        add_event(session, cid, "dm_response", {})
        finish_quest(session, campaign, quests[second["title"]])
        assert purse_copper(_hero(session, cid)) == before + second["pay"] * 100
        assert without_paid_loot(session, cid, [f"{second['pay']} gold pieces"]) == []


def test_haggling_once(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        first, second = jobs_view(session, cid)["offers"][:2]
        won = ask_for_more(session, cid, first["key"], Show(20))
        assert won["won"] and won["pay"] > first["pay"]
        assert jobs_view(session, cid)["offers"][0]["pay"] == won["pay"]
        with pytest.raises(ConflictError, match="last offer"):
            ask_for_more(session, cid, first["key"], Show(20))
        lost = ask_for_more(session, cid, second["key"], Show(1))
        assert not lost["won"] and lost["pay"] == second["pay"]


def test_pay_grows_with_the_hero(engine) -> None:
    assert len(PAY) == 20 and list(PAY) == sorted(PAY)
    with Session(engine) as session:
        poor = _town(session, level=1)
        rich = _town(session, level=11)
        low = max(one["pay"] for one in jobs_view(session, poor)["offers"])
        high = min(one["pay"] for one in jobs_view(session, rich)["offers"])
        assert low < 40 and high > 300


def test_five_jobs_are_a_deed(engine) -> None:
    from dndllm26.game.deeds import award_deeds, earned_ids

    with Session(engine) as session:
        cid = _town(session)
        session.add_all([
            GameEvent(campaign_id=cid, event_type="job_paid", payload_json='{"title": "x"}')
            for _ in range(5)
        ])  # fmt: skip
        award_deeds(session, cid)
        assert "honest_work" in earned_ids(session, cid)


def test_new_jobs_come_from_new_people(engine) -> None:
    from dndllm26.game.jobs import _board, take_job

    with Session(engine) as session:
        cid = _town(session)
        board = _board(session, cid)
        names = [one["who"] for one in board]
        assert len(set(names)) == len(names)
        take_job(session, cid, board[0]["key"])
        after = {one["key"]: one["who"] for one in _board(session, cid)}
        for one in board[1:]:  # and nobody changes their name when one of them is hired
            assert after.get(one["key"], one["who"]) == one["who"]
        assert board[0]["who"] not in after.values()


def test_pay_waits_until_you_report_back(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        before = purse_copper(_hero(session, cid))
        offer = jobs_view(session, cid)["offers"][0]
        first = offer["who"].split()[0]
        take_job(session, cid, offer["key"])
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        campaign = session.get(Campaign, cid)
        finish_quest(session, campaign, quest, f'The rats are dead. "Tell {first} it\'s over!"')
        assert purse_copper(_hero(session, cid)) == before
        assert [one["who"] for one in jobs_view(session, cid)["owed"]] == [offer["who"]]
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I go", [])[1]
        assert f"{offer['title']} is done" in told
        # Being spoken of isn't being there.
        assert collect(session, cid, f"A letter for {first} lies on the table.") == []
        assert collect(session, cid, f"You stand in front of {first}'s house.") == []
        assert _here(offer["who"], f"{first}’s tired face brightens.")
        assert collect(session, cid, f"{first} looks up from her ledger and smiles.") != []
        assert purse_copper(_hero(session, cid)) == before + offer["pay"] * 100
        assert collect(session, cid, f"{first} pours you a cup of tea.") == []
        assert jobs_view(session, cid)["owed"] == []


def test_paid_in_advance_is_paid(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        pay = f"{offer['pay']} gp"
        told = f"{offer['who']} hands you the letter and pays you {offer['pay']} gold pieces in advance."
        assert after_advances(session, cid, ["3 gp"], told, done=False) == ["3 gp"]
        assert after_advances(session, cid, ["note", pay], told, done=False) == ["note", pay]
        # At the end somebody hands over the same sum again.
        assert after_advances(session, cid, [pay, "ring"], "A woman pays you.", done=True) == [
            "ring"
        ]
        before = purse_copper(_hero(session, cid))
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        finish_quest(session, session.get(Campaign, cid), quest, told)
        assert quest.status == "complete" and purse_copper(_hero(session, cid)) == before
        assert owed(session, cid) == [] and jobs_view(session, cid)["owed"] == []
        # The player hands the chest over once more, and is paid once more: that's a retelling.
        assert after_advances(session, cid, [pay], told, done=False) == []
        assert after_advances(session, cid, [pay], "A stranger pays you.", done=False) == [pay]
        for _ in range(9):
            add_event(session, cid, "player_action", {})
        assert after_advances(session, cid, [pay], told, done=False) == [pay]


def test_nobody_pays_the_whole_job_before_it_is_done(engine) -> None:
    """ "Pocketing the gold, you step outside", and not one floorboard has been looked under."""
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        pay = f"{offer['pay']} gp"
        told = f"{offer['who']} looks at you. Pocketing the {offer['pay']} gold, you step outside."
        assert after_advances(session, cid, ["lamp", pay], told, done=False) == ["lamp"]
        lines = [one.content for one in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any("pays when it's done" in line for line in lines)
        # Nothing was paid, so the pay is still to come.
        assert after_advances(session, cid, [pay], "A purse.", done=True) == [pay]


def test_the_one_you_went_to_see_is_the_one_who_answers(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        finish_quest(session, session.get(Campaign, cid), quest, "The rats are dead.")
        go = f"I go back to {offer['who']} and report on the job."
        assert collect(session, cid, "The road is long and wet.", go) == []
        assert collect(session, cid, 'The door opens. "You did it!"', go) != []


class _Doubter:
    """Closes the job, and has second thoughts when asked again."""

    utility_model = "helper"

    def __init__(self, title: str, true_now: bool, left: str = "") -> None:
        self.title, self.true_now, self.left, self.asked = title, true_now, left, 0
        self.got: list[str] = []

    async def chat_structured(self, _system, user, response_model, **_kwargs):
        if response_model is ComeTrueOutput:
            self.asked += 1
            assert "The miners are trapped behind the rocks." in user
            return ComeTrueOutput(still_to_do=self.left, true_now=self.true_now)
        return WorldUpdateOutput(
            location="Mine",
            objective="o",
            summary="s",
            choices=["Dig."],
            quest_completed=self.title,
            hero_got=self.got,
        )


def test_a_job_isnt_done_when_its_goal_is_first_in_sight(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        told = "The miners are trapped behind the rocks."

        def look(model: _Doubter):
            world = build_campaign_context(session, cid, turn_limit=5).world
            return asyncio.run(analyse_world_update(model, told, world, action="I look."))

        doubt = _Doubter(offer["title"], False, "dig the miners out")
        update = look(doubt)
        assert update.quest_completed == "" and update.quest_not_yet == offer["title"]
        assert update.objective == "Dig the miners out" and doubt.asked == 1
        assert look(_Doubter(offer["title"], True)).quest_completed == offer["title"]
        # A quest that isn't a job is taken at its word.
        other = _Doubter("Find the lost bell", False)
        assert look(other).quest_completed == "Find the lost bell" and other.asked == 0
        # Whoever hired you counts out the money: that says it too, if it's so.
        paid = f"{offer['who']} nods. The miners are trapped behind the rocks."
        silent = _Doubter("", True)
        silent.got = [f"{offer['pay']} gp"]
        world = build_campaign_context(session, cid, turn_limit=5).world
        done = asyncio.run(analyse_world_update(silent, paid, world, action="It's done."))
        assert done.quest_completed == offer["title"] and silent.asked == 1
        # And after two refusals the story's word is good enough.
        for _ in range(2):
            add_event(session, cid, "job_not_done", {"title": offer["title"]})
        session.commit()
        stubborn = _Doubter(offer["title"], False)
        assert look(stubborn).quest_completed == offer["title"] and stubborn.asked == 0


@pytest.mark.parametrize(("place", "work"), [
    ("Lantern Street", True), ("the last house on Lantern Street", True), ("The Old Playhouse", True),
    ("Harbor docks", True), ("the quarry road", False), ("A dark forest", False), ("a cave", False),
    ("Ruined street of a dead city", False), ("an abandoned farmhouse", False),
    ("The Dead Rat tavern", True),
])  # fmt: skip
def test_a_street_is_in_town(engine, place: str, work: bool) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _in(session, cid, place)
        assert jobs_view(session, cid)["in_town"] is work


def test_nobody_hires_you_for_a_ghost_that_is_gone(engine) -> None:
    from dndllm26.game.jobs import _same_trouble

    ghost = {"title": "The Ghost Wants a Part"}
    assert _same_trouble(ghost, "Banish the ghost")
    assert not _same_trouble(ghost, "Clear the mill")
    assert not _same_trouble({"title": "Two Farms and a Ditch"}, "Banish the ghost")


def test_whoever_hires_you_does_not_give_the_ending_away(engine) -> None:
    from dndllm26.game.jobs import for_the_gm

    with Session(engine) as session:
        campaign_id = _town(session)
        offer = jobs_view(session, campaign_id)["offers"][0]
        take_job(session, campaign_id, offer["key"])
        twist = open_jobs(session, campaign_id)[0]["twist"]
        assert twist not in for_the_gm(session, campaign_id)[0]
        assert "nobody here knows" in for_the_gm(session, campaign_id)[0]
        session.add(Turn(campaign_id=campaign_id, speaker="DM", content="They tell you of it."))
        session.commit()
        assert twist in for_the_gm(session, campaign_id)[0]
        # Asked straight out, the one who pays knows no more than on the first day.
        asks = f"I ask {offer['who']} who could be behind it."
        session.add(Turn(campaign_id=campaign_id, speaker="Player", content=asks))
        session.commit()
        assert twist not in for_the_gm(session, campaign_id)[0]


def test_what_comes_up_on_the_job_is_a_step_of_it(engine) -> None:
    from dndllm26.game.play import _track_quests
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        spot = take_job(session, cid, offer["key"])["spot"]
        for place, titles in ((spot.title(), 0), ("Grand Bazaar", 1)):
            update = WorldUpdate(location=place, objective="", summary="", choices=(), npcs=(),
                                 quest_started="Confront Ral", quest_objective="Have it out with Ral.")  # fmt: skip
            _track_quests(session, cid, update, "He gives you a note with an address on it.")
            session.flush()
            found = session.exec(select(Quest).where(Quest.title == "Confront Ral")).all()
            assert len(found) == titles, place


@pytest.mark.parametrize("key", ["letter", "crate", "ring"])
def test_what_is_to_be_carried_is_put_in_the_hero_s_hands(engine, key: str) -> None:
    import random

    from dndllm26.game import jobs

    with Session(engine) as session:
        cid = _town(session, level=5)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        offer = jobs._offer(BY_KEY[key], [hero], random.Random(2))
        thing = BY_KEY[key].gives
        note = jobs.give(session, cid, offer, milestone=1)
        session.commit()
        session.refresh(hero)
        assert thing in json.loads(hero.inventory_json) and thing in note
        assert f"carries the {thing}" in jobs.for_the_gm(session, cid)[0]
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        finish_quest(session, session.get(Campaign, cid), quest, "It is done.")
        session.commit()
        session.refresh(hero)
        assert thing not in json.loads(hero.inventory_json)


def test_whom_you_go_to_see_is_not_where_you_are(engine) -> None:
    from dndllm26.db.models import NpcMemory
    from dndllm26.game.places import not_a_person

    with Session(engine) as session:
        cid = _town(session)
        for told, place in (
            ("Runa Skarsgate looks up from her ledger.", "Grand Bazaar"),
            ("You lay the ring in the dry fountain.", "Dead Garden"),
        ):
            session.add(Turn(campaign_id=cid, speaker="DM", content=told))
            session.commit()
            add_event(session, cid, "choices_updated", {"location": place})
            session.commit()
        session.add(NpcMemory(campaign_id=cid, name="Runa Skarsgate"))
        session.add(NpcMemory(campaign_id=cid, name="Old Tom"))
        session.commit()
        assert not_a_person(session, cid, "Runa Skarsgate") == "Grand Bazaar"
        assert not_a_person(session, cid, "Old Tom") == "Old Tom's place"
        assert not_a_person(session, cid, "Dead Garden") == "Dead Garden"


def test_a_chore_is_over_when_it_is_done() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _chore_done

    chore = "Clean Up: Help Elara clean up the inn and make sure nothing is missing."
    world = WorldSnapshot(
        "Elara's Inn", "", "", (), active_quests=("Confront Ral: Have it out with Ral.", chore)
    )
    move = "I sweep the floor with Elara."
    assert (
        _chore_done(world, move, "Elara nods. You finish your tasks and the inn shines.") == chore
    )
    assert _chore_done(world, move, "Elara nods. There is still a lot to do in the inn.") == ""
    assert _chore_done(world, "I walk on.", "You finish your apple.") == ""
    assert _chore_done(world, move, '"You finish your tasks first," says Elara of the inn.') == ""


def test_a_place_that_was_looked_into_is_done() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _chore_done

    quests = (
        "Investigate the wreck: See what lies there.",
        "Investigate the boulder: Look at the scratches.",
    )
    world = WorldSnapshot("Wrecked ship", "", "", (), active_quests=quests)
    move = "I walk around the hull slowly and look for anything the others have missed."
    found = "You pull the lever and the hull groans, revealing a compartment. Inside you find chests full of coins."
    assert _chore_done(world, move, found) == quests[0]
    assert _chore_done(world, move, "The hull is wet and the gulls laugh.") == ""
    assert (
        _chore_done(world, "I go for a walk.", "You discover that the boulder has a door in it.")
        == quests[1]
    )


def test_a_quest_has_a_name() -> None:
    from dndllm26.game.world import _real_quest

    for title, real in ((",", ""), ("...", ""), ("The Key", "The Key"), ("Ω", "")):
        reply = WorldUpdateOutput(
            location="Harbor", objective="o", summary="s", choices=[], quest_started=title
        )
        assert _real_quest(reply) == real


def test_done_takes_something_to_show_for_it() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _come_true

    class Kind:
        utility_model = "helper"

        def __init__(self, shown: str) -> None:
            self.shown = shown

        async def chat_structured(self, _system, user, _model, **_kwargs):
            assert "copied exactly" in user
            return ComeTrueOutput(shown_by=self.shown, still_to_do="nothing", true_now=True)

    world = WorldSnapshot("Camp", "", "", ())
    told = "The gladiator steps aside, allowing you to pass."
    for shown, done in (
        ("nowhere", False),
        ("Nowhere.", False),
        ("She rides away for good.", True),
        ("", True),
    ):
        found = asyncio.run(_come_true(Kind(shown), "she is gone", world, told))  # type: ignore[arg-type]
        assert found[0] is done, shown


@pytest.mark.parametrize(
    ("action", "here"),
    [
        ("I go back to Marta Quill and tell her it's done.", True),
        ('"It is done, Marta."', True),
        ("I ask Marta for my money.", True),
        ('I sit by the fire. "Marta Quill offers 640 gold to be rid of you, Annis."', False),
        ("Annis, Marta doesn't want you dead.", False),
    ],
)
def test_who_is_spoken_of_is_not_there_to_pay(action: str, here: bool) -> None:
    assert _here("Marta Quill", '"I understand," she says quietly.', action) is here


def test_two_claims_long_ago_prove_nothing(engine) -> None:
    from dndllm26.game.jobs import claimed_twice

    with Session(engine) as session:
        cid = _town(session)
        for _ in range(2):
            add_event(session, cid, "player_action", {})
            add_event(session, cid, "job_not_done", {"title": "Wanted: Red Annis"})
        session.commit()
        assert claimed_twice(session, cid) == ("Wanted: Red Annis",)
        for _ in range(8):
            add_event(session, cid, "player_action", {})
        session.commit()
        assert claimed_twice(session, cid) == ()


def test_one_place_under_two_names() -> None:
    from dndllm26.game.places import same_place

    assert same_place("Cistern under market", "the cistern under the market")
    assert same_place("Charcoal Burners Camp", "the charcoal burners' camp")
    assert same_place("The old tiltyard", "Tiltyard")
    assert not same_place("Market", "the cistern under the market")
    assert not same_place("Harbor", "Dead Garden") and not same_place("", "the inn")


def test_a_recipe_of_hers_is_not_her(engine) -> None:
    told = (
        "You feel a sense of satisfaction knowing that Ysolde Crane’s recipe will soon be restored."
    )
    assert not _here("Ysolde Crane", told)
    assert _here("Ysolde Crane", "Ysolde Crane’s eyes widen as you put it on the counter.")
    assert _here("Ysolde Crane", "Ysolde takes the paper.")


def test_what_has_to_happen_names_who_it_has_to_happen_to(engine) -> None:
    import random

    from dndllm26.game import jobs

    with Session(engine) as session:
        cid = _town(session, level=5)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        for key, done in (("recipe", "{who} has the recipe"), ("wreck", "{who} has the ship's chest"),
                          ("outlaw", "Red Annis is handed to {who} or will never be seen here again"),
                          ("strongbox", "the strongbox is back with {who}"),
                          ("marsh", "two handfuls of moonwort are in {who}'s hands"),
                          ("brother", "the hero has found Osk and {who} knows what became of him")):  # fmt: skip
            offer = jobs._offer(BY_KEY[key], [hero], random.Random(3))
            assert offer["done"] == done.format(who=offer["who"]), key


def test_a_job_from_last_week_s_board_can_still_be_had(engine) -> None:
    from dndllm26.game import jobs
    from dndllm26.game.clock import current_time, sleep_until_morning
    from dndllm26.game.play import prepare_action

    with Session(engine) as session:
        cid = _town(session, level=5)
        old = jobs_view(session, cid)["offers"]
        for _ in range(9):
            sleep_until_morning(session, cid)
        session.commit()
        new = {one["key"] for one in jobs_view(session, cid)["offers"]}
        gone = next(one for one in old if one["key"] not in new)
        assert any(one["key"] == gone["key"] for one in jobs.earlier(session, cid))
        asked = f"I take the job {gone['title']} from {gone['who']}, and ask what I need to know."
        ready = prepare_action(session, campaign_id=cid, idempotency_key="late", action=asked)
        assert [one["title"] for one in open_jobs(session, cid)] == [gone["title"]]
        assert "The move closes a deal" in ready.context.world.just_played
        assert current_time(session, cid)[0] == 10


def test_a_job_nobody_has_seen_isnt_there(engine) -> None:
    from dndllm26.game import jobs

    with Session(engine) as session:
        cid = _town(session, level=5)
        assert jobs.earlier(session, cid) == []  # it's the first day


def test_asked_about_the_tax_collector_the_gm_knows_that_job() -> None:
    from dndllm26.game.jobs import work_line

    offers = tuple(
        (who, title, f"{who}, a reeve, offers a job, \"{title}\"") for who, title in (
            ("Hesper Moss", "Nobody Sleeps There"), ("Thora Millway", "The Proving Room"),
            ("Brock Larkin", "A Toll Nobody Voted For"), ("Tilda Brand", "Nobody Likes a Tax Collector"),
        )
    )  # fmt: skip
    asked = "I look at the notice board again: is there anything about a tax collector?"
    assert "Tilda Brand" in work_line(asked, offers) and "Hesper" not in work_line(asked, offers)
    board = work_line("I read the notice board.", offers)
    assert all(who in board for who, *_rest in offers)
    assert work_line("Nobody sleeps on the bench there.", offers) == ""


KELLEN = "Kellen draws his sword and steps between you and the door. “Hand over the bag.”"


def test_the_man_behind_it_fights_under_his_own_name(engine) -> None:
    from dndllm26.game.combat import _combatants, assess_combat, enemy_key, start_encounter

    move = '"No." I draw my rapier and attack Kellen.'
    said = assess_combat(move, model_enemy_keys=["bandit"], context_text=KELLEN)
    assert said.starts and said.display_names == ("Kellen",)
    assert assess_combat(move, model_enemy_keys=["bandit"], context_text="").display_names == ()
    with Session(engine) as session:
        cid = _town(session, level=12)
        party = jobs._party(session, cid)
        give(session, cid, _offer(BY_KEY["taxes"], party, random.Random(1)), milestone=1)
        session.commit()
        foes = open_jobs(session, cid)[0]["foes"]
        assert "gladiator" in foes
        # Somebody the hero knew before is nobody's hired sword.
        assert jobs.foes_of_the_job(session, cid, ["bandit"], ["Kellen"]) == ["bandit"]
        session.add(Turn(campaign_id=cid, speaker="DM", content=KELLEN))
        session.commit()
        fight = start_encounter(session, cid, said.enemy_keys, said.display_names)
        foe = next(one for one in _combatants(session, fight.id) if one.side == "enemy")
        assert foe.name == "Kellen" and enemy_key(foe) == "gladiator"


def test_a_bandit_on_the_road_stays_a_bandit(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=12)
        party = jobs._party(session, cid)
        give(session, cid, _offer(BY_KEY["taxes"], party, random.Random(1)), milestone=1)
        session.add(Turn(campaign_id=cid, speaker="DM", content="A Bandit jumps out."))
        session.commit()
        for names in ((), ("Bandit",), ("Opponent",), ("closest guard",)):
            assert jobs.foes_of_the_job(session, cid, ["bandit"], names) == ["bandit"]
        assert jobs.foes_of_the_job(session, cid, ["wolf"], ["Greyback"]) == ["wolf"]


def test_nobody_with_work_is_called_like_somebody_with_a_business() -> None:
    from dndllm26.game.holdings import HOLDINGS
    from dndllm26.game.job_list import MEN, WOMEN
    from dndllm26.game.jobs import names_in
    from dndllm26.game.ventures import VENTURES

    rich = {part for one in (*HOLDINGS, *VENTURES) for part in names_in(one.who)}
    assert not {part for who in WOMEN + MEN for part in names_in(who)} & rich


def test_a_glad_client_may_mean_that_its_done() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _client_is_glad

    salt = ("Trouble at The Salt Pans: Isolde Marsh, a salt boiler, pays the hero 275 gp when the cause of the "
            "trouble is found and dealt with. Where: the salt pans at low tide. The secret: rust.")  # fmt: skip
    world = WorldSnapshot("The Salt Pans", "", "", (), jobs=(salt,))
    pulls = "I help Brock pull the chain out of the inlet and tell Isolde that the salt will be white again."
    told = "Isolde Marsh greets you with relief. “Thank you, Cora. The salt will be white again.”"
    assert _client_is_glad(world, pulls, told) == "Trouble at The Salt Pans"
    assert _client_is_glad(world, "I ask her what she saw.", told) == ""
    assert _client_is_glad(world, pulls, "The chain comes out. Brock nods.") == ""
    # Twice not believed is no reason never to look again.
    tired = WorldSnapshot("x", "", "", (), jobs=(salt,), claimed_done=("Trouble at The Salt Pans",))
    assert _client_is_glad(tired, pulls, told) == "Trouble at The Salt Pans"


def test_a_meeting_is_over_when_they_have_met() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _met

    quest = "Meeting Lucan Bright: Lucan offers a well-paid job."
    world = WorldSnapshot(
        "Counting House", "", "", (), active_quests=("Find the bell: Find it.", quest)
    )
    there = "Lucan stands by the entrance. “Cora,” he greets you."
    assert _met(world, "Then I go and see Lucan Bright.", there) == "Meeting Lucan Bright"
    judge = WorldSnapshot("City Hall", "", "", (), active_quests=("Meeting the Magistrate",))
    up = "The magistrate looks up from his desk. “Ah, Cora.”"
    assert _met(judge, "I go up to the magistrate.", up) == "Meeting the Magistrate"
    assert _met(judge, "I go to City Hall.", up) == ""
    assert _met(world, "I open my letters.", "One is from Lucan Bright. " + there) == ""
    assert _met(world, "I ask Emeric about Lucan.", "“Lucan pays well,” says Emeric.") == ""


def test_help_for_the_client_ends_with_the_job(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        same = Quest(campaign_id=cid, title=f"Help {offer['who']}", objective="Find out why.")
        other = Quest(campaign_id=cid, title=f"Help {offer['who']} marry", objective="A wedding.")
        session.add_all([same, other])
        session.commit()
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        finish_quest(session, session.get(Campaign, cid), quest, "Done.")
        session.commit()
        assert same.status == "complete" and other.status == "active"


def test_the_gm_knows_what_is_over(engine) -> None:
    """The magistrate wanted the red salt looked into, two days after it was white again."""
    with Session(engine) as session:
        cid = _town(session)
        world = build_campaign_context(session, cid, turn_limit=5)
        assert "Done already" not in build_dm_prompt(world, "I look around.", [])[1]
        for title, what in (
            ("Trouble at The Salt Pans", "Find out why the salt comes out red."),
            ("Blank", ""),
        ):
            quest = Quest(campaign_id=cid, title=title, objective=what or title)
            session.add(quest)
            session.flush()
            finish_quest(session, session.get(Campaign, cid), quest, "Done.")
        session.commit()
        prompt = build_dm_prompt(
            build_campaign_context(session, cid, turn_limit=5), "I look around.", []
        )[1]
        assert (
            "Done already, by the hero: Blank; Trouble at The Salt Pans (Find out why the salt comes out red)."
            in prompt
        )


def test_what_the_player_says_has_been_heard(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        world = build_campaign_context(session, cid, turn_limit=5)
        said = build_dm_prompt(world, 'I knock. "Arlo? You put a lock on my shop. Why?"', [])[1]
        assert "Nobody asks what brings the hero here" in said
        assert "Nobody asks" not in build_dm_prompt(world, "I knock at Arlo's door.", [])[1]


def test_a_confession_may_be_the_end_of_it() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _chore_done

    world = WorldSnapshot("Docks", "", "", (), active_quests=("Investigate Brin's claim",))
    told = "Brin surrenders the key and confesses to being paid to claim ownership."
    assert _chore_done(world, "This is a forgery, Brin.", told) == "Investigate Brin's claim"
    assert _chore_done(world, "I greet Brin.", "Brin nods. The claim is old.") == ""


def test_tell_me_who_paid_you_is_a_question() -> None:
    from dndllm26.game.prompts import _asks_line

    assert "tell me who paid you" in _asks_line(
        '"Give me the key and tell me who paid you, or else."'
    )
    assert _asks_line("I tell him who I am.") == ""


def test_the_next_step_of_a_quest() -> None:
    from dndllm26.game.world import _next_step

    assert _next_step("Investigate the boulder") == "Investigate the boulder."
    assert _next_step("Meeting the Magistrate") == "Go and see the Magistrate."
    assert _next_step("The Red Salt") == "Ask who can help with “The Red Salt”."


def test_nobody_owes_what_the_story_has_paid(engine) -> None:
    """ "...earning the 10,000 gold pieces from Orsolya", who wasn't there: 10,000 in the purse, and as
    much owed on top of it."""
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        add_event(session, cid, "inventory_changed", {"gained": [f"{offer['pay']} gp"], "lost": []})
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        finish_quest(
            session, session.get(Campaign, cid), quest, "You have done it, and earned your pay."
        )
        session.commit()
        assert jobs_view(session, cid)["owed"] == []


def test_the_right_door_has_the_secret_behind_it(engine) -> None:
    """The real clerk was locked in his own office, and the hero, who picked that lock, found it empty."""
    from dndllm26.game.holdings import TROUBLE, mend, owned
    from dndllm26.game.jobs import for_the_gm
    from dndllm26.game.prompts import truth_line

    with Session(engine) as session:
        cid = _town(session)
        for title in ("Dorn's Mine", "Dorn's Old Mine", "Dorn's Gold Mine", "Dorn's Copper Mine"):
            bought = {"key": f"own:{title}", "title": title, "price": 900, "who": "Emeric Voss"}
            add_event(session, cid, "holding_bought", bought)
            place = next(each for each, _bad in owned(session, cid) if each.title == title)
            if "ledger" in place.trouble:
                break
        add_event(session, cid, TROUBLE, {"key": place.key})
        session.flush()
        mend(session, cid, place.key, in_person=True, in_a_move=True)
        jobs = for_the_gm(session, cid)
        door = "I go to City Hall, and pick the lock of the office of dues to see who is inside."
        assert "the real one is locked in his own office" in truth_line(door, jobs)
        assert truth_line(door, jobs, won=True) and not truth_line(door, jobs, won=False)
        assert (
            truth_line("I buy a pie.", jobs)
            == ""
            == truth_line("I climb the wall.", jobs, won=True)
        )
        assert truth_line("I watch the man with the ledger.", jobs, won=True)
        assert truth_line("I greet the man with the ledger.", jobs) == ""


def test_a_settled_matter_is_a_reason_to_ask() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _job_is_settled

    mine = ("Trouble at Dorn's Mine: Emeric Voss, who minds the place, pays the hero 600 gp when the trouble there is "
            "over. Where: Dorn's Mine. The secret: the clerk.")  # fmt: skip
    told = "He counts out the gold and leaves with the guards. With the matter resolved, you see the clerk home."
    assert (
        _job_is_settled(WorldSnapshot("Dorn's Mine", "", "", (), jobs=(mine,)), told)
        == "Trouble at Dorn's Mine"
    )
    assert _job_is_settled(WorldSnapshot("City Hall", "", "", (), jobs=(mine,)), told) == ""
    assert (
        _job_is_settled(WorldSnapshot("Dorn's Mine", "", "", (), jobs=(mine,)), "He leaves.") == ""
    )


def test_freeing_the_clerk_is_a_step_of_the_job() -> None:
    from dndllm26.game.play import _a_step_of

    job = Quest(campaign_id=1, title="Trouble at Dorn's Mine", objective="See to it.")
    about = "A man with a ledger says there are nine years of dues to pay. The real clerk is locked in his office."
    assert _a_step_of(job, "Rescue the clerk of dues", "Free him.", job=True, about=about)
    assert not _a_step_of(job, "Rescue Sildar", "Free him.", job=True, about=about)


def test_an_open_chest_ends_a_treasure_hunt_and_nothing_else() -> None:
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import _chore_done

    hunt = "Investigate the wreck: Find the buried treasure near the wrecked ship."
    ghost = "Investigate the ghost: Find out who haunts the wrecked ship."
    world = WorldSnapshot(
        current_location="wrecked ship", active_objective="", scene_summary="", choices=(), facts=(),
        npcs=(), quest_aims=(hunt, ghost),
    )  # fmt: skip
    move = "I disarm the trap, then open the rusted chest."
    told = "The trap clicks. The chest opens, revealing a gleaming pile of gold coins."
    assert _chore_done(world, move, told) == hunt
    assert _chore_done(world, move, "The chest is empty but for a dead crab.") == ""


@pytest.mark.parametrize(
    ("who", "text", "yes"),
    [
        ("Edric Voss", "Elara Voss’s eyes widen as you mention the bank.", False),
        ("Edric Voss", "Mr. Voss has a crooked tower. Voss coughs.", True),
        ("Edric Voss", "Edric looks up.", True),
        ("Edric Voss", "Edric Voss looks up.", True),
        ("Edric Voss", "Deal, Mr. Stonecut. Twenty thousand for the gemstones.", False),
        ("Elara Voss", "i ask voss about the bank", True),
        ("Elara Voss", "Find Voss for me.", True),
    ],
)
def test_two_people_called_voss(who: str, text: str, yes: bool) -> None:
    from dndllm26.game.jobs import is_called

    assert is_called(who, text) is yes


def test_a_notice_pays_more_for_them_alive(engine) -> None:
    from dndllm26.db.models import Combatant, Encounter
    from dndllm26.game.jobs import _pay, brought_in_alive

    notices = [job for job in BY_KEY.values() if job.alive]
    assert len(notices) >= 7 and all(
        job.foe and "alf as much again" in job.pitch for job in notices
    )
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        fight = Encounter(campaign_id=cid, name="Fight", status="victory")
        session.add(fight)
        session.flush()
        job = {
            "key": "wanted_meg",
            "title": "Wanted: Sweet Meg Larkrise",
            "who": "Ines Valdry",
            "pay": 100,
        }
        foe = Combatant(
            encounter_id=fight.id, name="Sweet Meg Larkrise", side="enemy", lane="front", initiative=1,
            max_hp=9, current_hp=0, armor_class=12, defeated=True, resources_json='{"enemy_key": "bandit_captain"}',
        )  # fmt: skip
        session.add(foe)
        session.commit()
        assert brought_in_alive(session, cid, job) == ""
        foe.resources_json = '{"enemy_key": "bandit_captain", "knocked_out": true}'
        session.add(foe)
        session.commit()
        assert brought_in_alive(session, cid, job) == "Sweet Meg Larkrise"
        assert "150 gp" in _pay(session, cid, job) and "is alive" in _pay(session, cid, job)
        assert brought_in_alive(session, cid, {**job, "key": "outlaw"}) == ""


def test_the_baker_isnt_the_demon_in_his_oven(engine) -> None:
    """Maldon stood in front of his oven, and when it came to blows he was the least of demons."""
    with Session(engine) as session:
        cid = _town(session, level=2)
        party = jobs._party(session, cid)
        offer = {
            **_offer(BY_KEY["chimney"], party, random.Random(1)),
            "foes": "1 dretch",
            "spot": "the baker's oldest oven",
        }
        give(session, cid, offer, milestone=1)
        session.commit()
        session.add(
            Turn(
                campaign_id=cid, speaker="DM", content="Maldon, the baker, looks up from his work."
            )
        )
        session.commit()
        assert jobs.foes_of_the_job(session, cid, ["bandit"], ["Maldon"]) == ["bandit"]
        # And he knows why the hero is there.
        (told,) = jobs.for_the_gm(session, cid)
        assert "lets them look and work" in told and offer["who"] in told


def test_a_lair_has_nobody_who_lets_the_hero_in(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=2)
        offer = {
            **_offer(BY_KEY["chimney"], jobs._party(session, cid), random.Random(1)),
            "foes": "3 wolves",
            "spot": "the ravine",
        }
        give(session, cid, offer, milestone=1)
        session.commit()
        assert "lets them look and work" not in jobs.for_the_gm(session, cid)[0]


def test_nobody_holds_the_door_for_a_thief() -> None:
    from dndllm26.game.jobs import _let_in

    job = {"who": "Wilmot", "foes": "", "spot": "a bakery across the square"}
    assert _let_in({**job, "key": "recipe"}) == "" == _let_in({**job, "key": "wanted_meg"})
    assert "Wilmot" in _let_in({**job, "key": "choir"})


def test_a_job_comes_to_an_end(engine) -> None:
    """Eighteen moves at the right place, and nothing to finish it with."""
    with Session(engine) as session:
        cid = _town(session, level=2)
        offer = {
            **_offer(BY_KEY["choir"], jobs._party(session, cid), random.Random(1)),
            "spot": "the choir loft",
        }
        give(session, cid, offer, milestone=1)
        for number in range(8):
            assert "time for the end" not in jobs.for_the_gm(session, cid)[0], number
            add_event(
                session, cid, "choices_updated", {"location": "The Choir Loft", "choices": []}
            )
            session.commit()
        assert "time for the end" in jobs.for_the_gm(session, cid)[0]
        add_event(session, cid, "choices_updated", {"location": "The Market", "choices": []})
        session.commit()
        assert "time for the end" not in jobs.for_the_gm(session, cid)[0]

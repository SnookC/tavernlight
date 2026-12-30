"""The GM, not the player, opens and completes quests; milestones level the party up."""

from __future__ import annotations


import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, CampaignOpening, Character, Quest, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def _ready(session: Session) -> int:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _turn(
    session: Session, campaign_id: int, key: str, told: str = "Story.", **changes: str
) -> None:
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=key,
        action="Act.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    update = WorldUpdate(
        location="Road", objective="Go on", summary="Things happen.", choices=("Go on.",), **changes
    )
    persist_narrative(session, request_id=action.request_id, dm_text=told, world_update=update)
    session.commit()


def _quests(session: Session, campaign_id: int) -> list[tuple[str, str]]:
    return [
        (quest.title, quest.status)
        for quest in session.exec(
            select(Quest).where(Quest.campaign_id == campaign_id).order_by(Quest.id)
        ).all()
    ]


def test_the_story_opens_a_new_quest_once(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(
            session,
            campaign_id,
            "q-0001",
            quest_started="Rescue Sildar",
            quest_objective="Free Sildar from the goblins.",
        )
        _turn(session, campaign_id, "q-0002", quest_started="Rescue Sildar Hallwinter")
        assert _quests(session, campaign_id) == [
            ("Answer the opening call", "active"),
            ("Rescue Sildar", "active"),
        ]
        notes = [
            turn.content
            for turn in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert any("New quest: Rescue Sildar" in note for note in notes)


def test_finishing_a_quest_awards_a_milestone_and_levels_up(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
        hp_before = hero.max_hp
        _turn(session, campaign_id, "c-0001", quest_completed="answer the opening call")
        session.refresh(hero)
        campaign = session.get(Campaign, campaign_id)
        assert _quests(session, campaign_id) == [("Answer the opening call", "complete")]
        assert campaign.milestone_points == 1
        assert hero.level == 2 and hero.max_hp > hp_before
        notes = " ".join(
            turn.content
            for turn in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        )
        assert "Quest completed: Answer the opening call" in notes and "reaches level 2" in notes


def test_a_quest_name_that_matches_nothing_completes_nothing(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "n-0001", quest_completed="Slay the tarrasque")
        assert _quests(session, campaign_id) == [("Answer the opening call", "active")]
        assert session.get(Campaign, campaign_id).milestone_points == 0


def test_the_gm_and_helper_know_the_active_quests(engine) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, _ready(session), turn_limit=10)
    assert context.world.active_quests == ("Answer the opening call",)
    _system, story = build_dm_prompt(context, "Look around.", [])
    assert "Active quests: Answer the opening call" in story
    _system, helper = build_world_update_messages("You find the goblin camp.", context.world)
    assert (
        "quest_completed" in helper
        and "quest_started" in helper
        and "Answer the opening call" in helper
    )


def test_finishing_an_adventure_chapter_is_a_milestone_once(engine) -> None:
    from tests.game.test_adventure_play import _adventure
    from tests.game.party import roster_hero
    from dndllm26.game.campaigns import create_campaign

    with Session(engine) as session:
        hero = roster_hero(session, "Mira Voss")
        campaign = create_campaign(
            session,
            title="P",
            setting="S",
            tone="T",
            protagonist_id=hero.id,
            companion_ids=[],
            lore_document_ids=[],
            adventure_document_id=_adventure(session),
        )
        session.commit()
        opening = session.exec(
            select(CampaignOpening).where(CampaignOpening.campaign_id == campaign.id)
        ).one()
        opening.status = "complete"
        session.add(opening)
        session.commit()
        _turn(session, campaign.id, "a-0001", adventure_part="Phandalin")
        _turn(session, campaign.id, "a-0002", adventure_part="Goblin Arrows")
        _turn(session, campaign.id, "a-0003", adventure_part="Phandalin")
        assert session.get(Campaign, campaign.id).milestone_points == 1
        notes = " ".join(
            turn.content
            for turn in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        )
        assert "Chapter complete: Goblin Arrows" in notes


def test_a_quest_copied_from_the_scene_summary_is_ignored() -> None:
    import asyncio

    from dndllm26.game.schemas import WorldUpdateOutput
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import analyse_world_update

    class Filler:
        utility_model = "helper"

        async def chat_structured(self, *_args, **_kwargs):
            return WorldUpdateOutput(
                location="Road",
                objective="Go on",
                summary="A quiet moment passes.",
                choices=["Wait."],
                quest_started="A quiet moment passes.",
                quest_objective="A quiet moment passes.",
            )

    snapshot = WorldSnapshot(
        current_location="Road", active_objective="Go", scene_summary="", choices=()
    )
    result = asyncio.run(analyse_world_update(Filler(), "Quiet.", snapshot))  # type: ignore[arg-type]
    assert result.quest_started == ""


def test_at_most_one_new_quest_every_three_turns(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "f-0001", quest_started="Rescue Sildar")
        _turn(session, campaign_id, "f-0002", quest_started="Find Cragmaw Castle")
        _turn(session, campaign_id, "f-0003", quest_started="Help Sister Garaele")
        _turn(session, campaign_id, "f-0004", quest_started="Explore Wave Echo Cave")
        titles = [title for title, _status in _quests(session, campaign_id)]
        assert titles == ["Answer the opening call", "Rescue Sildar", "Explore Wave Echo Cave"]


def _echo(**fields: str):
    import asyncio

    from dndllm26.game.schemas import WorldUpdateOutput
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import analyse_world_update

    class Model:
        utility_model = "helper"

        async def chat_structured(self, *_args, **_kwargs):
            return WorldUpdateOutput(
                location="Road",
                objective="Go on",
                summary="Rain falls.",
                choices=["Wait."],
                **fields,
            )

    snapshot = WorldSnapshot(
        current_location="Road", active_objective="Go", scene_summary="", choices=()
    )
    return asyncio.run(analyse_world_update(Model(), "Quiet.", snapshot))  # type: ignore[arg-type]


def test_a_quest_started_and_completed_in_the_same_breath_is_an_echo() -> None:
    result = _echo(quest_started="Find the bell", quest_completed="Find the bell")
    assert result.quest_started == "" and result.quest_completed == ""


def test_a_whole_sentence_is_not_a_quest_title() -> None:
    long = "The hero decides to wait here quietly until the rain finally stops falling"
    assert _echo(quest_started=long).quest_started == ""
    assert _echo(quest_started="Rescue Sildar.").quest_started == "Rescue Sildar"


def test_a_new_quest_cannot_be_finished_the_turn_after_it_starts(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        for number in range(3):
            _turn(session, campaign_id, f"w-000{number}")
        _turn(session, campaign_id, "s-0001", quest_started="Find the bell")
        _turn(session, campaign_id, "s-0002", quest_completed="Find the bell")
        assert ("Find the bell", "active") in _quests(session, campaign_id)
        _turn(session, campaign_id, "s-0003", quest_completed="Find the bell")
        assert ("Find the bell", "complete") in _quests(session, campaign_id)


def test_text_copied_into_several_optional_fields_is_filler() -> None:
    result = _echo(
        quest_started="A quiet moment passes",
        quest_objective="A quiet moment passes.",
        inspiration_awarded="A quiet moment passes.",
        companion_left="A quiet moment passes.",
        adventure_part="A quiet moment passes.",
    )
    assert result.quest_started == ""
    assert result.inspiration_awarded == ""
    assert result.companion_left == ""
    assert result.adventure_part == ""


def test_real_values_survive_the_filler_check() -> None:
    result = _echo(quest_started="Rescue Sildar", inspiration_awarded="spared the goblin")
    assert result.quest_started == "Rescue Sildar"
    assert result.inspiration_awarded == "spared the goblin"


def test_an_objective_that_repeats_the_title_keeps_the_quest() -> None:
    result = _echo(quest_started="Rescue Sildar", quest_objective="Rescue Sildar")
    assert result.quest_started == "Rescue Sildar"


@pytest.mark.parametrize(("first", "second", "same"), [
    ("Investigate the ghost", "Banish the ghost", True),
    ("Find the missing miners", "Rescue the miners", True),
    ("Find the bell", "Find the bell-ringer's daughter", False),
    ("Investigate the ghost", "Investigate the mill", False),
    ("Solve the mystery", "Solve the riddle", False),
    ("Help", "Help", False),
])  # fmt: skip
def test_two_quests_about_one_thing_are_one(first: str, second: str, same: bool) -> None:
    from dndllm26.game.play import _same_subject

    assert _same_subject(first, second) is same


def test_a_second_quest_about_the_ghost_updates_the_first(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "g-1", quest_started="Investigate the ghost", quest_objective="Look.")
        for number in range(3):
            _turn(session, cid, f"g-w{number}")
        _turn(session, cid, "g-2", quest_started="Banish the ghost",
              quest_objective="Get rid of it for 160 gp.")  # fmt: skip
        titles = [title for title, _status in _quests(session, cid)]
        assert titles == ["Answer the opening call", "Investigate the ghost"]
        ghost = session.exec(select(Quest).where(Quest.title == "Investigate the ghost")).one()
        assert ghost.objective == "Get rid of it for 160 gp."


@pytest.mark.parametrize(
    "title", ["Sell the ancient map", "Manage Bertrand's stall", "Return to the inn"]
)
def test_errands_are_no_quests(engine, title: str) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "e-1", quest_started=title, quest_objective="Do it.")
        assert _quests(session, cid) == [("Answer the opening call", "active")]


def test_a_quest_without_a_name_goes_away(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        session.add(Quest(campaign_id=cid, title=",", objective=""))
        session.commit()
        _turn(session, cid, "comma", "The street is quiet.")
        assert "," not in session.exec(select(Quest.title).where(Quest.campaign_id == cid)).all()


def test_a_treasure_hunt_ends_with_the_treasure(engine) -> None:
    told = (
        "You dig where the X marks the spot on the map. The rain-soaked earth yields easily under your spade, and "
        "you uncover a small wooden chest. Inside, you find a pile of gold coins and a note."
    )
    with Session(engine) as session:
        cid = _ready(session)
        for title in ("Treasure Hunt", "Clean Up", "Find the Buried Gold"):
            session.add(Quest(campaign_id=cid, title=title, objective="Go on."))
        session.commit()
        _turn(
            session,
            cid,
            "nothing",
            "You dig all day and find a boot. The treasure chest is only a drawing.",
        )
        assert all(status == "active" for _title, status in _quests(session, cid))
        _turn(session, cid, "dig", told, items_gained=("gold coins",))
        over = [title for title, status in _quests(session, cid) if status == "complete"]
        assert over == ["Treasure Hunt"] or over == ["Find the Buried Gold"]


def test_a_hunt_that_began_a_move_ago_ends_with_the_chest(engine) -> None:
    """The chest was open and 58,000 gp were counted, and "Find the buried treasure" stayed open."""
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "map", "The map shows a chest under the sand near the wreck.",
              quest_started="Find the buried treasure", quest_objective="Dig it up.")  # fmt: skip
        assert ("Find the buried treasure", "active") in _quests(session, cid)
        _turn(session, cid, "dig", "You lift the lid. The chest is filled with gold coins and jewels.",
              items_gained=("gold coins", "jewels"))  # fmt: skip
        assert ("Find the buried treasure", "complete") in _quests(session, cid)


def test_an_old_errand_goes_with_the_new_day(engine) -> None:
    from dndllm26.db.models import Quest
    from dndllm26.game.clock import _set
    from tests.game.test_crafting import _hero

    with Session(engine) as session:
        cid, _ = _hero(session)
        for title in ("Discuss security measures", "Investigate the wreck", "Buy a Ship"):
            session.add(Quest(campaign_id=cid, title=title, objective="", status="active"))
        session.commit()
        _set(session, cid, 9, "morning")
        left = {
            one.title for one in session.exec(select(Quest).where(Quest.campaign_id == cid)).all()
        }
        assert (
            "Discuss security measures" not in left
            and {"Investigate the wreck", "Buy a Ship"} <= left
        )

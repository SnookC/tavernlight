"""The ready-made adventures: whole, playable at any level, and followed as they're played."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    Campaign,
    CampaignAdventure,
    Character,
    GameEvent,
    Quest,
    Turn,
    WorldState,
)
from dndllm26.game.adventure_store import (
    adventure_detail,
    adventure_snapshot,
    move_story_on,
    shelf,
    take_up_story,
)
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.combat import ENEMY_COSTS
from dndllm26.game.play import _track_adventure, _track_quests
from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages
from dndllm26.game.stories import STORIES, moods_of, story_of
from dndllm26.game.stories.shape import LADDERS, Foe, muster
from dndllm26.game.treasury import BY_NAME, identify
from dndllm26.main import create_app
from tests.game.party import make_party


def _update(part: str = "", on_plot: bool = False, **more):
    return SimpleNamespace(
        said="",
        adventure_part=part, on_plot=on_plot,
        **{"quest_completed": "", "quest_not_yet": "", "quest_failed": "", "quest_started": "",
           **more},
    )  # fmt: skip


# --- The stories themselves -----------------------------------------------------------------------


def test_the_stories_have_numbers_that_never_change() -> None:
    assert sorted(story.number for story in STORIES) == list(range(1, 31))
    told = [story.title for story in sorted(STORIES, key=lambda one: one.number)]
    assert told[:3] == ["The Shattered Gate", "Salt and Lanterns", "Mire of Whispers"]
    assert told[7] == "The Gilded Bazaar" and told[12:] == [
        "The Laughing Cure", "The Seventh Course", "The White Silence", "The City Under Glass",
        "The Wyrm's Ledger", "The Night Mail", "The Troll's Advocate", "A Vacancy in Hell",
        "Nobody Remembers Wednesday", "The Goose War", "The Door Behind the Ovens", "Seven Scarecrows", "A Crown for One Evening",
        "Number Eight", "Nobody Leaves Gannet Rock", "The Day-Before Island", "The Wolf They Made", "Seven Candles Down",
    ]  # fmt: skip
    assert STORIES[0].title == "The Shattered Gate" and story_of(-1) is STORIES[0]
    assert story_of(1) is None and story_of(-99) is None
    levels = [story.level for story in STORIES]
    assert levels == sorted(levels) and levels[0] == 1


def test_every_story_is_something_to_be_in_the_mood_for() -> None:
    for story in STORIES:
        moods = moods_of(story.number)
        assert 1 <= len(moods) <= 4, story.title
        assert ("First evening" in moods) is (story.level == 1), story.title


@pytest.mark.parametrize("story", STORIES, ids=lambda story: story.title)
def test_each_story_is_whole(story) -> None:
    titles = [part.title for part in story.parts]
    assert len(titles) == len(set(titles)) and 6 <= len(titles) <= 8
    assert len(story.blurb) <= 240 and len(story.setting) <= 300 and len(story.tone) <= 160
    *told, aftermath = story.parts
    assert not aftermath.foes and not aftermath.ends and aftermath.leads
    for part in told:
        assert part.ends and part.read and part.people and part.leads and part.checks, part.title
        assert part.foes and part.treasure and part.places, part.title
    for part in story.parts:
        assert len(part.goal) <= 120 and part.goal.endswith(".") and len(part.summary) <= 700
        for foe in part.foes:
            assert foe.ladder in LADDERS and (not foe.name or foe.boss), foe
        for person in part.people:
            assert " - " in person or person.startswith("The "), person


def test_the_magic_in_the_stories_is_magic_the_game_knows() -> None:
    """An item named in a story has to work once it's in a pack."""
    found = 0
    for story in STORIES:
        for part in story.parts:
            for line in part.treasure:
                known = [name for name in BY_NAME if name in line.casefold()]
                for name in known:
                    assert identify(name) is not None
                found += bool(known) or "+1 " in line
                for word in ("wand", "ring of", "cloak of", "boots of", "staff", "potion"):
                    if word in line.casefold():
                        assert known, line
    assert found > 40


# --- Fair fights ----------------------------------------------------------------------------------


def test_every_ladder_climbs_through_monsters_the_game_has() -> None:
    for name, ladder in LADDERS.items():
        assert all(key in ENEMIES for key in ladder), name
        costs = [ENEMY_COSTS.get(key, 1) for key in ladder]
        assert costs == sorted(costs) and costs[0] <= 2, name


@pytest.mark.parametrize("heads", [1, 3])
def test_foes_fit_the_party_at_every_level(heads) -> None:
    for name in LADDERS:
        for level in range(1, 21):
            levels = level * heads
            for boss in (False, True):
                key, count = muster(Foe(name, "", boss=boss), levels, heads)
                spent = ENEMY_COSTS.get(key, 1) * count
                assert spent <= max(levels, 2), (name, level, heads, key, count)
                assert count <= (1 if boss else 2 if heads == 1 else 4)


def test_foes_grow_with_the_party() -> None:
    assert muster(Foe("bones", ""), 1, 1) == ("skeleton", 1)
    assert muster(Foe("bones", ""), 3, 1) == ("skeleton", 2)
    assert muster(Foe("bones", "", boss=True), 5, 1) == ("wight", 1)
    assert muster(Foe("giants", "", boss=True), 14, 1)[0] == "cloud_giant"


# --- Played ---------------------------------------------------------------------------------------


def _playing(session: Session, number: int = 1) -> int:
    cid = make_party(session, companions=0)
    take_up_story(session, cid, number)
    return cid


def test_a_story_comes_to_a_campaign_already_being_played(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        quest = session.exec(select(Quest).where(Quest.title == "The Shattered Gate")).one()
        assert quest.status == "active" and quest.objective == STORIES[0].parts[0].goal
        seen = adventure_detail(session, cid)
        assert seen == {"book": "The Shattered Gate", "pull": "normal", "story": 1, "part": 1,
                        "parts": 7, "finished": False, "onward": ""}  # fmt: skip
        context = build_campaign_context(session, cid, turn_limit=10)
        prompt = build_dm_prompt(context, "I look around.", [])[1]
        assert "hasn't met this adventure yet" in prompt
        assert "Hobb Yarrow" in prompt and "1 x Skeleton [skeleton]" in prompt
        assert "Captain Marrek" not in prompt  # later parts stay out of it
        with pytest.raises(ConflictError, match="already playing"):
            take_up_story(session, cid, 1)
        # It keeps being offered until the hero bites.
        _track_adventure(session, cid, _update())
        assert session.get(CampaignAdventure, cid).turns_off_plot == -1
        _track_adventure(session, cid, _update(on_plot=True))
        assert session.get(CampaignAdventure, cid).turns_off_plot == 0
        _track_adventure(session, cid, _update())
        assert session.get(CampaignAdventure, cid).turns_off_plot == 1


def test_the_quest_and_the_milestones_follow_the_story(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        before = session.get(Campaign, cid).milestone_points
        _track_adventure(session, cid, _update("four keepers"))
        assert session.get(CampaignAdventure, cid).current_position == 1
        assert session.get(Campaign, cid).milestone_points == before + 1
        session.flush()
        quest = session.exec(select(Quest).where(Quest.title == "The Shattered Gate")).one()
        assert quest.objective == STORIES[0].parts[1].goal
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        assert state.active_objective == STORIES[0].parts[1].goal
        # The GM can't close the story's own quest by saying so.
        _track_quests(session, cid, _update(quest_completed="The Shattered Gate"))
        _track_quests(session, cid, _update(quest_failed="The Shattered Gate"))
        assert quest.status == "active"


def test_a_slip_of_the_model_cant_end_the_story(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        link = session.get(CampaignAdventure, cid)
        _track_adventure(session, cid, _update("What the City Owes"))
        assert link.current_position == 0
        _track_adventure(session, cid, _update("The Barracks Below"))
        assert link.current_position == 0
        _track_adventure(session, cid, _update("The Surveyor's Rooms"))
        assert link.current_position == 2


def test_turning_the_page_by_hand_to_the_end(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        for part in range(2, 8):
            assert move_story_on(session, cid)["part"] == part
        assert adventure_detail(session, cid)["finished"]
        quest = session.exec(select(Quest).where(Quest.title == "The Shattered Gate")).one()
        assert quest.status == "complete"
        said = [turn.content for turn in session.exec(select(Turn)).all()]
        assert any("has been told" in line for line in said)
        assert next(one for one in shelf(session) if one["number"] == 1)["finished"]
        with pytest.raises(ConflictError, match="already been told"):
            move_story_on(session, cid)
        snapshot = adventure_snapshot(session, cid)
        assert snapshot.aftermath
        context = build_campaign_context(session, cid, turn_limit=10)
        assert "this is its aftermath" in build_dm_prompt(context, "I rest.", [])[1]
        take_up_story(session, cid, 2)  # and on to the next
        assert adventure_detail(session, cid)["part"] == 1


def test_giving_up_the_quest_puts_the_adventure_down(engine) -> None:
    from dndllm26.game.progression import abandon_quest, complete_quest

    with Session(engine) as session:
        cid = _playing(session)
        quest = session.exec(select(Quest).where(Quest.title == "The Shattered Gate")).one()
        with pytest.raises(ConflictError, match="closes this one itself"):
            complete_quest(session, cid, quest.id)
        abandon_quest(session, cid, quest.id)
        assert adventure_detail(session, cid) is None and quest.status == "failed"
        take_up_story(session, cid, 1)  # and it can be picked up again
        assert adventure_detail(session, cid)["part"] == 1


def test_a_told_tale_is_a_deed(engine) -> None:
    from dndllm26.game.deeds import DEEDS

    with Session(engine) as session:
        cid = _playing(session)
        for _part in range(6):
            move_story_on(session, cid)
        earned = [
            json.loads(event.payload_json)
            for event in session.exec(
                select(GameEvent).where(GameEvent.event_type == "deed_earned")
            ).all()
        ]
        assert any("tale_told" in json.dumps(one) for one in earned)
        assert len({deed.id for deed in DEEDS}) == len(DEEDS)


def test_putting_one_down_for_another(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        take_up_story(session, cid, 3)
        quests = {quest.title: quest.status for quest in session.exec(select(Quest)).all()}
        assert quests["The Shattered Gate"] == "failed" and quests["Mire of Whispers"] == "active"


def test_the_tracker_is_told_how_to_tell(engine) -> None:
    with Session(engine) as session:
        cid = _playing(session)
        snapshot = adventure_snapshot(session, cid)
        prompt = build_world_update_messages("You see a stone.", adventure=snapshot)[1]
        assert "Sergeant Dunya Pell" in prompt and "over when the hero knows of the four" in prompt
        assert "Four Keepers" in prompt


def test_the_guide_stays_a_sensible_length(engine) -> None:
    """A small model has to hold it beside everything else."""
    from dndllm26.game.prompts import _adventure_block

    with Session(engine) as session:
        cid = make_party(session, companions=2)
        for hero in session.exec(select(Character)).all():
            hero.level = 9
        for story in STORIES:
            take_up_story(session, cid, story.number)
            link = session.get(CampaignAdventure, cid)
            for position in range(len(story.parts)):
                link.current_position = position
                session.add(link)
                session.flush()
                context = build_campaign_context(session, cid, turn_limit=2)
                assert len(_adventure_block(context)) < 4600, (story.title, position)


def test_through_the_api(settings) -> None:
    with TestClient(create_app(settings)) as client:
        listed = client.get("/api/stories").json()
        assert len(listed) == 30 and "secrets" not in json.dumps(listed)
        assert "Marrek" not in json.dumps(listed)
        hero = client.post("/api/heroes", json={"name": "Vex"}).json()
        made = client.post("/api/campaigns", json={
            "title": "The Shattered Gate", "setting": "x", "tone": "y",
            "protagonist_id": hero["id"], "adventure_story": 1,
        }).json()  # fmt: skip
        detail = client.get(f"/api/campaigns/{made['id']}").json()
        assert detail["adventure"]["part"] == 1 and detail["adventure"]["parts"] == 7
        assert [quest["title"] for quest in detail["quests"]] == ["The Shattered Gate"]
        assert detail["world_state"]["active_objective"].startswith("Find out why the oath-stone")
        on = client.post(f"/api/campaigns/{made['id']}/adventure/on").json()
        assert on["part"] == 2
        other = client.post(f"/api/campaigns/{made['id']}/adventure", json={"story": 2})
        assert other.json() == {"title": "Salt and Lanterns"}
        gone = client.post(f"/api/campaigns/{made['id']}/adventure", json={"story": 77})
        assert gone.status_code == 404

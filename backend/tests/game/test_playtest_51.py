"""What Cora ran into on the last days of the year."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game import charts, places
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.jobs import been_there, jobs_view, take_job
from dndllm26.game.offers import _buyer
from dndllm26.game.types import WorldSnapshot
from dndllm26.game.world import _client_pays, _errands
from tests.game.party import make_party, protagonist
from tests.game.test_jobs import _town


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


STATUE = (
    "The Founder Has Moved: Wat Pickering, a mayor, pays the hero 8000 gp when the statue stands still and Wat Pickering "
    "knows why. Where: the founder's tomb under the town hall. The secret: a golem."
)
TELLS = "I go upstairs and tell Mayor Wat Pickering the good news: the statue stands still again, and why."
PAID = (
    "Mayor Wat Pickering greets you warmly. “A gemstone, you say? Remarkable. I am grateful for your efforts.” He reaches into "
    "his desk and pulls out a pouch, which he opens to reveal a stack of gold coins. “Here is the reward you earned.”"
)


def _world(**more) -> WorldSnapshot:
    return WorldSnapshot("Town Hall", "", "", (), jobs=(STATUE,), **more)


def test_the_client_pays_when_the_hero_has_been_there() -> None:
    there = _world(been_there=("The Founder Has Moved",))
    assert _client_pays(there, TELLS, PAID) == "The Founder Has Moved"
    assert _client_pays(_world(), TELLS, PAID) == ""  # never went to look: that wants a second look
    assert _client_pays(there, "I ask him about the weather.", PAID) == ""
    later = "Wat Pickering nods. “Your reward? I'll hand you the gold as promised once the statue stands still.”"
    assert _client_pays(there, TELLS, later) == ""
    assert _client_pays(there, TELLS, "The clerk pulls out a pouch of gold. “As promised.”") == ""


def test_where_the_hero_has_been_for_a_job(session) -> None:
    cid = _town(session, 5)
    offer = jobs_view(session, cid)["offers"][0]
    take_job(session, cid, offer["key"])
    taken = build_campaign_context(session, cid, turn_limit=5).world
    assert taken.been_there == () and len(taken.jobs) == 1
    spot = taken.jobs[0].partition("Where: ")[2].partition(".")[0]
    add_event(session, cid, "choices_updated", {"location": spot[:1].upper() + spot[1:]})
    session.commit()
    assert been_there(session, cid) == (offer["title"],)


def test_nobody_asks_anselm_about_meeting_anselm() -> None:
    world = WorldSnapshot("Harbor", "", "", (), active_quests=("Meet Anselm Grey: He knows more.",),
                          npcs=("Anselm Grey, a collector",))  # fmt: skip
    ideas = _errands(world)
    assert "Meet Anselm Grey." in ideas and not any(one.startswith("Ask") for one in ideas)


def test_the_buyer_has_a_name() -> None:
    told = (
        'As you arrive at the Grand Bazaar, the sun is up. Zephyr Stonecut\'s stall is easy to find. "Ah, Cora Thistledown," '
        'he says. "I\'ll give you 20,000 gold pieces for them."'
    )
    assert _buyer(told, []) == "Zephyr Stonecut"
    assert (
        _buyer('"Ah, Cora Thistledown! I\'ll give you 20 gold for it," says a voice.', [])
        == "the buyer"
    )


def test_a_person_is_not_a_place(session) -> None:
    cid = make_party(session)
    session.add(Turn(campaign_id=cid, speaker="DM",
                     content="Zephyr Stonecut eyes you with a mix of surprise and curiosity. The Grand Bazaar is loud."))  # fmt: skip
    session.commit()
    assert places.not_a_person(session, cid, "Zephyr Stonecut") == "Zephyr Stonecut's place"
    assert places.not_a_person(session, cid, "Grand Bazaar") == "Grand Bazaar"
    assert places.not_a_person(session, cid, "Silver Hollow") == "Silver Hollow"


def test_a_map_of_nowhere_becomes_a_map(session) -> None:
    cid = make_party(session)
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(
        ["rope", "Treasure map (2)", "old treasure map", "map of the city"]
    )
    session.add(hero)
    session.commit()
    line = charts.named_at_last(session, cid)
    session.commit()
    pack = json.loads(protagonist(session, cid).inventory_json)
    maps = [one for one in pack if one.startswith(charts.PREFIX)]
    assert len(set(maps)) == 3 and "rope" in pack and "map of the city" in pack
    assert (
        line.startswith("Unfolded, the old treasure maps show ")
        and len(charts.view(session, cid)) == 3
    )
    assert charts.named_at_last(session, cid) == ""


def test_the_bell_founder_isnt_the_bell(session) -> None:
    from dndllm26.game.job_list import BY_KEY
    from dndllm26.game.jobs import TAKEN, _done_when, open_jobs
    from dndllm26.db.models import Quest

    assert _done_when(BY_KEY["bell_job"], "Basil Penrose") == "the bell is on the ground and silent"
    assert _done_when(BY_KEY["sandglass"], "Bettany Rook") == "the caravan has filled its skins"
    assert _done_when(BY_KEY["statue_job"], "Wat Pickering").endswith("and Wat Pickering knows why")
    assert _done_when(BY_KEY["tontine"], "Gil Hale") == "Gil Hale has lived through the week"
    # And a job that was taken with the old words is put right.
    cid = _town(session, 5)
    add_event(session, cid, TAKEN, {"key": "bell_job", "title": "Bring Down the Bell", "who": "Basil Penrose",
                                    "done": "Basil Penrose is on the ground and silent"})  # fmt: skip
    session.add(Quest(campaign_id=cid, title="Bring Down the Bell", objective="x"))
    session.commit()
    assert open_jobs(session, cid)[0]["done"] == "the bell is on the ground and silent"

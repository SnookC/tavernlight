"""What playing Cora to the top of the ladder turned up: the way people talk to her, quests about odd
boulders, a dead king who never got his answer, and staring at pretty colors isn't sleep."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Character, Quest, Turn, WorldState
from dndllm26.game import combat
from dndllm26.game.aside import AFTER, aside, put_away, take_up
from dndllm26.game.camp import ABOUT, camp_companion, camp_scene
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.clock import _set
from dndllm26.game.combat import _run_automatic_turns
from dndllm26.game.edges import helpless_hit, swing_edges
from dndllm26.game.hirelings import for_hire
from dndllm26.game.jobs import _board, give, names_about, open_jobs, said_there
from dndllm26.game.prompts import _as_you, build_dm_prompt
from dndllm26.game.proposals import _who_it_is
from dndllm26.game.spell_effects import immune_to_state
from dndllm26.game.spoken import addressed_rightly, set_spoken_of, spoken_of
from dndllm26.game.text import without_stock_endings
from tests.game.party import make_party, protagonist
from tests.game.test_camp_talk import _ready, _rest
from tests.game.test_journeys import out
from tests.game.test_magic_in_fights import begin, foe, me
from tests.game.test_two_dice import Rolls


def _conditions(item) -> list[str]:
    return json.loads(item.conditions_json)


# --- Hypnotic Pattern --------------------------------------------------------------------------


def test_staring_at_the_colors_is_not_sleep(engine) -> None:
    """2024: charmed and incapacitated. No turn, no moving; but no advantage and no certain critical
    hit for whoever strikes, as there is against a sleeper."""
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre", "bandit"], "longsword")
        everyone = combat._combatants(session, encounter.id)
        ogre = next(one for one in everyone if one.name.startswith("Ogre"))
        mine = me(session, encounter)
        combat._add_condition(ogre, "sleeping")
        good, _bad = swing_edges(mine, ogre, everyone, melee=True)[:2]
        assert good and helpless_hit(ogre, melee=True)
        combat._remove_condition(ogre, "sleeping")
        combat._add_condition(ogre, "entranced")
        good, _bad = swing_edges(mine, ogre, everyone, melee=True)[:2]
        assert not good and not helpless_hit(ogre, melee=True)


def test_the_entranced_lose_their_turn_until_hurt_or_shaken(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit", "bandit"], "longsword")
        everyone = combat._combatants(session, encounter.id)
        first, second = [item for item in everyone if item.side == "enemy"]
        for one in (first, second):
            combat._add_condition(one, "entranced")
            session.add(one)
        session.commit()
        events: list[str] = []
        _run_automatic_turns(session, encounter, events)
        assert sum("stares at the colours" in line for line in events) >= 1
        assert not any("sleeps" in line for line in events)
        combat._remove_condition(second, "entranced")
        said: list[str] = []
        assert combat.wakes_a_friend(second, everyone, said, dice=Rolls(1)) is True
        assert said[0].endswith("out of it.") and "entranced" not in _conditions(first)


def test_elves_can_be_entranced_though_they_never_sleep_by_magic(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit"], "longsword")
        one = foe(session, encounter)
        one.resources_json = json.dumps({"enemy_key": "drow"})
        assert immune_to_state(one, "sleeping") and not immune_to_state(one, "entranced")


# --- He, she or they ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "told", "want"),
    [
        ("she", "“Thank you, sir,” he says.", "“Thank you, madam,” he says."),
        ("she", "“Please, sir, help me!”", "“Please, madam, help me!”"),
        ("she", "“Sir, the door is shut.”", "“Madam, the door is shut.”"),
        ("she", "“Well, young man?”", "“Well, young lady?”"),
        ("he", '"Good evening, ma\'am."', '"Good evening, sir."'),
        ("they", "“This way, my lord.”", "“This way, friend.”"),
        ("she", "“Yes, sir!” says the guard to the captain.", None),
        ("she", "“Sir Aldric is dead.”", None),
        ("she", "The sir in the corner says nothing.", None),
        ("she", "“I asked the lad, and he ran.”", None),
        ("", "“Thank you, sir.”", None),
    ],
)
def test_nobody_says_sir_to_cora(word: str, told: str, want: str | None) -> None:
    assert addressed_rightly(told, word) == (want or told)


def test_the_player_says_it_once_and_a_night_does_not_take_it_away(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        cid = out(session, "", level=3, food=9)
        assert set_spoken_of(session, cid, "she") == "she"
        rest_party(session, cid, "long", 0)
        assert spoken_of(protagonist(session, cid).resources_json) == "she"
        context = build_campaign_context(session, cid, turn_limit=5)
        assert "is a woman" in build_dm_prompt(context, "I look around.", [])[1]
        set_spoken_of(session, cid, "")
        context = build_campaign_context(session, cid, turn_limit=5)
        assert "is a woman" not in build_dm_prompt(context, "I look around.", [])[1]
        with pytest.raises(ValueError):
            set_spoken_of(session, cid, "it")


def test_a_new_hero_can_say_it_at_once_and_an_old_one_later(settings) -> None:
    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        made = client.post("/api/heroes", json={"name": "Cora", "spoken_of": "she"}).json()
        assert spoken_of(made["resources_json"]) == "she"
        # Another class builds the sheet anew, and keeps it.
        where = f"/api/heroes/{made['id']}"
        later = client.patch(where, json={"name": "Cora T", "character_class": "Rogue"}).json()
        assert spoken_of(later["resources_json"]) == "she"
        last = client.patch(where, json={"name": "Cora T", "spoken_of": "they"}).json()
        assert spoken_of(last["resources_json"]) == "they"


def test_a_name_in_front_of_you_goes(engine) -> None:
    told = "The man waits. Cora, you have a rope in your hand."
    assert _as_you(told, "Cora Thistledown") == "The man waits. You have a rope in your hand."
    assert _as_you("Cora, you nod.", "Cora Thistledown") == "You nod."


def test_a_scene_does_not_end_on_what_the_hero_has_the_chance_to_do() -> None:
    told = (
        "The man's voice cracks. He points at the rope, and at the sign beside it, which is still wet. "
        "You have the chance to help this man and potentially uncover a secret."
    )
    assert without_stock_endings(told).endswith("still wet.")


# --- Breakfast ---------------------------------------------------------------------------------


def test_no_campfire_in_a_counting_house(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session, companions=1)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
        state = state or WorldState(campaign_id=cid)
        state.current_location = "The Gilded Otter, a tavern"
        session.add(state)
        _set(session, cid, 4, "morning")
        _rest(session, cid)
        who = camp_companion(session, cid)
        said = camp_scene(session, cid, who)
        assert said["camp_where"] == "over breakfast" and said["camp_about"] in ABOUT
        state.current_location = "a clearing in the deep forest"
        session.add(state)
        session.commit()
        assert "camp" in camp_scene(session, cid, who)["camp_where"]
        # Something else the next time.
        _rest(session, cid)
        assert camp_scene(session, cid, who)["camp_about"] != said["camp_about"]
        assert camp_scene(session, cid, "") == {}


# --- Quests that went quiet --------------------------------------------------------------------


def _quest(session: Session, cid: int, title: str, objective: str = "") -> Quest:
    quest = Quest(campaign_id=cid, title=title, objective=objective or title, status="active")
    session.add(quest)
    session.commit()
    return quest


def _talk(session: Session, cid: int, count: int, about: str = "We talk of the weather.") -> None:
    for index in range(count):
        session.add(Turn(campaign_id=cid, speaker="DM" if index % 2 else "Player", content=about))
        session.flush()
    session.commit()


def test_a_boulder_that_nobody_mentions_is_put_away_and_can_be_taken_up(engine) -> None:
    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        boulder = _quest(session, cid, "Investigate the boulder")
        ghost = _quest(session, cid, "Banish the ghost of Harrow Mill")
        _talk(session, cid, AFTER - 2)
        assert put_away(session, cid) == []  # not that long ago
        _talk(session, cid, 2, "The ghost walks tonight.")
        assert put_away(session, cid) == ["Investigate the boulder"]
        session.commit()
        assert aside(session, cid) == [boulder.id] and ghost.status == "active"
        assert (
            "put away"
            in session.exec(
                select(Turn.content).where(Turn.campaign_id == cid).order_by(Turn.id.desc())
            ).first()
        )
        take_up(session, cid, boulder.id)
        session.refresh(boulder)
        assert boulder.status == "active" and put_away(session, cid) == [] == aside(session, cid)


def test_work_that_was_taken_is_never_put_away(engine) -> None:
    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        offer = _board(session, cid)[0]
        from dndllm26.game.jobs import take_job

        take_job(session, cid, offer["key"])
        _talk(session, cid, AFTER + 4)
        assert put_away(session, cid) == []


def test_looking_into_what_is_yours_is_over(engine) -> None:
    from dndllm26.game.holdings import BOUGHT

    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        fleet = _quest(session, cid, "Investigate the Amber Fleet")
        assert put_away(session, cid) == []
        add_event(session, cid, BOUGHT, {"key": "fleet"})
        session.commit()
        assert put_away(session, cid) == ["Investigate the Amber Fleet"]
        assert aside(session, cid) == [fleet.id]


# --- One name, one person; and a king who is told ------------------------------------------------


def test_nobody_gives_work_and_looks_for_it_at_once(engine) -> None:
    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        for day in range(1, 200, 5):
            _set(session, cid, day, "morning")
            hands = {one["name"] for one in for_hire(session, cid)}
            assert hands and not hands & names_about(session, cid), day


def test_a_dead_king_is_told_and_pays(engine) -> None:
    assert _who_it_is("King Osmund the Gilded") == "dead three hundred years"
    assert _who_it_is("Nobody") == "one of the rich"
    with Session(engine) as session:
        cid = out(session, "", level=17, food=9)
        from dndllm26.game.proposals import BY_NAME

        errand = next(one.errand for one in BY_NAME["King Osmund the Gilded"].answers if one.errand)
        note = give(session, cid, {
            "key": "letter:King Osmund the Gilded", "title": errand.title, "who": "King Osmund the Gilded",
            "role": "dead three hundred years", "pitch": errand.pitch, "pay": errand.pay, "risk": "",
            "spot": errand.spot, "twist": errand.twist, "done": errand.done, "foes": "",
        }, milestone=1)  # fmt: skip
        assert "dead three hundred years, pays 500,000 gp" in note
        session.commit()
        told = "The lid is ajar. King Osmund sits up, gold to the eyebrows, and listens to the end."
        said = "I tell King Osmund that I'm richer than he was."
        assert said_there(session, cid, said, "The Gilded Otter, a tavern", told) == ""
        assert said_there(session, cid, "I look round the tomb.", errand.spot, told) == ""
        assert said_there(session, cid, said, errand.spot, told) == errand.title
        assert [one["title"] for one in open_jobs(session, cid)] == [errand.title]


def test_a_companion_says_a_spell_s_name_once(engine, monkeypatch) -> None:
    """ "Linus casts Hypnotic Pattern. Linus casts Hypnotic Pattern." """
    from dndllm26.game import casting

    with Session(engine) as session:
        cid = make_party(session, companions=1)
        wizard = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
        ).one()
        wizard.character_class, wizard.level, wizard.intelligence = "Wizard", 7, 18
        session.add(wizard)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["ogre"] * 4, picked=True)
        session.commit()
        everyone = combat._combatants(session, encounter.id)
        actor = next(one for one in everyone if one.character_id == wizard.id)
        for key in ("hypnotic_pattern", "fireball", "web"):
            monkeypatch.setattr(casting, "choose_spell", lambda *_a, key=key: (key, "flag"))
            events: list[str] = []
            assert casting.companion_casts(session, encounter, actor, wizard, everyone, events)
            name = casting.SPELLS[key].name
            assert " ".join(events).count(f"casts {name}") == 1, events

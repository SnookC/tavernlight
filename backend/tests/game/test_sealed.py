"""A chest in an old place that a device keeps shut: solving it, breaking it, and what happens on the way."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import GameEvent, Turn, WorldState
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.delves import puzzles, run as delves, sealed
from dndllm26.game.delves.plan import SIZES, draw
from dndllm26.game.delves.themes import THEMES
from dndllm26.game.finds import open_find
from tests.game.party import make_party, protagonist
from tests.game.test_bones import Dice
from tests.game.test_puzzles import solution


def stand_before(
    engine_session: Session, kind: str, *, level: int = 3
) -> tuple[int, puzzles.Device]:
    """A hero in a room with such a device in it, and nobody else about."""
    session = engine_session
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.level, hero.max_hp, hero.current_hp = level, 60, 60
    session.add(hero)
    for theme_key, theme in THEMES.items():
        for title in theme.titles:
            for size in SIZES:
                seed = f"{campaign_id}:{title}"
                plan = draw(seed, theme_key, title, size)
                room = next((one for one in plan.rooms if one.puzzle == kind), None)
                if room is None:
                    continue
                delves._begin(
                    session, campaign_id, {"theme": theme_key, "title": title, "size": size}
                )
                delves._write(session, campaign_id, "at", room=room.id)
                session.commit()
                device = sealed.device(session, campaign_id)
                assert device is not None and device.kind == kind
                return campaign_id, device
    raise AssertionError(f"no old place has a {kind}")


def told(session: Session) -> str:
    return " ".join(one.content for one in session.exec(select(Turn).where(Turn.speaker == "System")).all())  # fmt: skip


def test_most_old_places_have_a_device_and_the_plans_stay_as_they_were() -> None:
    kinds: dict[str, int] = {}
    for theme_key, theme in THEMES.items():
        for title in theme.titles:
            for size in SIZES:
                plan = draw("s", theme_key, title, size)
                rooms = [one for one in plan.rooms if one.puzzle]
                assert 1 <= len(rooms) <= 2, (title, size)
                for one in rooms:
                    kinds[one.puzzle] = kinds.get(one.puzzle, 0) + 1
                    assert (
                        one.chest
                        and one.id not in (0, plan.heart)
                        and one.holds not in {"foes", "heart"}
                    )
    assert set(kinds) == set(puzzles.KINDS)


@pytest.mark.parametrize("kind", puzzles.KINDS)
def test_solving_it_opens_the_chest(engine, kind: str) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, kind)
        seen = delves.view(session, campaign_id)["map"]["puzzle"]
        assert seen["kind"] == kind and seen["title"] == device.title
        assert "facts" not in json.dumps(seen)
        for move in solution(device):
            note = sealed.act(session, campaign_id, "move", move)
        assert "opens" in note
        assert delves.view(session, campaign_id)["map"]["puzzle"] is None
        assert open_find(session, campaign_id)
        assert device.title in told(session)
        with pytest.raises(ConflictError):
            sealed.act(session, campaign_id, "move", solution(device)[0])


def test_solving_it_unaided_is_worth_inspiration(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "scales")
        sealed.act(session, campaign_id, "move", solution(device)[0])
        assert json.loads(protagonist(session, campaign_id).resources_json).get("inspiration")


def test_too_many_mistakes_set_off_a_trap_and_change_the_device(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "riddle")
        for _try in range(2):
            sealed.act(session, campaign_id, "move", "a cabbage")
        before = protagonist(session, campaign_id).current_hp
        note = sealed.act(session, campaign_id, "move", "a cabbage", dice=Dice(1, *[1] * 40))
        assert "goes off" in note
        hero = protagonist(session, campaign_id)
        assert hero.current_hp < before or json.loads(hero.conditions_json)
        after = sealed.device(session, campaign_id)
        assert after.kind == "riddle" and after != device
        assert delves.view(session, campaign_id)["map"]["puzzle"]["attempt"] == 1


def test_the_hero_may_study_it_once(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "dials")
        assert delves.view(session, campaign_id)["map"]["puzzle"]["can_hint"]
        note = sealed.act(session, campaign_id, "hint", dice=Dice(20))
        assert puzzles.hint(device, []) in note
        seen = delves.view(session, campaign_id)["map"]["puzzle"]
        assert seen["hint"] == puzzles.hint(device, []) and not seen["can_hint"]
        with pytest.raises(ConflictError):
            sealed.act(session, campaign_id, "hint", dice=Dice(20))


def test_a_poor_look_at_it_tells_nothing(engine) -> None:
    with Session(engine) as session:
        campaign_id, _device = stand_before(session, "dials")
        sealed.act(session, campaign_id, "hint", dice=Dice(1))
        seen = delves.view(session, campaign_id)["map"]["puzzle"]
        assert seen["hint"] == "" and not seen["can_hint"]


def test_breaking_it_open_is_strong_and_loud(engine) -> None:
    with Session(engine) as session:
        campaign_id, _device = stand_before(session, "statues")
        note = sealed.act(session, campaign_id, "force", dice=Dice(1, 1, *[1] * 40))
        assert "goes off" in note and delves.view(session, campaign_id)["map"]["puzzle"]
        note = sealed.act(session, campaign_id, "force", dice=Dice(20))
        assert "opens" in note and open_find(session, campaign_id)
        assert not json.loads(protagonist(session, campaign_id).resources_json).get("inspiration")


def test_nonsense_is_refused(engine) -> None:
    with Session(engine) as session:
        campaign_id, _device = stand_before(session, "levers")
        with pytest.raises(ValidationError):
            sealed.act(session, campaign_id, "move", 17)


def test_the_chest_stays_shut_for_those_who_only_say_so(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "levers")
        chest = delves.current(session, campaign_id).room.chest
        assert delves.treasure(session, campaign_id, f"I open {chest} and take it all.") == []
        world = build_campaign_context(session, campaign_id, turn_limit=4).world
        assert device.look in world.delve and "shut" in world.delve
        assert "Don't solve it" in world.delve


def test_a_riddle_can_be_answered_in_the_story(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "riddle")
        answer = solution(device)[0]
        assert not sealed.answer_in_words(session, campaign_id, "I look at the face.")
        assert sealed.answer_in_words(session, campaign_id, f'I say to the face: "It\'s {answer}!"')
        assert open_find(session, campaign_id)


def test_knock_opens_it(engine) -> None:
    with Session(engine) as session:
        campaign_id, _device = stand_before(session, "scales")
        assert delves.open_by_magic(session, campaign_id, "I cast Knock on the chest.")
        assert open_find(session, campaign_id)


def test_it_stays_solved_when_the_hero_comes_back(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "scales")
        title = delves.place_name(session, campaign_id)
        sealed.act(session, campaign_id, "move", solution(device)[0])
        kept = delves._kept(session, campaign_id, title)
        assert any(one["what"] == "unsealed" for one in kept)


def test_nobody_plays_with_it_while_somebody_is_at_their_throat(engine) -> None:
    with Session(engine) as session:
        campaign_id, device = stand_before(session, "scales")
        run = delves.current(session, campaign_id)
        lair = next(one for one in run.plan.rooms if one.holds == "foes")
        delves._write(session, campaign_id, "at", room=lair.id)
        session.commit()
        with pytest.raises(ConflictError):
            sealed.act(session, campaign_id, "move", solution(device)[0])


def test_the_deed_counts_what_was_solved(engine) -> None:
    from dndllm26.game.deeds import earned_ids

    with Session(engine) as session:
        campaign_id, device = stand_before(session, "scales")
        sealed.act(session, campaign_id, "move", solution(device)[0])
        assert "riddle_me_this" in earned_ids(session, campaign_id)
        assert session.exec(select(GameEvent).where(GameEvent.event_type == "delve")).first()
        assert session.exec(select(WorldState)).first()

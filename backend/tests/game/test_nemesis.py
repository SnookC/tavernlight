"""An enemy who got away, and what they make of it."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Combatant, Encounter, GameEvent, Turn, WorldState
from dndllm26.game import combat, nemesis, style
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set, current_time
from dndllm26.game.damage_types import temper
from tests.game.party import make_party, protagonist
from tests.game.test_bones import Dice


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    monkeypatch.setattr(nemesis, "_taught", lambda *_: ["ward:fire", "armour"])
    before = style._current
    style._current = "true"
    yield
    style._current = before


def begin(session: Session, *, level: int = 5, place: str = "The Gilded Otter, a tavern") -> int:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.level, hero.max_hp, hero.current_hp = level, 50, 50
    hero.inventory_json = json.dumps(["longsword", "30 gp"])
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == campaign_id)
    ).first() or WorldState(campaign_id=campaign_id)
    state.current_location = place
    session.add_all([hero, state])
    _set(session, campaign_id, 3, "morning")
    session.commit()
    return campaign_id


def fight(session: Session, campaign_id: int, keys: list[str], names: list[str] = ()) -> Encounter:
    encounter = combat.start_encounter(session, campaign_id, keys, names, [], picked=True)
    session.commit()
    return encounter


def foes(session: Session, encounter: Encounter) -> list[Combatant]:
    return [
        one for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all() if one.side == "enemy"
    ]  # fmt: skip


def ends(session: Session, encounter: Encounter, how: str) -> list[str]:
    """Every foe of this fight dies, runs, gives up or stays where they are while the hero runs or falls."""
    events: list[str] = []
    for foe in foes(session, encounter):
        sheet = json.loads(foe.resources_json)
        if how in {"fled", "surrendered", "knocked_out"}:
            sheet[how] = True
        foe.resources_json = json.dumps(sheet)
        foe.defeated = how not in {"you ran"}
        session.add(foe)
    session.flush()
    if how == "you ran":
        encounter.status = "fled"
        nemesis.after_the_fight(session, encounter, events)
    else:
        combat._finish_victory(session, encounter, events)
    session.commit()
    return events


def made(session: Session, **more) -> tuple[int, nemesis.Grudge]:
    campaign_id = begin(session, **more)
    ends(session, fight(session, campaign_id, ["bandit"]), "fled")
    grudge = nemesis.current(session, campaign_id)
    assert grudge is not None
    return campaign_id, grudge


def test_a_bandit_who_runs_gets_a_name_and_a_reason(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        assert grudge.first in nemesis.NAMES and grudge.name == f"{grudge.first} the Burned"
        assert "ran from you" in grudge.why and grudge.lessons == ["ward:fire"]
        told = " ".join(one.content for one in session.exec(select(Turn)).all())
        assert grudge.name in told and "isn't over" in told
        assert (
            grudge.name in build_campaign_context(session, campaign_id, turn_limit=4).world.nemesis
        )


def test_the_dead_and_the_beasts_hold_no_grudge(engine) -> None:
    with Session(engine) as session:
        campaign_id = begin(session)
        ends(session, fight(session, campaign_id, ["bandit"]), "dead")
        ends(session, fight(session, campaign_id, ["wolf"]), "fled")
        assert nemesis.current(session, campaign_id) is None


def test_whoever_saw_the_hero_run_remembers_it_too(engine) -> None:
    with Session(engine) as session:
        campaign_id = begin(session)
        ends(session, fight(session, campaign_id, ["thug"], ["Marta Vane"]), "you ran")
        grudge = nemesis.current(session, campaign_id)
        assert grudge.name == "Marta Vane" and "saw you run" in grudge.why


def test_there_is_one_at_a_time(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        ends(session, fight(session, campaign_id, ["thug"], ["Somebody Else"]), "fled")
        assert nemesis.current(session, campaign_id).name == grudge.name
        assert len(nemesis.everybody(session, campaign_id)) == 1


def test_they_come_back_stronger_and_prepared(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session, level=9)
        plain = combat.ENEMIES["guard_captain"]
        encounter = fight(session, campaign_id, ["bandit"], [grudge.name])
        (foe,) = foes(session, encounter)
        assert foe.name == grudge.name
        assert combat.enemy_key(foe) == "guard_captain"  # they've grown with the hero
        assert foe.max_hp == plain["hp"]
        with nemesis.on_their_guard([foe]):
            assert temper("guard_captain", 20, ("fire",))[0] == 10
            assert temper("guard_captain", 20, ("cold",))[0] == 20
        assert temper("guard_captain", 20, ("fire",))[0] == 20
        ends(session, encounter, "fled")
        again = nemesis.current(session, campaign_id)
        assert again.met == 1 and again.lessons == ["ward:fire", "armour"]
        (foe,) = foes(session, fight(session, campaign_id, ["bandit"], [grudge.first]))
        assert foe.max_hp == round(plain["hp"] * 1.15) and foe.armor_class == plain["ac"] + 1


def test_a_death_ends_it_with_a_milestone(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        _set(session, campaign_id, 8, "morning")
        events = ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "dead")
        assert any("is dead. It took two fights" in one for one in events)
        assert nemesis.current(session, campaign_id) is None
        told = " ".join(one.content for one in session.exec(select(Turn)).all())
        assert "old score is settled" in told
        assert nemesis.view(session, campaign_id)["ended"] == "slain"


def test_run_down_on_the_same_day_it_is_no_milestone(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "dead")
        told = " ".join(one.content for one in session.exec(select(Turn)).all())
        assert "old score is settled" not in told
        assert nemesis.view(session, campaign_id)["ended"] == "slain"


def test_a_prison_holds_them_for_a_month(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "surrendered")
        assert nemesis.everybody(session, campaign_id)[-1].ended == "captured"
        nemesis.days_go_by(session, campaign_id, 20, 25)
        assert nemesis.current(session, campaign_id) is None
        nemesis.days_go_by(session, campaign_id, 25, 40)
        out = nemesis.current(session, campaign_id)
        assert out.name == grudge.name and out.met == 1
        ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "surrendered")
        nemesis.days_go_by(session, campaign_id, 80, 120)
        assert nemesis.current(session, campaign_id) is None  # the second time they stay in


def test_every_few_days_they_do_something_about_it(engine) -> None:
    with Session(engine) as session:
        campaign_id, _grudge = made(session)
        for day in range(4, 45):
            nemesis.days_go_by(session, campaign_id, day - 1, day)
        grudge = nemesis.current(session, campaign_id)
        assert grudge.schemes == 7 and grudge.men >= 1 and grudge.blade and grudge.hideout
        kinds = {
            one["do"] for _id, one in nemesis._rows(session, campaign_id) if one["what"] == "scheme"
        }
        assert kinds == {"men", "price", "asks", "blade", "burns", "letter"}
        lines = [one.content for one in session.exec(select(Turn)).all()]
        assert sum(one.startswith(("Word from", "A letter from")) for one in lines) == 7


def test_their_hired_hands_fight_beside_them(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session, level=9)
        nemesis._write(session, campaign_id, "scheme", do="men", men=1, day=4, said="Hiring.")
        encounter = fight(session, campaign_id, ["bandit"], [grudge.name])
        assert [one.name for one in foes(session, encounter)] == [grudge.name, f"{grudge.first}'s hired hand"]  # fmt: skip


def test_what_they_paid_for_falls_to_the_hero(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        nemesis._write(session, campaign_id, "scheme", do="blade", day=4, said="A blade.")
        before = json.loads(protagonist(session, campaign_id).inventory_json)
        events = ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "dead")
        assert len(json.loads(protagonist(session, campaign_id).inventory_json)) > len(before)
        assert any("is yours now" in one for one in events)


def test_the_hero_can_ask_around_and_go_there(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        assert nemesis.view(session, campaign_id)["can_ask"]
        nemesis.ask_around(session, campaign_id, Dice(1))
        with pytest.raises(ConflictError):
            nemesis.ask_around(session, campaign_id, Dice(20))  # once a day
        _set(session, campaign_id, current_time(session, campaign_id)[0] + 1, "morning")
        assert "is hiding at" in nemesis.ask_around(session, campaign_id, Dice(20))
        seen = nemesis.view(session, campaign_id)
        assert seen["hideout"] in nemesis.HIDEOUTS and not seen["at_the_door"]
        with pytest.raises(ConflictError):
            nemesis.call_out(session, campaign_id)
        state = session.exec(select(WorldState)).one()
        state.current_location = seen["hideout"][0].upper() + seen["hideout"][1:]
        session.add(state)
        session.commit()
        assert nemesis.view(session, campaign_id)["at_the_door"]
        nemesis.call_out(session, campaign_id)
        encounter = combat.active_encounter(session, campaign_id)
        assert encounter and foes(session, encounter)[0].name == grudge.name


def test_some_days_they_come_themselves(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        days = [day for day in range(4, 104) if nemesis.comes_today(session, campaign_id, day)]
        assert 8 <= len(days) <= 34 and min(days) >= grudge.last + nemesis.RESTS
        assert grudge.name in nemesis.comes_today(session, campaign_id, days[0])


def test_nobody_got_away_but_somebody_had_a_sister(engine) -> None:
    with Session(engine) as session:
        campaign_id = begin(session)
        for _fight in range(4):
            ends(session, fight(session, campaign_id, ["bandit"]), "dead")
        nemesis.days_go_by(session, campaign_id, 3, 9)
        assert nemesis.current(session, campaign_id) is None
        nemesis.days_go_by(session, campaign_id, 9, 60)
        grudge = nemesis.current(session, campaign_id)
        assert grudge is not None and "somebody you killed" in grudge.why


def test_a_bout_in_the_pit_is_nothing_personal(engine) -> None:
    from dndllm26.game.clock import advance_clock
    from dndllm26.game.evening import pit

    with Session(engine) as session:
        campaign_id = begin(session)
        advance_clock(session, campaign_id, "evening")
        pit.begin(session, campaign_id, 0)
        encounter = combat.active_encounter(session, campaign_id)
        ends(session, encounter, "fled")
        assert nemesis.current(session, campaign_id) is None


def test_the_deed_is_for_settling_it(engine) -> None:
    from dndllm26.game.deeds import earned_ids

    with Session(engine) as session:
        campaign_id, grudge = made(session)
        assert "old_score" not in earned_ids(session, campaign_id)
        ends(session, fight(session, campaign_id, ["bandit"], [grudge.name]), "dead")
        assert "old_score" in earned_ids(session, campaign_id)
        assert session.exec(select(GameEvent).where(GameEvent.event_type == nemesis.EVENT)).first()


def test_what_a_fight_teaches(engine, monkeypatch) -> None:
    from dndllm26.db.models import ActionRequest, PendingRoll

    monkeypatch.undo()
    with Session(engine) as session:
        campaign_id = begin(session)
        encounter = fight(session, campaign_id, ["bandit"])

        def did(action: str, times: int) -> None:
            for number in range(times):
                request = ActionRequest(
                    campaign_id=campaign_id, idempotency_key=f"{action}{number}", operation="combat_action",
                    action_text=action, status="complete",
                )  # fmt: skip
                session.add(request)
                session.flush()
                session.add(PendingRoll(
                    campaign_id=campaign_id, action_request_id=request.id, action_text=action, formula="1d20", ability="strength",
                    dc=10, reason="", narration="", purpose="combat_action", status="resolved",
                    context_json=json.dumps({"encounter_id": encounter.id, "action_id": action}),
                ))  # fmt: skip
            session.flush()

        did("fire_bolt", 3)
        did("weapon_attack", 2)
        did("hold_person", 1)
        assert nemesis._taught(session, encounter) == ["ward:fire", "armour", "will"]


def test_nobody_steps_into_it_with_a_spell_that_was_learned(engine) -> None:
    from dndllm26.game.bosses import foe_save_bonus

    with Session(engine) as session:
        campaign_id, grudge = made(session)
        nemesis._write(session, campaign_id, "scheme", do="asks", day=4, said="Asked.", lessons=["will", "venom"])  # fmt: skip
        (foe,) = foes(session, fight(session, campaign_id, ["bandit"], [grudge.name]))
        plain = Combatant(
            encounter_id=foe.encounter_id, name="x", side="enemy", initiative=1, max_hp=1, current_hp=1, armor_class=1,
            resources_json=json.dumps({"enemy_key": combat.enemy_key(foe)}),
        )  # fmt: skip
        assert foe_save_bonus(foe, "wisdom") == foe_save_bonus(plain, "wisdom") + 3
        assert "+1d4" in foe.damage_formula


def test_they_are_known_by_the_story_when_nobody_names_them(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker="DM",
                content=f"{grudge.first} steps out of the fog. “Remember me?”",
            )
        )
        session.add(
            Turn(campaign_id=campaign_id, speaker="Player", content="I draw my sword and attack!")
        )
        session.commit()
        encounter = fight(session, campaign_id, ["bandit"])
        assert foes(session, encounter)[0].name == grudge.name


def test_other_bandits_are_other_bandits(engine) -> None:
    with Session(engine) as session:
        campaign_id, grudge = made(session)
        session.add(
            Turn(campaign_id=campaign_id, speaker="DM", content="Two bandits step out of the fog.")
        )
        session.commit()
        encounter = fight(session, campaign_id, ["bandit"])
        assert foes(session, encounter)[0].name != grudge.name
        encounter.status = "fled"
        session.commit()
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker="DM",
                content=f"A wolf howls, and {grudge.first} is far away.",
            )
        )
        session.commit()
        assert foes(session, fight(session, campaign_id, ["wolf"]))[0].name == "Wolf"


def test_whoever_kills_a_hero_is_there_for_the_next_one(engine) -> None:
    with Session(engine) as session:
        campaign_id = begin(session)
        encounter = fight(session, campaign_id, ["orc"], ["Gor the Loud"])
        for one in session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all():
            if one.side == "party":
                one.current_hp = 0
                session.add(one)
        session.flush()
        combat._settle_if_decided(session, encounter, [])
        session.commit()
        assert protagonist(session, campaign_id) is None
        grudge = nemesis.current(session, campaign_id)
        assert grudge.name == "Gor the Loud" and grudge.why == "killed Ash"
        assert nemesis.view(session, campaign_id)["name"] == "Gor the Loud"

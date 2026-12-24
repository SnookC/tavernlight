"""Try Anything: whatever the player thinks of in a fight, judged, rolled and carried out."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError, ValidationError
from dndllm26.db.models import CampaignOpening, Character, Combatant, DiceRoll, Encounter
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    start_encounter,
)
from dndllm26.game.foes_at_large import fallen_foes, foes_at_large
from dndllm26.game.play import prepare_roll_resolution
from dndllm26.game.prompts import FIGHT_OVER, how_it_ended
from dndllm26.game.schemas import StuntOutput
from dndllm26.game.spell_states import holds
from dndllm26.game.stunts import guess, judge, question, rule
from tests.game.test_demand_surrender import _foes, _seasoned

SAND = "I throw sand in its eyes"


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, low: int, high: int) -> int:
        return max(low, min(high, self.value))


def _fight(session: Session, *foes: str, names: tuple[str, ...] = ()) -> Encounter:
    cid = _seasoned(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps(["rapier", "50 gp", "leg of mutton", "rations (3)"])
    session.add(hero)
    start_encounter(session, cid, list(foes or ("bandit",)), names)
    encounter = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    everyone = session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    for one in everyone:
        one.max_hp = one.current_hp = 200
        sheet = json.loads(one.resources_json or "{}")
        sheet["morale_checked"] = True
        one.resources_json = json.dumps(sheet)
        session.add(one)
    session.commit()
    detail = encounter_detail(session, cid)
    encounter.turn_index = [one["id"] for one in detail["combatants"]].index(
        detail["protagonist_combatant_id"]
    )
    session.add(encounter)
    session.commit()
    return encounter


def _try(session: Session, encounter: Encounter, words: str, found: StuntOutput, key: str = "a"):
    stunt = rule(session, encounter.campaign_id, encounter.id, words, found)
    return prepare_combat_action(
        session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
        idempotency_key=key, action_id="improvise", target_id=None, destination_lane=None,
        stunt=stunt, words=words,
    )[0]  # fmt: skip


def _land(session: Session, encounter: Encounter, pending, won: bool = True) -> list[str]:
    roll = DiceRoll(
        campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
        rolls_json="[12]", modifier=0, total=25 if won else 3, dc=pending.dc,
        outcome="success" if won else "failure", reason=pending.reason,
    )  # fmt: skip
    pending.status = "resolved"
    session.add_all([roll, pending])
    session.flush()
    return apply_combat_roll(session, pending.id, roll)


def _trick(effect: str, **more) -> StuntOutput:
    return StuntOutput(does="trick", skill="Sleight of Hand", effect=effect, **more)


def test_it_is_always_there_while_you_stand(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        legal = {
            one["id"] for one in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert "improvise" in legal


@pytest.mark.parametrize(
    ("effect", "state", "says"),
    [
        ("blinded", "blinded", "can't see"),
        ("restrained", "restrained", "is caught fast"),
        ("frightened", "frightened", "is afraid of"),
    ],
)
def test_a_trick_leaves_its_mark(engine, monkeypatch, effect, state, says) -> None:
    from dndllm26.game import spell_states

    monkeypatch.setattr(spell_states, "foe_save_bonus", lambda *_a, **_k: -40)
    with Session(engine) as session:
        encounter = _fight(session)
        pending = _try(session, encounter, SAND, _trick(effect))
        assert (pending.ability, pending.skill, pending.dc) == ("Dexterity", "Sleight of Hand", 15)
        assert pending.reason == SAND
        told = " ".join(_land(session, encounter, pending))
        foe = _foes(session, encounter)[0]
        assert f"“{SAND}.” It works." in told and says in told
        assert state in json.loads(foe.conditions_json) and state in holds(foe)
        assert encounter.status == "active"


def test_a_trick_that_fails_costs_the_turn_and_nothing_else(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        told = " ".join(
            _land(session, encounter, _try(session, encounter, SAND, _trick("blinded")), won=False)
        )
        foe = _foes(session, encounter)[0]
        assert "It doesn't come off." in told and "blinded" not in foe.conditions_json
        assert foe.current_hp == 200
        session.refresh(encounter)
        assert encounter.round_number == 2


def test_the_same_trick_gets_harder(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        _land(session, encounter, _try(session, encounter, SAND, _trick("hurt", difficulty="easy")))
        session.commit()
        again = _try(session, encounter, SAND, _trick("hurt", difficulty="easy"), key="b")
        assert again.dc == 15


def test_a_chandelier_hurts_and_can_end_the_fight(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        foe = _foes(session, encounter)[0]
        foe.current_hp = 2
        session.add(foe)
        session.commit()
        told = " ".join(
            _land(
                session,
                encounter,
                _try(session, encounter, "I cut the chandelier's rope", _trick("hurt")),
            )
        )
        assert "goes down" in told and encounter.status == "victory"


def test_a_busy_foe_loses_its_turn(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        told = " ".join(
            _land(
                session,
                encounter,
                _try(session, encounter, "I slam the gate on it", _trick("busy")),
            )
        )
        assert "has its hands full and loses its turn" in told
        assert "busy" not in _foes(session, encounter)[0].conditions_json


def test_alone_an_opening_is_for_your_own_next_blow(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        told = " ".join(
            _land(session, encounter, _try(session, encounter, "I feint left", _trick("opening")))
        )
        hero = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert "next attack has advantage" in told and "vexing" in hero.conditions_json


def _talk(**more) -> StuntOutput:
    return StuntOutput(does="talk", skill="Persuasion", effect="none", **more)


def test_foes_can_be_talked_out_of_it(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, names=("Rusk",))
        words = "Take 40 gold and walk away, Rusk."
        pending = _try(session, encounter, words, _talk(offers=True, gives="40 gold"))
        context = json.loads(pending.context_json)
        assert pending.dc == 15 and context["hindered_by"] == "They're hostile"
        assert context["helped_by"] == "A good offer"
        events = _land(session, encounter, pending)
        told = " ".join(events)
        assert "Rusk stops fighting." in told and "hands over 40 gp" in told
        assert "nobody else gets hurt" in told and "wins the fight" not in told
        assert encounter.status == "victory"
        assert how_it_ended({"status": "victory"}, events) == "talked" and "talked" in FIGHT_OVER
        hero = session.exec(select(Character)).one()
        assert "10 gp" in json.loads(hero.inventory_json)
        assert not fallen_foes(session, encounter.campaign_id)
        assert not foes_at_large(session, encounter.campaign_id)


def test_they_listen_once(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        told = " ".join(
            _land(session, encounter, _try(session, encounter, "Can we talk?", _talk()), won=False)
        )
        assert "having none of it" in told and encounter.status == "active"
        session.commit()
        with pytest.raises(ValidationError, match="won't listen again"):
            _try(session, encounter, "Please?", _talk(), key="b")


def test_when_the_fight_has_turned_they_listen_better(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        foe = _foes(session, encounter)[0]
        foe.current_hp = 60
        session.add(foe)
        session.commit()
        context = json.loads(_try(session, encounter, "Give up!", _talk()).context_json)
        assert context["helped_by"] == "The fight has turned" and context["hindered_by"]


def test_beasts_want_food_and_the_dead_want_nothing(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, "wolf")
        pending = _try(
            session,
            encounter,
            "I toss it the mutton",
            _talk(offers=True, gives="the leg of mutton"),
        )
        assert pending.skill == "Animal Handling" and pending.ability == "Wisdom"
        assert "hands over leg of mutton" in " ".join(_land(session, encounter, pending))
    with Session(engine) as session:
        encounter = _fight(session, "skeleton")
        with pytest.raises(ValidationError, match="can't be reasoned with"):
            _try(session, encounter, "Peace!", _talk())
        assert encounter_detail(session, encounter.campaign_id)["round_number"] == 1


def test_you_cannot_offer_what_you_have_not_got(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        with pytest.raises(ValidationError, match="doesn't have 500 gp"):
            _try(session, encounter, "500 gold!", _talk(offers=True, gives="500 gold"))


def test_too_much_is_refused_and_a_blow_is_a_blow(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        with pytest.raises(ValidationError, match="more than"):
            _try(session, encounter, "I make its head explode", StuntOutput(does="impossible"))
        pending = _try(session, encounter, "I stab it", StuntOutput(does="attack"))
        assert pending.action_text == "weapon attack" and pending.ability == "Combat"


def test_training_counts_as_in_any_check(engine) -> None:
    """Reliable Talent belongs to checks, and this is one."""
    with Session(engine) as session:
        encounter = _fight(session)
        hero = session.exec(select(Character)).one()
        hero.character_class, hero.level = "Rogue", 7
        hero.skills_json = json.dumps(["Sleight of Hand"])
        session.add(hero)
        session.commit()
        pending = _try(session, encounter, SAND, _trick("blinded"))
        ready = prepare_roll_resolution(
            session, campaign_id=encounter.campaign_id, pending_roll_id=pending.id,
            idempotency_key="r", random_source=Die(4),
        )  # fmt: skip
        assert ready.dice_roll.total == 10 + ready.dice_roll.modifier


def test_without_the_model_the_game_goes_on(engine) -> None:
    class Down:
        utility_model = "x"

        async def chat_structured(self, *_a, **_k):
            raise ModelUnavailableError("off")

    assert asyncio.run(judge(Down(), "", "", "I offer him 20 gold")).does == "talk"
    assert guess("I kick the table over").effect == "opening"


def test_the_referee_sees_the_fight_and_the_pack(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, names=("Rusk",))
        _system, user = question(session, encounter.campaign_id, encounter.id, "k", SAND)
        assert "Rusk (unhurt, up close)" in user and "leg of mutton" in user and SAND in user
        with pytest.raises(ValidationError, match="in a few words"):
            question(session, encounter.campaign_id, encounter.id, "k", "?!")


def test_meat_for_the_wolves_is_an_offer(engine) -> None:
    with Session(engine) as session:
        encounter = _fight(session, "wolf")
        found = StuntOutput(does="trick", skill="Sleight of Hand", effect="busy", offers=True,
                            gives="the mutton")  # fmt: skip
        assert _try(session, encounter, "I toss them the mutton", found).skill == "Animal Handling"


@pytest.mark.parametrize(
    ("words", "said", "effect"),
    [
        ("I cut the rope that holds the chandelier", "restrained", "hurt"),
        ("I smash my lantern over his head", "prone", "hurt"),
        ("I push the bookcase onto him", "restrained", "hurt"),
        ("I throw my net over him", "restrained", "restrained"),
        ("I set the curtains on fire to distract him", "opening", "opening"),
        ("I wave burning straw at it", "frightened", "frightened"),
    ],
)
def test_what_is_heavy_or_hot_hurts(engine, words: str, said: str, effect: str) -> None:
    with Session(engine) as session:
        encounter = _fight(session)
        assert (
            rule(session, encounter.campaign_id, encounter.id, words, _trick(said)).effect == effect
        )


def test_a_story_move_waits_until_the_fight_is_over(engine) -> None:
    from dndllm26.core.errors import ConflictError
    from dndllm26.game.play import prepare_action

    with Session(engine) as session:
        encounter = _fight(session)
        opening = session.exec(select(CampaignOpening)).one()
        opening.status = "complete"
        session.add(opening)
        session.commit()
        with pytest.raises(ConflictError, match="Try anything"):
            prepare_action(
                session, campaign_id=encounter.campaign_id, idempotency_key="m",
                action="I go shopping.",
            )  # fmt: skip

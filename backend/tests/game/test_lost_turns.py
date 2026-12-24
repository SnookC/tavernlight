"""Conditions that cost a turn, by the book: paralysis, sleep, confusion, webs. And the dice that
Bless and Bardic Inspiration add."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.db.models import PendingRoll
from dndllm26.game import combat
from dndllm26.game.spell_states import hold
from dndllm26.game.combat import _run_automatic_turns, prepare_combat_action
from dndllm26.game.play import prepare_roll_resolution
from tests.game.test_magic_in_fights import Fixed, begin, foe, held, me
from tests.game.test_two_dice import Rolls


def _conditions(item) -> list[str]:
    return json.loads(item.conditions_json)


def _state(session: Session, item, *conditions: str, **notes: object) -> None:
    item.conditions_json = json.dumps(list(conditions))
    item.resources_json = json.dumps({**held(item), **notes})
    session.add(item)
    session.commit()


def test_a_paralyzed_hero_loses_the_turn_and_the_fight_goes_on(engine, monkeypatch) -> None:
    saves = iter([3, 20])  # the first save fails, the second works
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        mine = me(session, encounter)
        mine.max_hp = mine.current_hp = 400
        _state(session, mine, "paralyzed", paralyzed_dc=10)
        monkeypatch.setattr(combat, "_save_total", lambda *_a, **_k: next(saves))
        events: list[str] = []
        _run_automatic_turns(session, encounter, events)
        assert sum("can't move, and the turn is lost" in line for line in events) == 2
        assert any("Feeling floods back" in line for line in events)
        assert "paralyzed" not in _conditions(mine)
        assert encounter.round_number == 4  # three rounds of ogre before the hero can act


def test_blows_on_a_paralyzed_hero_are_critical(engine, monkeypatch) -> None:
    from dndllm26.game import edges
    from dndllm26.game.dice import roll_formula

    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        mine = me(session, encounter)
        mine.max_hp = mine.current_hp = 400
        _state(session, mine, "paralyzed", paralyzed_dc=1)
        for module in (combat, edges):
            monkeypatch.setattr(
                module, "roll_formula", lambda f, **_k: roll_formula(f, random_source=Fixed(15))
            )
        events: list[str] = []
        _run_automatic_turns(session, encounter, events)
        assert any("lands a critical hit" in line for line in events)


def test_a_sleeper_sleeps_until_hurt_or_shaken(engine, monkeypatch) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit", "bandit"], "longsword")
        everyone = combat._combatants(session, encounter.id)
        first, second = [item for item in everyone if item.side == "enemy"]
        combat._add_condition(first, "sleeping")
        assert combat.wakes_a_friend(second, everyone, [], dice=Rolls(2)) is False
        events: list[str] = []
        assert combat.wakes_a_friend(second, everyone, events, dice=Rolls(1)) is True
        assert "shaking" in events[0] and "sleeping" not in _conditions(first)
        second.resources_json = json.dumps({"enemy_key": "wolf"})
        combat._add_condition(first, "sleeping")
        assert combat.wakes_a_friend(second, everyone, [], dice=Rolls(1)) is False  # not a beast


@pytest.mark.parametrize(
    ("d10", "lost", "said"),
    [(4, True, "wanders in confusion"), (8, True, "lashes out in confusion at"), (9, False, "")],
)
def test_the_confused_roll_on_the_books_table(engine, d10, lost, said) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit", "bandit"], "longsword")
        everyone = combat._combatants(session, encounter.id)
        first, second = [item for item in everyone if item.side == "enemy"]
        _state(session, first, "confused", confusion_dc=15)
        events: list[str] = []
        dice = Rolls(d10, *([1, 3, 3] if d10 in {7, 8} else []), 2)
        assert combat.confused_turn(first, everyone, events, dice=dice) is lost
        assert said in " ".join(events)
        assert (second.current_hp < second.max_hp) is (d10 == 8)
        assert "confused" in _conditions(first)  # rolled a 2 on the save


def test_a_webbed_foe_tears_free_or_fights_on(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        ogre = foe(session, encounter)
        _state(session, ogre, "restrained")
        hold(ogre, "restrained", dc=13, lasts="tear", label="Web")
        assert combat.webbed_turn(ogre, [], dice=Rolls(2)) is False  # fights where it stands
        events: list[str] = []
        assert combat.webbed_turn(ogre, events, dice=Rolls(1, 3)) is True
        assert "stays stuck" in events[0] and "restrained" in _conditions(ogre)
        assert combat.webbed_turn(ogre, events, dice=Rolls(1, 18)) is True
        assert "restrained" not in _conditions(ogre)


def _attack(session: Session, encounter, dice) -> tuple[PendingRoll, object]:
    pending, _ = prepare_combat_action(
        session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
        idempotency_key="swing", action_id="weapon_attack",
        target_id=foe(session, encounter).id, destination_lane=None,
    )  # fmt: skip
    result = prepare_roll_resolution(
        session, campaign_id=encounter.campaign_id, pending_roll_id=pending.id,
        idempotency_key="roll", random_source=dice,
    )  # fmt: skip
    session.refresh(pending)
    return pending, result.dice_roll


def test_bless_adds_a_d4_to_the_roll(engine, monkeypatch) -> None:
    from dndllm26.game import play

    real = play.roll_formula
    monkeypatch.setattr(
        play, "roll_formula",
        lambda f, *, random_source=None: real(f, random_source=random_source or Fixed(3)),
    )  # fmt: skip
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        mine = me(session, encounter)
        _state(session, mine, "blessed")
        pending, roll = _attack(session, encounter, Rolls(9))
        assert pending.formula == f"1d20+{mine.attack_bonus}"
        assert roll.total == 9 + mine.attack_bonus + 3


def test_bardic_inspiration_turns_a_miss_into_a_hit_and_is_spent(engine, monkeypatch) -> None:
    from dndllm26.game import play

    real = play.roll_formula
    monkeypatch.setattr(
        play, "roll_formula",
        lambda f, *, random_source=None: real(f, random_source=random_source or Fixed(6)),
    )  # fmt: skip
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        mine = me(session, encounter)
        _state(session, mine, "inspired", inspiration_die="1d6")
        need = combat._effective_defense(foe(session, encounter)) - mine.attack_bonus
        pending, roll = _attack(session, encounter, Rolls(need - 2))
        assert roll.outcome == "success"
        assert json.loads(pending.context_json)["inspiration_used"] is True


def test_someone_asleep_cannot_jump_clear_of_a_fireball(engine) -> None:
    from dndllm26.game.bosses import _spell_save

    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword")
        ogre = foe(session, encounter)
        _state(session, ogre, "sleeping")
        assert _spell_save(ogre, Rolls(20), "dexterity") < 0
        assert _spell_save(ogre, Rolls(20), "wisdom") > 10
        _state(session, ogre, "restrained")
        assert _spell_save(ogre, Rolls(18, 4), "dexterity") < 10


def test_each_foe_can_have_its_own_edge(engine) -> None:
    from dndllm26.game.combat import encounter_detail

    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit", "bandit"], "longsword")
        first = foe(session, encounter)
        _state(session, first, "prone")
        swing = next(
            action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
            if action["id"] == "weapon_attack"
        )
        assert swing["edges"] == {str(first.id): "Advantage: Prone"}
        assert "edge" not in swing

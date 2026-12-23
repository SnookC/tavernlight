from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

import dndllm26.game.combat as combat_module
import dndllm26.game.fate as fate_module
from dndllm26.db.models import Character, Combatant, DiceRoll, Encounter, FallenHero, WorldState
from dndllm26.game import style
from dndllm26.game.combat import apply_combat_roll, enemy_key, lose_fight, prepare_combat_action
from dndllm26.game.dice import RollResult
from dndllm26.game.fate import apply_defeat, fate_for
from dndllm26.game.history import needs_successor
from tests.game.party import make_party


@pytest.fixture(autouse=True)
def _true_style():
    style.configure("true")
    yield
    style.configure("true")


class Dice:
    """Scripted dice: each roll returns the next total, then `default` forever."""

    def __init__(self, totals: list[int], default: int = 1) -> None:
        self.totals = list(totals)
        self.default = default

    def __call__(self, formula: str, **_kwargs) -> RollResult:
        total = self.totals.pop(0) if self.totals else self.default
        return RollResult(formula, [max(1, min(20, total))], 0, total)


def script(monkeypatch, totals: list[int], default: int = 1) -> Dice:
    dice = Dice(totals, default)
    monkeypatch.setattr(combat_module, "roll_formula", dice)
    monkeypatch.setattr(fate_module, "roll_formula", dice)
    return dice


def fight(session: Session, enemies=("wolf",), hero_hp=10, ally_hp=10, enemy_hp=30, companions=1):
    """Hero acts first (init 20), companions next (15), enemies last (10)."""
    campaign_id = make_party(session, companions)
    encounter = Encounter(campaign_id=campaign_id, name="Test fight")
    session.add(encounter)
    session.flush()
    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        hp = hero_hp if character.role == "protagonist" else ally_hp
        character.current_hp = hp
        character.inventory_json = json.dumps(["Longsword", "Purse of 20 gp"])
        session.add(character)
        session.add(
            Combatant(
                encounter_id=encounter.id,
                character_id=character.id,
                name=character.name,
                side="party",
                initiative=20 if character.role == "protagonist" else 15,
                max_hp=character.max_hp,
                current_hp=hp,
                armor_class=12,
                attack_bonus=4,
                damage_formula="1d8+2",
            )
        )
    for index, key in enumerate(enemies):
        session.add(
            Combatant(
                encounter_id=encounter.id,
                name=f"{key.title()} {index + 1}",
                side="enemy",
                initiative=10,
                max_hp=max(enemy_hp, 1),
                current_hp=enemy_hp,
                armor_class=12,
                attack_bonus=4,
                damage_formula="1d6",
                resources_json=json.dumps({"enemy_key": key}),
            )
        )
    encounter.turn_index = 0
    session.add(encounter)
    session.commit()
    return campaign_id, encounter


def hero_combatant(session: Session, encounter: Encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.initiative == 20)
    ).one()


def party(session: Session, campaign_id: int) -> list[Character]:
    return list(session.exec(select(Character).where(Character.campaign_id == campaign_id)))


@pytest.mark.parametrize(
    ("keys", "fate"),
    [
        (["bandit"], "robbed"),
        (["goblin", "bandit"], "captured"),
        (["cultist"], "captured"),
        (["bandit", "wolf"], "killed"),
        (["skeleton"], "killed"),
        (["ogre", "goblin"], "killed"),
    ],
)
def test_fate_follows_the_deadliest_foe(keys, fate) -> None:
    assert fate_for(keys) == fate


def test_enemy_type_is_remembered_with_a_name_fallback(engine) -> None:
    with Session(engine) as session:
        _campaign_id, encounter = fight(session, enemies=("goblin",))
        enemy = session.exec(select(Combatant).where(Combatant.side == "enemy")).one()
        assert enemy_key(enemy) == "goblin"
        assert (
            enemy_key(
                Combatant(
                    encounter_id=1,
                    name="Hungry wolves",
                    side="enemy",
                    max_hp=1,
                    current_hp=1,
                    armor_class=10,
                )
            )
            == "wolf"
        )


def test_companion_stabilizes_the_dying_hero_instead_of_attacking(engine, monkeypatch) -> None:
    script(monkeypatch, [15])  # Medicine check succeeds; everything after misses
    with Session(engine) as session:
        _campaign_id, encounter = fight(session, hero_hp=0)
        events: list[str] = []
        combat_module._run_automatic_turns(session, encounter, events)
        assert events[0] == "Ally0 stabilizes Ash."
        # Stable heroes have no turn: the fight plays out, then they come to.
        assert "The fighting breaks off." in events
        assert "Ash comes to with 1 HP." in events
        assert hero_combatant(session, encounter).current_hp == 1


def test_companions_fight_on_after_hero_dies(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=30)  # every companion attack hits hard
    with Session(engine) as session:
        campaign_id, encounter = fight(session, hero_hp=0, enemy_hp=1)
        hero = hero_combatant(session, encounter)
        hero.death_failures = 2
        session.add(hero)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=campaign_id,
            encounter_id=encounter.id or 0,
            idempotency_key="death-save-1",
            action_id="death_save",
            target_id=None,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            formula="1d20",
            rolls_json="[5]",
            modifier=0,
            total=5,
            dc=10,
            outcome="failure",
            reason="Death save",
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id or 0, roll)

        assert "Ash dies." in events
        session.refresh(encounter)
        assert encounter.status == "victory"
        assert needs_successor(session, campaign_id)
        fallen = session.exec(select(FallenHero)).one()
        assert fallen.name == "Ash" and "Wolf" in fallen.cause
        assert [c.name for c in party(session, campaign_id)] == ["Ally0"]


def test_three_death_save_successes_stabilize_without_ending_the_fight(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=1)
    with Session(engine) as session:
        campaign_id, encounter = fight(session, hero_hp=0)
        hero = hero_combatant(session, encounter)
        hero.death_successes = 2
        session.add(hero)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=campaign_id,
            encounter_id=encounter.id or 0,
            idempotency_key="death-save-2",
            action_id="death_save",
            target_id=None,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            formula="1d20",
            rolls_json="[14]",
            modifier=0,
            total=14,
            dc=10,
            outcome="success",
            reason="Death save",
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id or 0, roll)
        assert "Ash stabilizes." in events
        assert "The party was rescued after the battle." not in events
        state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
        assert state.current_location != "A place of recovery"


def test_won_fight_wakes_downed_companions(engine) -> None:
    with Session(engine) as session:
        campaign_id, encounter = fight(session, ally_hp=0)
        events: list[str] = []
        combat_module._finish_victory(session, encounter, events)
        ally = next(c for c in party(session, campaign_id) if c.role == "companion")
        assert ally.current_hp == 1 and encounter.status == "victory"


def test_goblins_capture_the_fallen(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=15)  # every death save succeeds
    with Session(engine) as session:
        campaign_id, encounter = fight(session, enemies=("goblin",), hero_hp=0, ally_hp=0)
        events: list[str] = []
        assert apply_defeat(session, encounter, events) == []
        session.commit()
        state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
        assert state.current_location == "Captive of the goblins"
        assert state.active_objective == "Escape the goblins."
        for member in party(session, campaign_id):
            assert member.current_hp == 1 and "wounded" in json.loads(member.conditions_json)
            assert json.loads(member.inventory_json) == []
        assert encounter.status == "defeat"


def test_bandits_leave_the_party_for_dead_and_death_saves_decide(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=2)  # every death save fails
    with Session(engine) as session:
        campaign_id, encounter = fight(session, enemies=("bandit",), hero_hp=0, ally_hp=0)
        events: list[str] = []
        dead = apply_defeat(session, encounter, events)
        session.commit()
        assert len(dead) == 2 and party(session, campaign_id) == []
        causes = {f.cause for f in session.exec(select(FallenHero))}
        assert causes == {"Robbed and left for dead by a bandit."}
        assert needs_successor(session, campaign_id)


def test_wolves_kill_the_fallen(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=20)  # even perfect death saves don't matter
    with Session(engine) as session:
        campaign_id, encounter = fight(session, enemies=("wolf", "bandit"), hero_hp=0, ally_hp=0)
        events: list[str] = []
        assert len(apply_defeat(session, encounter, events)) == 2
        session.commit()
        assert {f.cause for f in session.exec(select(FallenHero))} == {"Killed by a wolf."}


def test_easy_style_keeps_rescue(engine) -> None:
    style.configure("easy")
    with Session(engine) as session:
        campaign_id, encounter = fight(session, enemies=("wolf",), hero_hp=0, ally_hp=0)
        events: list[str] = []
        lose_fight(session, encounter, events)
        session.commit()
        state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
        assert state.current_location == "A place of recovery"
        assert len(party(session, campaign_id)) == 2


def test_a_lone_killer_is_named_as_one(engine, monkeypatch) -> None:
    script(monkeypatch, [], default=20)
    with Session(engine) as session:
        _campaign_id, encounter = fight(session, enemies=("wolf",), hero_hp=0, ally_hp=0)
        events: list[str] = []
        apply_defeat(session, encounter, events)
        session.commit()
        assert {f.cause for f in session.exec(select(FallenHero))} == {"Killed by a wolf."}
        assert "The wolf finishes off the fallen." in events

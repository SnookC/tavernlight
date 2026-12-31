"""Outside fights, falls, traps and poison really hurt; potions really heal; 0 HP is deadly."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, FallenHero, Turn
from dndllm26.game.harm import apply_harm, parse_amount
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


class Dice:
    """Hands out the given rolls in order (the game's dice are otherwise truly random)."""

    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, low: int, high: int) -> int:
        value = self.rolls.pop(0)
        assert low <= value <= high
        return value


def _party(session: Session, companions: int = 0) -> tuple[int, Character]:
    campaign_id = make_party(session, companions=companions)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).one()
    return campaign_id, hero


def _update(**fields: tuple[str, ...]) -> WorldUpdate:
    return WorldUpdate(location="Cliff", objective="Climb", summary="A fall.", choices=(), **fields)


def _notes(session: Session, campaign_id: int) -> list[str]:
    return [
        turn.content
        for turn in session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id, Turn.speaker == "System")
        ).all()
    ]


def test_parse_reads_name_dice_and_cause() -> None:
    assert parse_amount("Ash: 2d6 - fell from the wall") == ("Ash", "2d6", "fell from the wall")
    assert parse_amount("Ash: 3 - burned by the brazier") == ("Ash", "3", "burned by the brazier")
    assert parse_amount("Ash: 2d4+2") == ("Ash", "2d4+2", "")
    assert parse_amount("A quiet moment passes.") is None
    assert parse_amount("Ash: a lot") is None
    assert parse_amount("Ash: 40d6 - absurd") is None
    assert parse_amount("Ash: 500 - absurd") is None


def test_a_fall_costs_rolled_hit_points(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp = hero.current_hp = 12
        session.add(hero)
        apply_harm(
            session, campaign_id, _update(harm=("Ash: 2d6 - fell from the wall",)), Dice(3, 4)
        )
        session.refresh(hero)
        assert hero.current_hp == 5
        assert "Ash takes 7 damage (2d6: 3 + 4), fell from the wall. HP 5/12." in _notes(
            session, campaign_id
        )


def test_a_potion_heals_but_never_past_max(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp, hero.current_hp = 12, 9
        session.add(hero)
        apply_harm(
            session, campaign_id, _update(healing=("Ash: 2d4+2 - potion of healing",)), Dice(4, 3)
        )
        session.refresh(hero)
        assert hero.current_hp == 12
        assert "Ash regains 3 HP (2d4+2: 4 + 3 + 2), potion of healing. HP 12/12." in _notes(
            session, campaign_id
        )


def test_conditions_come_and_go_with_the_story(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        apply_harm(
            session,
            campaign_id,
            _update(conditions_gained=("Ash: poisoned", "Ash: sleepy", "Nobody: prone")),
        )
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == ["poisoned"]
        apply_harm(session, campaign_id, _update(conditions_lost=("Ash: Poisoned",)))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == []


def test_dropping_to_zero_alone_means_death_saves_and_three_failures_is_death(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp, hero.current_hp = 12, 4
        session.add(hero)
        apply_harm(
            session, campaign_id, _update(harm=("Ash: 6 - the trap's blades",)), Dice(5, 12, 2, 9)
        )
        fallen = session.exec(select(FallenHero).where(FallenHero.campaign_id == campaign_id)).all()
        assert [hero.name for hero in fallen] == ["Ash"]
        notes = " ".join(_notes(session, campaign_id))
        assert "Death saves: 5 fail, 12 pass, 2 fail, 9 fail." in notes and "Ash dies" in notes


def test_three_successes_means_you_come_to_with_one_hp(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp, hero.current_hp = 12, 4
        session.add(hero)
        apply_harm(
            session, campaign_id, _update(harm=("Ash: 6 - a falling beam",)), Dice(11, 3, 15, 10)
        )
        session.refresh(hero)
        assert hero.current_hp == 1
        assert "unconscious" not in hero.conditions_json
        assert "stable" in " ".join(_notes(session, campaign_id))


def test_a_natural_one_counts_twice_and_a_twenty_wakes_you(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp, hero.current_hp = 12, 2
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 3 - a poisonous thorn",)), Dice(1, 20))
        session.refresh(hero)
        assert hero.current_hp == 1
        assert "Death saves: 1 fail (counts twice), 20 wakes." in " ".join(
            _notes(session, campaign_id)
        )


def test_massive_damage_kills_outright(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp, hero.current_hp = 10, 3
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 13 - crushed by the portcullis",)))
        assert session.exec(select(FallenHero).where(FallenHero.name == "Ash")).first() is not None


def test_a_conscious_companion_can_stabilise_you(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session, companions=1)
        hero.max_hp, hero.current_hp = 12, 2
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 4 - a crossbow trap",)), Dice(14))
        session.refresh(hero)
        assert hero.current_hp == 1
        assert "Ally0 stabilises Ash (Medicine 14" in " ".join(_notes(session, campaign_id))


def test_nothing_happens_during_a_fight(engine) -> None:
    from dndllm26.db.models import Encounter

    with Session(engine) as session:
        campaign_id, hero = _party(session)
        session.add(Encounter(campaign_id=campaign_id, status="active"))
        session.commit()
        before = hero.current_hp
        apply_harm(session, campaign_id, _update(harm=("Ash: 5 - a blade",)))
        session.refresh(hero)
        assert hero.current_hp == before


def test_the_gm_is_told_harm_is_real_and_the_helper_reports_it(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages

    with Session(engine) as session:
        campaign_id, _hero = _party(session)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        system, _story = build_dm_prompt(context, "I climb.", [])
        assert "the game rolls the damage" in system
        _system, helper = build_world_update_messages("You fall.", context.world)
        for field in ("harm", "healing", "conditions_gained", "conditions_lost"):
            assert field in helper


def test_a_turn_that_says_you_fell_really_hurts(engine) -> None:
    from dndllm26.game.play import persist_narrative, prepare_action

    with Session(engine) as session:
        campaign_id, hero = _party(session)
        before = hero.current_hp
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="h-0001",
            action="I climb.",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        persist_narrative(
            session,
            request_id=action.request_id,
            dm_text="You slip.",
            world_update=_update(harm=("Ash: 1 - scraped knees",)),
        )
        session.commit()
        session.refresh(hero)
        assert hero.current_hp == before - 1


def test_only_new_injuries_and_castings_are_reported() -> None:
    from dndllm26.game import prompts

    assert "never an injury from an earlier turn" in prompts._HARM_TRACKING
    assert "never one cast in an earlier turn" in prompts._SPELL_TRACKING


def test_the_same_injury_reported_again_next_turn_is_not_applied_twice(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.max_hp = hero.current_hp = 12
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 3 - fell from the wall",)))
        apply_harm(session, campaign_id, _update(harm=("Ash: 3 - fell from the wall",)))
        session.refresh(hero)
        assert hero.current_hp == 9
        apply_harm(session, campaign_id, _update(harm=("Ash: 2 - a goblin's thrown rock",)))
        session.refresh(hero)
        assert hero.current_hp == 7


def test_a_tiefling_takes_half_from_a_burn_and_a_dwarf_from_poison(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.ancestry, hero.max_hp, hero.current_hp = "Tiefling", 20, 20
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 8 - burned by the brazier",)))
        session.refresh(hero)
        assert hero.current_hp == 16
        assert any("resists fire" in note for note in _notes(session, campaign_id))
        hero.ancestry = "Dwarf"
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 6 - a poisonous thorn",)))
        session.refresh(hero)
        assert hero.current_hp == 13


def test_a_half_orc_shrugs_off_a_fall_that_would_drop_them(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.ancestry, hero.max_hp, hero.current_hp = "Half-Orc", 20, 5
        session.add(hero)
        apply_harm(session, campaign_id, _update(harm=("Ash: 9 - fell from the wall",)))
        session.refresh(hero)
        assert hero.current_hp == 1
        assert any("Relentless Endurance" in note for note in _notes(session, campaign_id))
        assert json.loads(hero.resources_json)["relentless_used"] is True

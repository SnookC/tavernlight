"""4th- and 5th-level spells for high-level casters, including a heal for the whole party."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Hero
from dndllm26.game.action_help import describe_action
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.catalog import ABILITIES, CLASSES, build_hero_sheet
from dndllm26.game.combat import apply_combat_roll, prepare_combat_action, start_encounter
from dndllm26.game.spellcasting import known_spells


def test_casters_learn_their_high_level_spells_on_time() -> None:
    assert {"ice_storm", "cone_of_cold"} <= set(CLASSES["Wizard"]["actions"])
    assert {"guardian_of_faith", "mass_cure_wounds"} <= set(CLASSES["Cleric"]["actions"])
    assert {"confusion", "mass_cure_wounds"} <= set(CLASSES["Bard"]["actions"])
    assert "lightning_arrow" in CLASSES["Ranger"]["actions"]
    wizard = Character(campaign_id=1, name="Iris", character_class="Wizard", level=6)
    assert "Ice Storm" not in [name for name, _level in known_spells(wizard)]
    wizard.level = 9
    names = [name for name, _level in known_spells(wizard)]
    assert "Ice Storm" in names and "Cone of Cold" in names
    assert (
        describe_action("mass_cure_wounds")
        == "5th-level spell (from level 9). Heal the whole party: 3d8+3 HP."
    )


def test_mass_cure_wounds_heals_everyone_in_a_fight(engine) -> None:
    with Session(engine) as session:
        heroes = []
        for name, klass in (("Tobin", "Cleric"), ("Wren", "Fighter")):
            sheet = build_hero_sheet("Human", klass)
            hero = Hero(
                name=name,
                ancestry="Human",
                character_class=klass,
                backstory="Brave.",
                **{ability: sheet[ability] for ability in ABILITIES},
                max_hp=sheet["max_hp"],
                armor_class=sheet["armor_class"],
                speed=sheet["speed"],
            )
            session.add(hero)
            session.flush()
            heroes.append(hero)
        campaign = create_campaign(
            session,
            title="High",
            setting="A keep",
            tone="heroic",
            protagonist_id=heroes[0].id or 0,
            companion_ids=[heroes[1].id or 0],
            lore_document_ids=[],
        )
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign.id)
        ).all():
            character.level = 9
            character.max_hp = 60
            session.add(character)
        session.flush()
        encounter = start_encounter(session, campaign.id or 0, ["bandit"])
        party = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).all()
        for member in party:
            member.max_hp, member.current_hp = 60, 20
            session.add(member)
        session.flush()
        pending, _replayed = prepare_combat_action(
            session,
            campaign_id=campaign.id or 0,
            encounter_id=encounter.id or 0,
            idempotency_key="mass-heal-1",
            action_id="mass_cure_wounds",
            target_id=None,
            destination_lane=None,
        )
        roll = DiceRoll(
            campaign_id=campaign.id or 0,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[5, 5, 5]",
            modifier=3,
            total=18,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id or 0, roll)
        # Everyone is healed before the enemies' turn (which may hit back).
        assert "Tobin restores 18 HP to Tobin." in events
        assert "Tobin restores 18 HP to Wren." in events


def test_a_spell_can_use_a_higher_slot_when_its_own_are_gone() -> None:
    from dndllm26.game.catalog import slot_for

    assert slot_for({"1": 0, "2": 1, "3": 2}, "1") == "2"
    assert slot_for({"1": 2, "2": 1}, "1") == "1"
    assert slot_for({"1": 0, "2": 0}, "1") is None
    assert slot_for({"1": 3}, "2") is None


def test_fights_offer_and_spend_a_higher_slot(engine) -> None:
    import json

    from dndllm26.game.combat import encounter_detail

    with Session(engine) as session:
        sheet = build_hero_sheet("Human", "Cleric")
        hero = Hero(
            name="Tobin",
            ancestry="Human",
            character_class="Cleric",
            backstory="Brave.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Slots",
            setting="A keep",
            tone="heroic",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        tobin = session.exec(select(Character).where(Character.campaign_id == campaign.id)).one()
        tobin.level = 3
        tobin.resources_json = json.dumps({"spell_slots": {"1": 0, "2": 1}})
        session.add(tobin)
        session.flush()
        encounter = start_encounter(session, campaign.id or 0, ["bandit"])
        detail = encounter_detail(session, campaign.id or 0)
        actions = {item["id"]: item for item in detail["legal_actions"]}
        assert "cure_wounds" in actions
        prepare_combat_action(
            session,
            campaign_id=campaign.id or 0,
            encounter_id=encounter.id or 0,
            idempotency_key="upcast-1",
            action_id="cure_wounds",
            target_id=None,
            destination_lane=None,
        )
        session.refresh(tobin)
        assert json.loads(tobin.resources_json)["spell_slots"] == {"1": 0, "2": 0}

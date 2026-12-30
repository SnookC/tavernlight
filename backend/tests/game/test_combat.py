from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Combatant, DiceRoll, Hero
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.catalog import ABILITIES, build_hero_sheet
from dndllm26.game.combat import (
    apply_combat_roll,
    assess_combat,
    balanced_enemy_keys,
    encounter_detail,
    prepare_combat_action,
    start_encounter,
    _action_roll_formula,
    _effective_defense,
)
import dndllm26.game.combat as combat_module


def test_mage_armor_and_restrained_modify_engine_calculations() -> None:
    combatant = Combatant(
        encounter_id=1,
        name="Wizard",
        side="party",
        lane="back",
        max_hp=8,
        current_hp=8,
        armor_class=12,
        dexterity_modifier=2,
        attack_bonus=5,
        conditions_json='["mage_armor", "restrained"]',
    )
    assert _effective_defense(combatant) == 15  # 13 + Dex 2: being stuck gives foes advantage
    assert _action_roll_formula(combatant, {"kind": "attack"}) == "1d20+5"


def _fighter(*conditions: str) -> Combatant:
    return Combatant(
        encounter_id=1,
        name="Ash",
        side="party",
        lane="front",
        max_hp=12,
        current_hp=12,
        armor_class=16,
        dexterity_modifier=1,
        attack_bonus=5,
        conditions_json=json.dumps(list(conditions)),
    )


def test_conditions_from_outside_fights_count_in_fights() -> None:
    """They tilt the dice (edges.py) and leave the numbers alone."""
    from dndllm26.game.edges import swing_edges

    foe = _fighter()
    foe.side = "enemy"
    for state, spoiled in (("poisoned", True), ("frightened", True), ("wounded", False)):
        hurt = _fighter(state)
        assert _action_roll_formula(hurt, {"kind": "attack"}) == "1d20+5"
        assert bool(swing_edges(hurt, foe, [hurt, foe], melee=True)[1]) is spoiled
    assert _effective_defense(_fighter("prone")) == 16


def test_combat_action_applies_once_and_automates_round(engine) -> None:
    with Session(engine) as session:
        sheet = build_hero_sheet("Dwarf", "Fighter")
        hero = Hero(
            name="Borin",
            ancestry="Dwarf",
            character_class="Fighter",
            backstory="A steadfast guardian.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Combat test",
            setting="A ruined road",
            tone="heroic",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        encounter = start_encounter(session, campaign.id or 0, ["bandit"])
        detail = encounter_detail(session, campaign.id or 0)
        assert detail is not None
        actions = {item["id"]: item for item in detail["legal_actions"]}
        assert actions["dodge"]["target_type"] == "self"
        assert "action_surge" not in actions
        target = next(item for item in detail["combatants"] if item["side"] == "enemy")
        pending, replayed = prepare_combat_action(
            session,
            campaign_id=campaign.id or 0,
            encounter_id=encounter.id or 0,
            idempotency_key="combat-action-1",
            action_id="weapon_attack",
            target_id=int(target["id"]),
            destination_lane=None,
        )
        assert replayed is False
        replay, replayed = prepare_combat_action(
            session,
            campaign_id=campaign.id or 0,
            encounter_id=encounter.id or 0,
            idempotency_key="combat-action-1",
            action_id="weapon_attack",
            target_id=int(target["id"]),
            destination_lane=None,
        )
        assert replay.id == pending.id
        assert replayed is True
        with pytest.raises(ConflictError, match="different combat action"):
            prepare_combat_action(
                session,
                campaign_id=campaign.id or 0,
                encounter_id=encounter.id or 0,
                idempotency_key="combat-action-1",
                action_id="dodge",
                target_id=None,
                destination_lane=None,
            )
        roll = DiceRoll(
            campaign_id=campaign.id or 0,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[20]",
            modifier=5,
            total=25,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        first_events = apply_combat_roll(session, pending.id or 0, roll)
        second_events = apply_combat_roll(session, pending.id or 0, roll)
        assert first_events == second_events
        assert any("hits Bandit" in event for event in first_events)
        refreshed = encounter_detail(session, campaign.id or 0)
        assert refreshed is not None
        assert refreshed["recent_events"][-len(first_events) :] == first_events


def test_non_hostile_model_enemy_proposal_does_not_start_combat() -> None:
    assert not assess_combat(
        "Talk to a nearby merchant",
        "The merchant lowers his voice and glances toward the guards.",
        model_enemy_keys=["goblin"] * 6,
    ).starts
    assert assess_combat(
        "Attack the goblin",
        "The goblin bares its teeth.",
        model_enemy_keys=["goblin"],
    ).starts


def test_committed_hostility_does_not_depend_on_model_candidates() -> None:
    known = (
        "Soldiers (mismatched armor)",
        "Soldier (mismatched armor, charging)",
        "Barmaid (grim expression)",
    )
    assessment = assess_combat("Engage the soldier", known_npcs=known)
    assert assessment.starts
    assert assessment.enemy_keys == ("guard",)  # soldiers fight with guard statistics
    assert assessment.display_names == ("Soldier",)
    assert assessment.trigger == "player_commitment"


def test_explicit_role_target_becomes_display_identity_without_npc_memory() -> None:
    assessment = assess_combat("Attack the closest guard")
    assert assessment.starts
    assert assessment.enemy_keys == ("guard",)
    assert assessment.display_names == ("Guard",)


def test_duel_is_limited_to_named_opponent() -> None:
    assessment = assess_combat(
        "Accept the one-on-one duel",
        model_enemy_keys=("bandit", "bandit", "cultist"),
        model_names=("Captain Rusk", "Guard", "Watcher"),
        known_npcs=("Captain Rusk (scarred guard captain)", "Guard", "Watcher"),
        context_text="Captain Rusk awaits the answer to his challenge.",
    )
    assert assessment.starts
    assert assessment.duel
    assert assessment.enemy_keys == ("bandit",)
    assert assessment.display_names == ("Captain Rusk",)


@pytest.mark.parametrize(
    "action",
    [
        "Draw my sword and warn the soldier.",
        "Challenge the soldier to a duel.",
        "Look for an opening to strike.",
        "Fight for the workers' rights.",
        "Engage guard in conversation.",
        "Engage the guard in friendly chat.",
        "Engage with the guard and ask about the gate.",
        "Try to talk to the guard.",
    ],
)
def test_preparatory_or_nonviolent_actions_remain_roleplay(action: str) -> None:
    assert not assess_combat(action, known_npcs=("Soldier",)).starts


def test_npc_attack_in_narration_starts_combat_without_model_candidate() -> None:
    assessment = assess_combat(
        "Try to reason with the soldier",
        "The soldier rejects the appeal and lunges at Mira with his spear.",
        known_npcs=("Soldier (mismatched armor)",),
    )
    assert assessment.starts
    assert assessment.trigger == "npc_attack"
    assert assessment.display_names == ("Soldier",)


def test_solo_level_one_threat_budget_limits_enemy_count(engine) -> None:
    with Session(engine) as session:
        sheet = build_hero_sheet("Human", "Rogue")
        hero = Hero(
            name="Solo",
            ancestry="Human",
            character_class="Rogue",
            backstory="Alone.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Solo",
            setting="Road",
            tone="tense",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        assert balanced_enemy_keys(session, campaign.id or 0, ["goblin"] * 6) == ["goblin"]


def test_encounter_preserves_named_npc_identity(engine) -> None:
    with Session(engine) as session:
        sheet = build_hero_sheet("Human", "Fighter")
        hero = Hero(
            name="Mira Voss",
            ancestry="Human",
            character_class="Fighter",
            backstory="A vigilant guardian.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Named foe",
            setting="A guarded road",
            tone="tense",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        encounter = start_encounter(
            session,
            campaign.id or 0,
            ["bandit"],
            ["Captain Rusk"],
        )
        detail = encounter_detail(session, campaign.id or 0)
        assert detail is not None
        enemies = [item for item in detail["combatants"] if item["side"] == "enemy"]
        assert encounter.name == "Conflict with Captain Rusk"
        assert enemies[0]["name"] == "Captain Rusk"


@pytest.mark.real_initiative
def test_encounter_resolves_enemies_ahead_of_hero_in_initiative(engine, monkeypatch) -> None:
    rolls = iter((1, 20))

    class FixedInitiative:
        def randint(self, _minimum: int, _maximum: int) -> int:
            return next(rolls)

    monkeypatch.setattr(combat_module, "SystemRandom", FixedInitiative)
    with Session(engine) as session:
        sheet = build_hero_sheet("Human", "Fighter")
        hero = Hero(
            name="Mira Voss",
            ancestry="Human",
            character_class="Fighter",
            backstory="A vigilant guardian.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Initiative test",
            setting="A tavern duel",
            tone="tense",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        opening_events: list[str] = []
        start_encounter(
            session,
            campaign.id or 0,
            ["bandit"],
            ["Soldier"],
            opening_events,
        )
        detail = encounter_detail(session, campaign.id or 0)
        assert detail is not None
        assert detail["current_combatant_id"] == detail["protagonist_combatant_id"]
        assert opening_events


def test_explicit_enemy_is_not_replaced_by_unrelated_scene_npc() -> None:
    assessment = assess_combat(
        "I attack the goblin.",
        known_npcs=("Lantern keeper",),
        context_text="The lantern keeper sits near the gate.",
        model_enemy_keys=("goblin",),
        model_names=("Goblin",),
    )
    assert assessment.enemy_keys == ("goblin",)
    assert assessment.display_names == ("Goblin",)


def test_fights_say_how_dangerous_they_look() -> None:
    from dndllm26.game.combat import fight_danger

    assert fight_danger(["goblin"], [5, 5]) == "Easy"
    assert fight_danger(["orc", "orc", "orc"], [5, 5]) == "Fair"
    assert fight_danger(["troll"], [5, 5]) == "Hard"
    assert fight_danger(["young_dragon"], [5, 5]) == "Deadly"


def test_the_fight_detail_carries_its_danger(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import encounter_detail, start_encounter
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert encounter_detail(session, campaign_id)["danger"] == "Hard"


def test_a_blow_reduced_to_nothing_reads_as_doing_no_harm() -> None:
    from dndllm26.game.combat import hit_line

    assert hit_line("Goblin", "Mira", 0) == "Goblin hits Mira, but the blow does no harm."
    assert hit_line("Goblin", "Mira", 4) == "Goblin hits Mira for 4 damage."


def test_fighting_a_named_monster_starts_a_fight_with_that_monster() -> None:
    from dndllm26.game.combat import assess_combat

    scene = "Mara watches from the gate."
    npcs = ["Mara, a wary gate keeper"]
    for action, key, name in [
        ("I attack the troll.", "troll", "Troll"),
        ("I fight the owlbear.", "owlbear", "Owlbear"),
        ("We fight the ogre.", "ogre", "Ogre"),
        ("I attack the zombie", "zombie", "Zombie"),
    ]:
        result = assess_combat(action, scene, known_npcs=npcs)
        assert result.starts, action
        assert result.enemy_keys == (key,), action
        assert result.display_names == (name,), action
    zombies = assess_combat("We fight the zombies.", scene, known_npcs=npcs)
    assert zombies.display_names == ("Zombie 1", "Zombie 2")
    harpies = assess_combat("I attack the harpies.", scene, known_npcs=npcs)
    assert harpies.display_names == ("Harpy 1", "Harpy 2")
    wolves = assess_combat("We fight the wolves.", scene, known_npcs=npcs)
    assert wolves.starts and wolves.enemy_keys == ("wolf", "wolf")
    # The model's template is kept, but a bystander in the scene never becomes the foe's name.
    hinted = assess_combat(
        "I attack the troll.", scene, model_enemy_keys=["troll"], known_npcs=npcs
    )
    assert hinted.display_names == ("Troll",)


def test_fighting_words_that_are_not_fights_do_not_start_one() -> None:
    from dndllm26.game.combat import assess_combat

    for action in ["I fight the urge to run.", "I fight back tears.", "I fight off sleep."]:
        assert not assess_combat(action).starts, action


def test_a_monster_named_in_the_action_beats_a_model_guess_of_bandit() -> None:
    from dndllm26.game.combat import assess_combat

    result = assess_combat("I attack the troll.", model_enemy_keys=["bandit"])
    assert result.enemy_keys == ("troll",)
    # Several foes from the model stay as they are.
    crowd = assess_combat("I attack the troll.", model_enemy_keys=["troll", "goblin"])
    assert crowd.enemy_keys == ("troll", "goblin")


def test_a_lone_hero_gets_away_rather_than_leading_a_party(engine) -> None:
    from dndllm26.game.combat import flee_line

    assert flee_line("Mira", alone=True) == "Mira gets away safely."
    assert flee_line("Mira", alone=False) == "Mira leads the party to safety."


def test_a_foe_that_was_crept_up_on_hasnt_noticed() -> None:
    from types import SimpleNamespace

    from dndllm26.game.prompts import comes_unseen

    def turns(*lines: str) -> SimpleNamespace:
        said = [one.partition("|") for one in lines]
        return SimpleNamespace(turns=[SimpleNamespace(speaker=a, content=b) for a, _bar, b in said])

    crept = (
        "Player|I creep on.",
        "Roll|Dexterity (Stealth): 1d20+15 -> [4] = 25 vs DC 15: success",
        "DM|An ape.",
    )
    assert comes_unseen(turns(*crept))
    assert not comes_unseen(turns(*crept, "Player|I sing.", "DM|It looks up."))
    assert not comes_unseen(
        turns("Player|I creep.", "Roll|Dexterity (Stealth): 3 vs DC 15: failure", "DM|Snap.")
    )


@pytest.mark.parametrize(
    ("action", "starts"),
    [
        (
            "A dart, and now the trap has nothing left to shoot. I lift the lid of the first chest.",
            False,
        ),
        ("I have no one to fight today, so I kick the barrel and go home.", False),
        ("I shoot an apple off the fence.", False),
        ("I attack!", True),
        ("I shoot him before he can run.", True),
        ("I stab the bandit.", True),
    ],
)
def test_no_fight_without_a_foe(action: str, starts: bool) -> None:
    """An "Opponent" stepped out of nowhere because a trap had nothing left to shoot."""
    told = "The chest holds gold pieces and gemstones, and shimmers in the dim light."
    assert assess_combat(action, told).starts is starts

"""Rings, cloaks, wands, potions and flasks, played through real fights."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, PendingRoll
from dndllm26.game import combat
from dndllm26.game.combat import encounter_detail, start_encounter
from dndllm26.game.dice import roll_formula
from tests.game.party import make_party, protagonist
from tests.game.test_barbarian_paladin import _resolve


class Fixed:
    """Every die shows this number (as near as it can)."""

    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, low: int, high: int) -> int:
        return max(low, min(high, self.value))


def begin(session: Session, foes: list[str], *pack: str, klass: str = "Fighter", level: int = 5,
          resources: dict | None = None, attuned: bool = True, **stats: object):  # fmt: skip
    campaign_id = make_party(session, companions=0)
    who = protagonist(session, campaign_id)
    who.character_class = klass
    who.level = level
    who.max_hp = who.current_hp = 60
    who.inventory_json = json.dumps(list(pack))
    kept = {} if klass != "Fighter" else json.loads(who.resources_json or "{}")
    who.resources_json = json.dumps(
        {**kept, **({} if attuned else {"attuned": []}), **(resources or {})}
    )
    for key, value in stats.items():
        setattr(who, key, value)
    session.add(who)
    session.commit()
    encounter = start_encounter(session, campaign_id, foes, picked=True)
    session.commit()
    return encounter, who


def me(session: Session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).one()


def foe(session: Session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "enemy")
    ).first()


def actions(session: Session, encounter) -> dict[str, dict]:
    return {a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}


def _dice_put_away(session: Session) -> None:
    """The first roll is done with, so another action can be taken."""
    for pending in session.exec(select(PendingRoll)):
        pending.status = "resolved"
        session.add(pending)
    session.commit()


def held(item: Combatant) -> dict:
    return json.loads(item.resources_json or "{}")


def test_a_flame_tongue_burns_in_a_real_fight(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "flame tongue longsword")
        events = _resolve(session, encounter, "weapon_attack", foe(session, encounter).id)
        assert any(
            "flame tongue longsword deals" in line and "fire more" in line for line in events
        )


def test_a_belt_of_giant_strength_shows_in_the_swing(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(
            session, ["ogre"], "longsword", "shield", "belt of hill giant strength", strength=16
        )
        mine = me(session, encounter)
        assert mine.damage_formula == "1d8+5"
        assert mine.attack_bonus == 5 + 3


def test_adamantine_turns_a_critical_into_a_hit(engine, monkeypatch) -> None:
    for armour, lands in (("chain mail", True), ("adamantine chain mail", False)):
        with Session(engine) as session:
            encounter, _who = begin(session, ["ogre"], "longsword", armour)
            with monkeypatch.context() as patched:
                from dndllm26.game import edges

                for module in (combat, edges):
                    patched.setattr(module, "roll_formula", _twenties(roll_formula))
                events = _resolve(session, encounter, "dodge", None)
            assert any("critical hit" in line for line in events) is lands, events


def _twenties(real):
    def roll(formula: str, *, random_source=None):
        return real(formula, random_source=Fixed(20))

    return roll


def test_a_cloak_of_displacement_spoils_the_first_attack(engine) -> None:
    from dndllm26.game.edges import swing_edges

    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "cloak of displacement")
        mine, ogre = me(session, encounter), foe(session, encounter)
        assert swing_edges(ogre, mine, [ogre, mine], melee=True, blurred=True)[1] == ["Blurred"]
        assert held(mine)["gear"]["blur"] is True


def test_a_ring_of_evasion_saves_what_the_dice_did_not(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["young_dragon"], "ring of evasion")
        mine, dragon = me(session, encounter), foe(session, encounter)
        dragon.resources_json = json.dumps({"enemy_key": "young_dragon"})
        events: list[str] = []
        assert combat.dragon_breath(dragon, [mine], events, dice=Fixed(1)) is True
        assert any("ring of evasion" in line for line in events)
        assert "dodged half" in events[-1]
        assert held(mine)["wand_charges"]["ring of evasion"] == 2


def test_efreeti_chain_laughs_at_dragon_fire(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["young_dragon"], "efreeti chain")
        mine, dragon = me(session, encounter), foe(session, encounter)
        before = mine.current_hp
        dragon.resources_json = json.dumps({"enemy_key": "young_dragon"})
        events: list[str] = []
        combat.dragon_breath(dragon, [mine], events, dice=Fixed(1))
        assert mine.current_hp == before
        assert "immune to fire" in events[-1]


def test_poison_cannot_touch_a_periapt_wearer(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["giant_spider"], "periapt of proof against poison")
        events: list[str] = []
        took = combat.rider_damage(session, foe(session, encounter), me(session, encounter), events,
                                   dice=Fixed(1))  # fmt: skip
        assert took == (0, 0)
        assert "immune to poison" in events[0]


def test_a_ring_of_free_action_cannot_be_paralyzed(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ghoul"], "ring of free action")
        mine = me(session, encounter)
        events: list[str] = []
        assert combat.ghoul_paralysis(foe(session, encounter), mine, "Human", 0, events,
                                      dice=Fixed(1)) is False  # fmt: skip
        assert "paralyzed" not in mine.conditions_json


def test_a_wizard_fires_a_wand_of_fireballs_with_the_wands_own_dc(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(
            session, ["ogre", "ogre"], "wand of fireballs", klass="Wizard", level=3
        )
        offered = actions(session, encounter)
        assert offered["wand_fireball"]["label"] == "Wand of Fireballs"
        assert "7 charges" in offered["wand_fireball"]["resource"]
        assert "DC 15" in offered["wand_fireball"]["description"]
        _resolve(session, encounter, "wand_fireball", foe(session, encounter).id, total=30)
        assert held(me(session, encounter))["wand_charges"] == {"wand of fireballs": 6}


def test_a_fighter_gets_nothing_out_of_a_casters_wand(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "wand of fireballs", "wand of magic missiles")
        offered = actions(session, encounter)
        assert "wand_fireball" not in offered
        assert "wand_magic_missile" in offered


def test_a_staff_offers_each_of_its_spells_at_its_price(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "staff of fire", klass="Wizard", level=5,
                                resources={"wand_charges": {"staff of fire": 2}})  # fmt: skip
        offered = actions(session, encounter)
        assert offered["wand_burning_hands"]["label"] == "Staff of Fire: Burning Hands"
        assert "wand_fireball" not in offered  # that costs three


def test_a_circlet_of_blasting_aims_for_itself(engine) -> None:
    from dndllm26.game.combat import prepare_combat_action

    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "circlet of blasting", level=1)
        pending, _ = prepare_combat_action(
            session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
            idempotency_key="ray", action_id="wand_scorching_ray",
            target_id=foe(session, encounter).id, destination_lane=None,
        )  # fmt: skip
        assert pending.formula == "1d20+5"


def test_a_potion_of_heroism_soaks_blows_and_blesses(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["bandit"], "potion of heroism", "longsword")
        offered = actions(session, encounter)
        assert offered["quaff_potion_of_heroism"]["bonus"] is True
        _resolve(session, encounter, "quaff_potion_of_heroism", None)
        mine = me(session, encounter)
        assert held(mine)["temp_hp"] == 10
        assert "blessed" in mine.conditions_json
        session.refresh(who)
        assert "heroism" not in who.inventory_json
        events: list[str] = []
        assert combat.ward_absorb(mine, 13, events) == 3
        assert "temporary" in events[0]
        assert "temp_hp" not in held(mine)


def test_a_potion_of_giant_strength_changes_the_next_swing(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword", "shield",
                                "potion of fire giant strength", strength=16)  # fmt: skip
        _resolve(session, encounter, "quaff_potion_of_fire_giant_strength", None)
        actions(session, encounter)
        assert me(session, encounter).damage_formula == "1d8+7"


def test_a_potion_of_speed_gives_another_swing_and_two_ac(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["hill_giant"], "potion of speed", "longsword", level=1)
        mine = me(session, encounter)
        before = combat._effective_defense(mine)
        _resolve(session, encounter, "quaff_potion_of_speed", None)
        session.refresh(mine)
        assert combat._effective_defense(mine) == before + 2
        _dice_put_away(session)
        events = _resolve(session, encounter, "weapon_attack", foe(session, encounter).id)
        assert any("swings again" in line for line in events)


def test_a_potion_drunk_before_the_fight_is_still_working(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["bandit"], "longsword",
                                resources={"elixirs": ["potion of heroism"], "temp_hp": 10})  # fmt: skip
        assert "blessed" in me(session, encounter).conditions_json


def test_superior_potions_heal_what_they_say(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["bandit"], "potion of superior healing")
        mine = me(session, encounter)
        mine.current_hp = who.current_hp = 5
        session.add_all([mine, who])
        session.commit()
        offered = actions(session, encounter)
        assert "8d4+8" in offered["drink_superior_potion"]["description"]


@pytest.mark.parametrize(
    ("flask", "action", "target", "hurt"),
    [
        ("vial of acid", "throw_acid", "ogre", True),
        ("alchemist's fire", "throw_alchemists_fire", "ogre", True),
        ("holy water", "throw_holy_water", "zombie", True),
    ],
)
def test_flasks_are_thrown_and_gone(engine, monkeypatch, flask, action, target, hurt) -> None:
    from dndllm26.game import bosses

    monkeypatch.setattr(bosses, "_foe_save_roll", lambda *_a, **_k: 1)
    with Session(engine) as session:
        encounter, who = begin(session, [target], flask, "longsword")
        assert "1 in your pack" in actions(session, encounter)[action]["resource"]
        them = foe(session, encounter)
        before = them.current_hp
        _resolve(session, encounter, action, them.id, total=6)
        session.refresh(them)
        assert (them.current_hp < before) is hurt
        session.refresh(who)
        assert flask not in who.inventory_json


def test_holy_water_is_only_offered_against_the_unholy(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "holy water", "longsword")
        assert "throw_holy_water" not in actions(session, encounter)


def test_alchemists_fire_keeps_burning(engine, monkeypatch) -> None:
    from dndllm26.game import bosses

    monkeypatch.setattr(bosses, "_foe_save_roll", lambda *_a, **_k: 1)
    with Session(engine) as session:
        encounter, _who = begin(session, ["hill_giant"], "alchemist's fire", "longsword")
        events = _resolve(session, encounter, "throw_alchemists_fire", foe(session, encounter).id,
                          total=3)  # fmt: skip
        assert any("still burning" in line for line in events)


def test_a_cloak_helps_every_save(engine) -> None:
    from dndllm26.game.saves import dex_save_profile

    with Session(engine) as session:
        _encounter, who = begin(session, ["bandit"], "longsword")
        plain = dex_save_profile(who, aura=0)["bonus"]
        who.inventory_json = json.dumps(["cloak of protection", "stone of good luck"])
        assert dex_save_profile(who, aura=0)["bonus"] == plain + 2


def test_a_periapt_of_wound_closure_stops_the_bleeding(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["bandit"], "periapt of wound closure")
        mine = me(session, encounter)
        mine.current_hp = who.current_hp = 0
        session.add_all([mine, who])
        session.commit()
        events = _resolve(session, encounter, "death_save", None, rolls=(3,), total=3)
        assert any("periapt" in line for line in events)
        session.refresh(mine)
        assert mine.death_successes == 3 or mine.current_hp > 0


def test_a_character_row_survives_the_fight(engine) -> None:
    """Fight-only notes about gear don't follow the hero out."""
    with Session(engine) as session:
        encounter, who = begin(session, ["bandit"], "cloak of displacement", "longsword")
        combat._clear_encounter_conditions(session, encounter)
        session.commit()
        session.refresh(who)
        stored = json.loads(session.get(Character, who.id).resources_json)
        assert "gear" not in stored

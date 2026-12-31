"""Beaten foes carry what they carried: coin for people, nothing for beasts and the mindless dead."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.combat import check_morale
from dndllm26.game.loot import LOOT, roll_loot
from tests.game.test_morale import Die, _down, _fight


def test_every_enemy_in_the_bestiary_has_a_loot_entry() -> None:
    assert set(LOOT) == set(ENEMIES)


def test_people_carry_coin_and_beasts_carry_nothing() -> None:
    assert roll_loot(["bandit", "bandit"], dice=Die(3)) == ["18 sp"]
    assert roll_loot(["wolf", "skeleton", "giant_rat"], dice=Die(6)) == []
    assert roll_loot(["goblin", "thug"], dice=Die(2)) == ["4 cp", "4 gp"]


def test_a_healing_potion_turns_up_on_a_six_among_people_only() -> None:
    assert "healing potion" in roll_loot(["cultist"], dice=Die(6))
    assert "healing potion" not in roll_loot(["cultist"], dice=Die(5))
    assert "healing potion" not in roll_loot(["wolf"], dice=Die(6))


def test_a_won_fight_puts_the_coin_in_the_heros_pack_with_a_note(engine, monkeypatch) -> None:
    import dndllm26.game.loot as loot_module

    monkeypatch.setattr(loot_module, "roll_loot", lambda keys, dice=None, **_: ["12 sp"])
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        hero = session.exec(
            select(Character).where(Character.campaign_id == encounter.campaign_id)
        ).one()
        before = json.loads(hero.inventory_json)
        _down(session, *foes)
        events: list[str] = []
        from dndllm26.game.combat import _finish_victory

        _finish_victory(session, encounter, events)
        session.flush()
        session.refresh(hero)
        assert "12 sp" in json.loads(hero.inventory_json)
        assert len(json.loads(hero.inventory_json)) >= len(before)
        assert any("search the fallen" in event and "12 sp" in event for event in events)


def test_foes_who_ran_take_their_purses_with_them(engine, monkeypatch) -> None:
    import dndllm26.game.loot as loot_module

    seen: list[list[str]] = []
    monkeypatch.setattr(
        loot_module, "roll_loot", lambda keys, dice=None, **_: seen.append(list(keys)) or []
    )
    # A parting blow may cut a runner down, purse and all: not in this test.
    monkeypatch.setattr("dndllm26.game.combat.parting_shots", lambda *_: [])
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        _down(session, foes[0])
        events: list[str] = []

        class Rolls:
            def __init__(self, *values: int) -> None:
                self.values = list(values)

            def randint(self, _low: int, _high: int) -> int:
                return self.values.pop(0)

        assert check_morale(session, encounter, events, dice=Rolls(1, 6)) is True  # they run
        assert seen == [["bandit"]]
        assert not any("search the fallen" in event for event in events)


def test_the_gm_retelling_the_find_does_not_pay_out_twice(engine, monkeypatch) -> None:
    import dndllm26.game.loot as loot_module
    from dndllm26.game.combat import _finish_victory
    from dndllm26.game.play import _apply_inventory
    from dndllm26.game.types import WorldUpdate as Update

    def WorldUpdate(items_gained):  # noqa: N802 - reads like the real type
        return Update(location="", objective="", summary="", choices=(), items_gained=items_gained)

    monkeypatch.setattr(
        loot_module, "roll_loot", lambda keys, dice=None, **_: ["12 sp", "healing potion"]
    )
    with Session(engine) as session:
        encounter, foes = _fight(session, ["bandit", "bandit"])
        cid = encounter.campaign_id
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        _down(session, *foes)
        _finish_victory(session, encounter, [])
        session.flush()
        # The GM narrates the search; the helper reads the coin and the potion again, plus a new map.
        _apply_inventory(
            session,
            cid,
            WorldUpdate(items_gained=("12 silver pieces", "a potion of healing", "a torn map")),
        )
        # Later finds are paid normally.
        _apply_inventory(session, cid, WorldUpdate(items_gained=("12 sp",)))
        session.flush()
        session.refresh(hero)
        items = json.loads(hero.inventory_json)
        assert "24 sp" in items
        assert "healing potion" in items and "torn map" in items

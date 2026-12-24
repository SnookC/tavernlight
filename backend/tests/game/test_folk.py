"""The folk and backgrounds of the 2024 rules: what each brings, and how it works in a fight."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game import combat
from dndllm26.game.backgrounds import BACKGROUNDS, raises_for
from dndllm26.game.casting import spell_numbers, spell_options
from dndllm26.game.catalog import ANCESTRIES, build_hero_sheet
from dndllm26.game.feats import BACKGROUND_FEATS, FEATS
from dndllm26.game.folk import (
    creator_note,
    FOLK,
    LINEAGES,
    born_magic,
    born_resistances,
    dark_sight,
    folk_card,
    lineage_key,
    trait_lines,
)
from dndllm26.game.folk_fights import thunders_back, toughed_out
from dndllm26.game.path_acts import act, known_moves, offered
from dndllm26.game.path_choices import choose
from dndllm26.game.path_fights import hero_turn, landed, note_turn
from dndllm26.game.path_fights import blow as path_blow
from dndllm26.game.path_pools import left
from dndllm26.game.spell_lists import magic_known
from dndllm26.game.spell_states import conditions_of, sheet_of
from dndllm26.game.spells import SPELLS
from dndllm26.game.story_magic import magic_menu
from dndllm26.game.story_spells import EVERY_SPELL
from tests.game.test_path_fights import _set
from tests.game.test_spells_in_fights import Table


@pytest.fixture
def foes_roll(monkeypatch):
    from dndllm26.game import bosses

    table = Table(d20=1)
    monkeypatch.setattr(bosses, "roll_formula", table)
    return table


def _born(session, folk: str, klass: str = "Fighter", level: int = 5, kind: str = "", **more):
    """A fight with a hero of this folk and lineage, and one ogre."""
    choice = FOLK[folk].choice
    picks = {"path_picks": {choice: [kind]}} if kind else {}
    scene, mine, who, foe = _set(session, ["ogre"], klass, None, level, "longsword", more=picks,
                                 **more)  # fmt: skip
    who.ancestry = folk
    session.add(who)
    session.flush()
    return scene, mine, who, foe


def _hit(scene, mine, who, foe, rider=""):
    more = path_blow(scene, mine, who, foe, action="weapon_attack", critical=False, so_far=5,
                     rider=rider)  # fmt: skip
    landed(scene, mine, who, foe, action="weapon_attack", total=20, rider=rider)
    return more


# --- The tables -----------------------------------------------------------------------------------


def test_every_folk_and_lineage_is_whole() -> None:
    assert set(FOLK) == set(ANCESTRIES) and len(FOLK) == 12
    for name, folk in FOLK.items():
        assert folk.traits and folk.note, name
        assert not folk.choice or folk.choice in LINEAGES
    for kinds in LINEAGES.values():
        for kind in kinds.values():
            assert all(spell in EVERY_SPELL for _level, spell in kind.magic), kind.name


def test_every_background_raises_teaches_and_brings_a_feat() -> None:
    assert len(BACKGROUNDS) == 18
    for key, one in BACKGROUNDS.items():
        assert len(one["skills"]) == 2 and len(one["abilities"]) == 3
        assert FEATS[BACKGROUND_FEATS[key]].kind == "origin"


def test_the_hero_creator_has_the_same_tables() -> None:
    written = Path(__file__).parents[3] / "frontend" / "src" / "lib" / "folk.ts"
    text = written.read_text(encoding="utf-8")
    for name, folk in FOLK.items():
        assert f'name: "{name}", note: {json.dumps(creator_note(name), ensure_ascii=False)}' in text
        for key in LINEAGES.get(folk.choice, {}):
            assert f'key: "{key}"' in text
    for key, one in BACKGROUNDS.items():
        assert f'key: "{key}", name: "{one["name"]}", skills: {json.dumps(one["skills"])}' in text


def test_a_background_raises_what_the_class_needs_unless_told() -> None:
    assert raises_for("criminal", "Rogue") == {"dexterity": 2, "intelligence": 1}
    assert raises_for("criminal", "Rogue", two="constitution") == {
        "constitution": 2, "dexterity": 1,
    }  # fmt: skip
    assert raises_for("criminal", "Rogue", two="strength", one="constitution") == {
        "dexterity": 2, "constitution": 1,
    }  # fmt: skip
    assert set(raises_for("sage", "Wizard", even=True).values()) == {1}
    assert raises_for(None, "Fighter") == {"strength": 2, "dexterity": 1}
    sheet = build_hero_sheet("Orc", "Rogue", raises=raises_for("criminal", "Rogue"))
    assert sheet["dexterity"] == 17 and sheet["intelligence"] == 15 and sheet["speed"] == 30


def test_a_new_hero_through_the_api(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        made = client.post("/api/heroes", json={
            "name": "Vim", "ancestry": "Goliath", "lineage": "frost", "character_class": "Rogue",
            "background": "wayfarer", "raise_two": "charisma", "raise_one": "dexterity",
        }).json()  # fmt: skip
        assert (made["charisma"], made["dexterity"], made["speed"]) == (10, 16, 35)
        assert json.loads(made["resources_json"])["path_picks"] == {"giant": ["frost"]}
        assert {"Insight", "Sleight of Hand"} <= set(json.loads(made["skills_json"]))
        again = client.patch(f"/api/heroes/{made['id']}", json={
            **{key: made[key] for key in ("name", "ancestry", "character_class", "dexterity",
                                          "strength", "constitution", "intelligence", "wisdom",
                                          "charisma")}, "backstory": "Older."}).json()  # fmt: skip
        assert (again["charisma"], again["dexterity"]) == (10, 16)
        assert json.loads(again["resources_json"])["path_picks"] == {"giant": ["frost"]}


# --- What everyone sees ---------------------------------------------------------------------------


def test_the_folk_card_and_a_lineage_chosen_once(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _born(session, "Dragonborn")
        card = folk_card(who)
        assert card["name"] == "Dragonborn traits" and card["features"][0]["name"] == "Red"
        assert {"Draconic Flight"} == {pool["name"] for pool in card["pools"]}
        assert born_resistances(who) == {"fire"}
        scene.encounter.status = "victory"
        session.commit()
        choose(session, who.campaign_id, who.id, "dragon", ["blue"])
        assert born_resistances(who) == {"lightning"} and lineage_key(who) == "blue"
        with pytest.raises(ConflictError, match="can't be changed"):
            choose(session, who.campaign_id, who.id, "dragon", ["white"])
        assert any("Breath Weapon" in line for line in trait_lines(who))


def test_who_sees_in_the_dark(engine) -> None:
    with Session(engine) as session:
        for folk, kind, far in (("Human", "", 0), ("Orc", "", 120), ("Elf", "drow", 120),
                                ("Elf", "wood_elf", 60), ("Goliath", "", 0)):  # fmt: skip
            _scene, _mine, who, _foe = _born(session, folk, kind=kind)
            assert dark_sight(who) == far, folk


# --- Magic they are born with ---------------------------------------------------------------------


def test_a_tiefling_fighter_throws_fire_and_poisons_once_a_day(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _born(session, "Tiefling", kind="abyssal", charisma=16)
        assert born_magic(who) == ["poison_spray", "thaumaturgy", "ray_of_sickness", "hold_person"]
        assert spell_numbers(who)[2] == 3  # the best of Intelligence, Wisdom and Charisma
        options = {o["id"]: o for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert options["poison_spray"]["resource"] is None
        assert options["ray_of_sickness"]["resource"].startswith("Free once a day")
        assert "hold_person" not in options  # an ogre isn't a person
        sheet = sheet_of(mine)
        sheet["path_used"] = {"lineage_3": 1}
        mine.resources_json = json.dumps(sheet)
        options = {o["id"] for o in spell_options(who, mine, scene.everyone, bonus_spent=False)}
        assert "ray_of_sickness" not in options and "poison_spray" in options


def test_a_lineage_has_magic_for_the_story_too(engine) -> None:
    with Session(engine) as session:
        _scene, _mine, who, _foe = _born(session, "Elf", kind="wood_elf")
        menu = {one["key"]: one for one in magic_menu(who)}
        assert menu["pass_without_trace"]["cost"].startswith("Free once a day")
        assert menu["druidcraft"]["cost"] == "Cantrip"
        _scene, _mine, wizard, _foe = _born(session, "Elf", "Wizard", kind="high_elf")
        assert {"misty_step", "detect_magic", "prestidigitation"} <= set(magic_known(wizard))


# --- In a fight -----------------------------------------------------------------------------------


def test_giants_gifts_on_a_hit(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _born(session, "Goliath", kind="fire")
        assert offered("fires_burn", who, mine, scene.everyone)
        assert not offered("frosts_chill", who, mine, scene.everyone)
        assert _hit(scene, mine, who, foe, "fires_burn") == 3
        assert left(sheet_of(mine), who, "giant") == 2
        scene, mine, who, foe = _born(session, "Goliath", kind="frost")
        _hit(scene, mine, who, foe, "frosts_chill")
        assert "slowed" in conditions_of(foe)
        scene, mine, who, foe = _born(session, "Goliath", kind="hill")
        _hit(scene, mine, who, foe, "hills_tumble")
        assert "prone" in conditions_of(foe) and left(sheet_of(mine), who, "giant") == 2


def test_giants_gifts_that_work_by_themselves(engine) -> None:
    with Session(engine) as session:
        scene, mine, _who, foe = _born(session, "Goliath", kind="stone", constitution=14)
        assert toughed_out(scene, mine, 12) == 12 - 3 - 2
        assert toughed_out(scene, mine, 12) == 12  # one reaction a round
        scene, mine, _who, foe = _born(session, "Goliath", kind="storm")
        thunders_back(scene, foe, mine)
        assert foe.current_hp == foe.max_hp - 3


def test_an_infernal_tiefling_answers_the_days_first_wound(engine, foes_roll) -> None:
    from dndllm26.game.combat import rebuke

    with Session(engine) as session:
        scene, mine, _who, foe = _born(session, "Tiefling", kind="infernal", charisma=16)
        used: set[int] = set()
        said: list[str] = []
        before = foe.current_hp
        rebuke(session, scene.encounter, mine, foe, scene.everyone, used, said)
        assert foe.current_hp < before and mine.id in used
        assert "born with it" in said[0]
        used.clear()
        after = foe.current_hp
        rebuke(session, scene.encounter, mine, foe, scene.everyone, used, said)
        assert foe.current_hp == after  # once a day, and a fighter has no slot for a second


def test_an_orc_rushes_and_refuses_to_fall(engine) -> None:
    from dndllm26.game.ancestry import relentless_endurance

    with Session(engine) as session:
        scene, mine, who, _foe = _born(session, "Orc")
        assert not offered("orcish_charge", who, mine, scene.everyone)
        act(scene, mine, who, "adrenaline_rush", None, 0)
        assert sheet_of(mine)["temp_hp"] == 3 and left(sheet_of(mine), who, "rush") == 2
        lane = mine.lane
        act(scene, mine, who, "orcish_charge", None, 0)
        assert mine.lane != lane and not offered("orcish_charge", who, mine, scene.everyone)
        mine.current_hp = 0
        relentless_endurance(session, mine, scene.events)
        assert mine.current_hp == 1


def test_an_aasimar_heals_and_shines(engine, foes_roll) -> None:
    with Session(engine) as session:
        scene, mine, who, foe = _born(session, "Aasimar", charisma=16)
        assert "light" in magic_known(who) and born_resistances(who) == {"necrotic", "radiant"}
        mine.current_hp, mine.lane = 5, "front"
        act(scene, mine, who, "healing_hands", mine, 8)
        assert mine.current_hp == 13 and not offered("healing_hands", who, mine, scene.everyone)
        act(scene, mine, who, "inner_radiance", None, 0)
        assert not offered("heavenly_wings", who, mine, scene.everyone)
        assert _hit(scene, mine, who, foe) == 3 and _hit(scene, mine, who, foe) == 0
        foe.lane = "front"
        before = foe.current_hp
        hero_turn(scene, mine)
        assert foe.current_hp == before - 3
        scene, mine, who, foe = _born(session, "Aasimar", charisma=16)
        foe.lane = "front"
        act(scene, mine, who, "necrotic_shroud", None, 0)
        assert "frightened" in conditions_of(foe)


def test_a_dragonborn_breathes_its_own_element(engine) -> None:
    from dndllm26.game.combat import breath_dice, breath_types

    with Session(engine) as session:
        _scene, _mine, who, _foe = _born(session, "Dragonborn", kind="silver")
        assert breath_types(who) == ("cold",)
        assert [breath_dice(level) for level in (1, 5, 11, 17)] == ["1d10", "2d10", "3d10", "4d10"]
        assert "draconic_flight" in known_moves(who)


def test_a_halfling_hides_behind_a_friend(engine) -> None:
    from dndllm26.game.combat import can_hide

    with Session(engine) as session:
        scene, mine, who, _foe = _born(session, "Halfling")
        mine.lane = "front"
        assert not can_hide(who, mine, scene.everyone)
        from tests.game.test_path_fights import _friend

        friend = _friend(scene)
        friend.lane = "front"
        assert can_hide(who, mine, scene.everyone)
        who.ancestry = "Human"
        assert not can_hide(who, mine, scene.everyone)
        mine.lane = "back"
        assert can_hide(who, mine, scene.everyone)


def test_an_elf_keeps_the_better_watch(engine) -> None:
    from dndllm26.game.progression import _keep_watch

    class Rolls:
        def __init__(self, *values):
            self.values = list(values)

        def randint(self, _low, _high):
            return self.values.pop(0)

    with Session(engine) as session:
        _scene, _mine, who, _foe = _born(session, "Elf")
        assert "in time" in _keep_watch(session, who.campaign_id, Rolls(2, 18))
        who.ancestry = "Human"
        session.flush()
        assert "misses it" in _keep_watch(session, who.campaign_id, Rolls(2))


def test_a_musicians_rest_inspires(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Bard", None, 3)
        scene.encounter.status = "victory"
        sheet = json.loads(who.resources_json)
        sheet["feats"], sheet["origin_picks"] = ["musician"], 0
        who.resources_json = json.dumps(sheet)
        session.commit()
        rest_party(session, who.campaign_id, "short", 0)
        session.refresh(who)
        assert json.loads(who.resources_json)["inspiration"] is True


def test_every_folk_fights_a_round_with_everything_it_has(engine, monkeypatch) -> None:
    from tests.game.test_barbarian_paladin import _resolve

    monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
    for folk, info in FOLK.items():
        for kind in LINEAGES.get(info.choice, {"": None}):
            for key in _moves_and_magic(folk, kind):
                with Session(engine) as session:
                    scene, mine, _who, foe = _born(session, folk, level=17, kind=kind)
                    foe.max_hp = foe.current_hp = 500
                    mine.lane = foe.lane = "front"
                    mine.current_hp = mine.max_hp // 2
                    session.add_all([mine, foe])
                    session.commit()
                    detail = combat.encounter_detail(session, scene.encounter.campaign_id)
                    offer = {a["id"]: a for a in detail["legal_actions"]}.get(key)
                    if offer is None:
                        continue
                    aim = foe.id if offer["target_type"] == "enemy" else mine.id
                    _resolve(session, scene.encounter, key, aim, rolls=(12,), total=17)


def _moves_and_magic(folk: str, kind: str) -> list[str]:
    from dndllm26.game.path_moves import MOVES

    chosen = LINEAGES.get(FOLK[folk].choice, {}).get(kind)
    spells = [spell for _level, spell in (chosen.magic if chosen else ()) if spell in SPELLS]
    return [key for key, move in MOVES.items() if move.path == folk] + spells + ["breath_weapon"]


def test_nothing_is_marked_that_isnt_there(engine) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _born(session, "Orc")
        note_turn(mine, "rushed")
        assert offered("orcish_charge", who, mine, scene.everyone)


def test_choices_are_looked_up_a_sensible_number_of_times(engine, monkeypatch) -> None:
    """Every answer to the screen asks about choices hundreds of times. One slip here made each
    of them five times slower."""
    from dndllm26.game import path_choices
    from dndllm26.game.campaigns import campaign_detail

    asked: list[int] = []
    real = path_choices.folk_of
    monkeypatch.setattr(path_choices, "folk_of", lambda who: asked.append(1) or real(who))
    with Session(engine) as session:
        _scene, _mine, who, _foe = _born(session, "Elf", "Wizard", kind="high_elf", level=9)
        campaign_detail(session, who.campaign_id, turn_limit=20)
    assert len(asked) < 1500

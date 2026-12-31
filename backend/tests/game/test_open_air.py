"""Heavy rain, strong wind, killing cold and killing heat, as the 2024 toolbox has them."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, WorldState
from dndllm26.game import open_air
from dndllm26.game.clock import advance_clock
from dndllm26.game.combat import start_encounter
from dndllm26.game.darkness import party_has_light
from dndllm26.game.edges import swing_edges
from dndllm26.game.exhaustion import exhaustion_level
from dndllm26.game.open_air import climate, effects, hides_things, out_in_it, sky_line, weather_at
from tests.game.test_crafting import _hero
from tests.game.test_harm import Dice


@pytest.mark.parametrize(
    ("place", "kind"),
    [
        ("The frozen pass", "cold"), ("Edge of the glacier", "cold"), ("The Snowy Heights", "cold"),
        ("Dunes of the Amber Desert", "hot"), ("Rim of the volcano", "hot"), ("The old road", ""),
        ("Winterhold market", ""), ("Frostford", ""), ("The dessert cart", ""),
    ],
)  # fmt: skip
def test_which_land_it_is(place: str, kind: str) -> None:
    assert climate(place) == kind


def test_every_weather_has_its_like() -> None:
    from dndllm26.game.clock import WEATHER

    for weather, _weight in WEATHER:
        assert weather_at(weather, "The old road") == weather
        assert weather_at(weather, "The frozen pass") != weather
        assert weather_at(weather, "The high desert") != weather
    assert effects("a blizzard", "The frozen pass") == {"rain", "wind", "cold"}
    assert effects("a sandstorm", "The desert") == {"sand", "wind"}
    assert effects("a thunderstorm", "The old road") == {"storm", "rain"}
    assert effects("a blizzard", "The Frozen Inn") == set()
    assert (
        "Perception" in sky_line("heavy rain", "The road")
        and sky_line("overcast", "The road") == ""
    )


def _outside(session: Session, monkeypatch, weather: str, place: str = "The frozen pass", **more):
    monkeypatch.setattr(open_air, "sky_now", lambda *_a: weather)
    cid, hero = _hero(session, **more)
    hero.ancestry, hero.constitution = "Human", 10
    hero.saves_json = json.dumps(["wisdom"])
    hero.inventory_json = json.dumps(["dagger"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add_all([hero, state])
    session.commit()
    return cid, hero


def test_hours_in_the_cold(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, hero = _outside(session, monkeypatch, "clear skies and a killing cold")
        monkeypatch.setattr(open_air, "OPEN_DICE", Dice(9, 12))
        advance_clock(session, cid, "afternoon")
        assert exhaustion_level(hero) == 1
        assert "bears it" in out_in_it(session, cid)
        hero.inventory_json = json.dumps(["dagger", "ring of cold resistance"])
        sheet = json.loads(hero.resources_json)
        hero.resources_json = json.dumps({**sheet, "attuned": ["ring of cold resistance"]})
        session.add(hero)
        assert out_in_it(session, cid) == ""


def test_heat_grows_and_water_ends_it(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, hero = _outside(session, monkeypatch, "scorching heat", "The dunes")
        monkeypatch.setattr(open_air, "OPEN_DICE", Dice(5, 5, 9))
        assert "DC 5. " in out_in_it(session, cid) and exhaustion_level(hero) == 0
        assert "DC 6. " in out_in_it(session, cid) and exhaustion_level(hero) == 1
        assert "DC 7. " in out_in_it(session, cid) and exhaustion_level(hero) == 1  # 9 - 2
        hero.inventory_json = json.dumps(["dagger", "waterskin"])
        session.add(hero)
        assert out_in_it(session, cid) == ""


def test_heavy_rain_hides_things(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, _hero_ = _outside(session, monkeypatch, "heavy rain", "The old road")
        assert hides_things(session, cid, "Perception") == "heavy weather"
        assert hides_things(session, cid, "Insight") == ""
    assert not party_has_light([["torch (3)"]], {"rain"})
    assert party_has_light([["hooded lantern"]], {"rain"}) and party_has_light([["torch (3)"]])


def test_arrows_in_a_strong_wind(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "sky_now", lambda *_a: "biting cold wind")
    with Session(engine) as session:
        cid, _hero_ = _outside(session, monkeypatch, "biting cold wind", "The old road")
        start_encounter(session, cid, ["goblin"])
        everyone = list(session.exec(select(Combatant)))
        me = next(one for one in everyone if one.side == "party")
        it = next(one for one in everyone if one.side == "enemy")
        for one, other in ((me, it), (it, me)):
            assert "Strong wind" in swing_edges(one, other, everyone, melee=False, shot=True)[1]
            assert (
                "Strong wind" not in swing_edges(one, other, everyone, melee=False, ranged=True)[1]
            )

"""Feats at rests, at the market and on ordinary checks; and what a night's sleep must not wipe."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, WorldState
from dndllm26.game.inspiration import luck_left, spend_inspiration
from dndllm26.game.progression import rest_party
from tests.game.party import make_party, protagonist
from tests.game.test_magic_in_fights import Fixed, begin, me


def _hero(session: Session, *feats: str, level: int = 5, **stats: object):
    campaign_id = make_party(session, companions=int(str(stats.pop("friends", 0))))
    who = protagonist(session, campaign_id)
    who.level = level
    who.resources_json = json.dumps(
        {"feats": list(feats), "origin_picks": 0, **stats.pop("sheet", {})}  # type: ignore[dict-item]
    )
    for key, value in stats.items():
        setattr(who, key, value)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state.current_location = "The Silver Stag Inn"
    session.add_all([who, state])
    session.commit()
    return campaign_id, who


def _sheet(who: Character) -> dict:
    return json.loads(who.resources_json)


def test_a_nights_sleep_keeps_who_you_are(engine) -> None:
    lasting = {
        "background": "criminal",
        "origin_picks": 1,
        "skill_picks": 2,
        "expertise_picks": 1,
        "extra_expertise": ["Stealth"],
        "skill_pool": ["Insight"],
    }
    with Session(engine) as session:
        campaign_id, who = _hero(session, "alert", sheet=lasting)
        rest_party(session, campaign_id, "long", 0)
        session.refresh(who)
        assert {key: _sheet(who).get(key) for key in lasting} == lasting


def test_inspiration_spent_in_a_fight_stays_spent(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "longsword", resources={"inspiration": True})
        assert spend_inspiration(session, encounter.campaign_id) == "Inspiration"
        assert not _sheet(who).get("inspiration")
        assert not json.loads(me(session, encounter).resources_json).get("inspiration")
        assert spend_inspiration(session, encounter.campaign_id) == ""


def test_the_lucky_have_points_to_spend_each_day(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _hero(session, "lucky")
        assert luck_left(who) == 3
        assert spend_inspiration(session, campaign_id) == "Luck"
        assert luck_left(who) == 2
        session.commit()
        rest_party(session, campaign_id, "long", 0)
        session.refresh(who)
        assert luck_left(who) == 3


def test_an_inspiring_leader_and_a_chef_bolster_the_party(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _hero(session, "inspiring_leader", friends=1, charisma=16, wisdom=10)
        events = rest_party(session, campaign_id, "short", 0)
        party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
        assert [_sheet(member)["temp_hp"] for member in party] == [8, 8]  # level 5 + Charisma 3
        assert any("8 temporary HP" in line for line in events)
    with Session(engine) as session:
        campaign_id, who = _hero(session, "chef", max_hp=60, current_hp=10, sheet={"hit_dice": 5})
        rest_party(session, campaign_id, "short", 1, dice=Fixed(8))
        session.refresh(who)
        assert who.current_hp == 10 + 8 + (who.constitution - 10) // 2 + 8


def test_a_healer_patches_up_with_a_kit(engine) -> None:
    from dndllm26.game.field_healing import field_heal, heal_options

    with Session(engine) as session:
        campaign_id, who = _hero(session, "healer", max_hp=60, current_hp=10,
                                 inventory_json=json.dumps(["healer's kit"]))  # fmt: skip
        options = {option["method"] for option in heal_options(session, campaign_id)}
        assert "healers_kit" in options
        line = field_heal(session, campaign_id, who.id, "healers_kit", who.id, dice=Fixed(6))
        session.refresh(who)
        assert who.current_hp == 10 + 6 + 3
        assert _sheet(who)["hit_dice"] == 4
        assert "healer's kit" in line


def test_crafters_pay_a_fifth_less(engine) -> None:
    from dndllm26.game.market import buy

    with Session(engine) as session:
        campaign_id, who = _hero(session, "crafter", inventory_json=json.dumps(["100 gp"]))
        place = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        place.current_location = "Harl's Smithy"
        session.add(place)
        session.commit()
        assert "for 8 gp" in buy(session, campaign_id, who.id, "shield")


@pytest.mark.parametrize(
    ("feat", "skill", "action", "helps"),
    [
        ("actor", "Deception", "I pretend to be the duke's envoy", "Actor"),
        ("actor", "Deception", "I lie about the price", None),
        ("athlete", "Athletics", "I climb the tower wall", "Athlete"),
        ("athlete", "Athletics", "I wrestle the gate shut", None),
    ],
)
def test_some_feats_help_only_some_checks(engine, feat, skill, action, helps) -> None:
    from dndllm26.game.skills import feat_edge

    with Session(engine) as session:
        _campaign, who = _hero(session, feat)
        assert feat_edge(who, skill, action) == helps

"""Deeds: lasting renown the party earns, shown in the Journal and known to the GM."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Combatant, DiceRoll, Encounter, GameEvent, Quest, Turn
from dndllm26.game.deeds import DEEDS, award_deeds, campaign_deeds, earned_ids, renown


def _campaign(session: Session) -> int:
    campaign = Campaign(title="Deeds", setting="A road.", tone="grim")
    session.add(campaign)
    session.flush()
    return campaign.id or 0


def _won(session: Session, cid: int, *keys: str, status: str = "victory") -> Encounter:
    fight = Encounter(campaign_id=cid, name="Fight", status=status)
    session.add(fight)
    session.flush()
    for key in keys:
        session.add(
            Combatant(
                encounter_id=fight.id,
                name=key.title(),
                side="enemy",
                initiative=1,
                max_hp=10,
                current_hp=0,
                armor_class=12,
                defeated=True,
                resources_json=json.dumps({"enemy_key": key}),
            )
        )
    session.flush()
    return fight


def test_the_list_is_well_formed() -> None:
    ids = [deed.id for deed in DEEDS]
    assert len(ids) == len(set(ids)) >= 10
    assert all(deed.title and deed.how for deed in DEEDS)


def test_a_new_campaign_has_earned_nothing(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        assert award_deeds(session, cid) == []
        assert not any(item["earned"] for item in campaign_deeds(session, cid))
        assert renown(session, cid) == ""


def test_slaying_a_dragon_earns_first_blood_and_dragonslayer_once(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        _won(session, cid, "young_blue_dragon")
        earned = award_deeds(session, cid)
        assert {"First Blood", "Dragonslayer"} <= {deed.title for deed in earned}
        assert award_deeds(session, cid) == []
        turns = session.exec(select(Turn).where(Turn.campaign_id == cid)).all()
        assert any("Deed earned: Dragonslayer" in turn.content for turn in turns)
        assert "killed a dragon" in renown(session, cid)


def test_fled_foes_and_lost_fights_do_not_count(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        _won(session, cid, "troll", status="fled")
        lost = _won(session, cid, "hill_giant")
        lost.status = "defeat"
        session.add(lost)
        session.flush()
        assert award_deeds(session, cid) == []


def test_undead_counts_add_up_across_fights(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        for _ in range(5):
            _won(session, cid, "zombie", "skeleton")
        titles = {deed.title for deed in award_deeds(session, cid)}
        assert "Bane of the Dead" in titles


def test_a_deadly_win_earns_against_the_odds(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        _won(session, cid, "goblin")
        titles = {deed.title for deed in award_deeds(session, cid, deadly_win=True)}
        assert "Against the Odds" in titles


def test_dice_coin_quests_and_revival_deeds(engine) -> None:
    with Session(engine) as session:
        cid = _campaign(session)
        for _ in range(5):
            session.add(DiceRoll(campaign_id=cid, formula="1d20+2", rolls_json="[20]", total=22))
        session.add(
            GameEvent(
                campaign_id=cid,
                event_type="loot_found",
                payload_json=json.dumps({"items": ["500 gp"]}),
            )
        )
        for index in range(3):
            session.add(Quest(campaign_id=cid, title=f"Q{index}", objective="x", status="complete"))
        session.add(GameEvent(campaign_id=cid, event_type="revived", payload_json="{}"))
        session.flush()
        titles = {deed.title for deed in award_deeds(session, cid)}
        assert {
            "Fortune's Favourite",
            "Treasure Seeker",
            "Word Kept",
            "Back from the Dead",
        } <= titles


def test_the_gm_hears_of_the_partys_renown(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt
    from tests.game.test_gm_quests import _ready

    with Session(engine) as session:
        cid = _ready(session)
        _, story = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "Look.", [])
        assert "may have heard of the hero" not in story
        _won(session, cid, "troll")
        award_deeds(session, cid)
        session.commit()
        _, story = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "Look.", [])
    assert "What people may have heard of the hero, who burned a troll." in story


def test_winning_a_real_fight_announces_the_deed_in_the_fight_results(engine) -> None:
    from dndllm26.game import combat
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        encounter = combat.start_encounter(session, cid, ["goblin"])
        events: list[str] = []
        combat._finish_victory(session, encounter, events)
        assert any(e.startswith("Deed earned: First Blood") for e in events)
        turns = session.exec(select(Turn).where(Turn.campaign_id == cid)).all()
        assert not any("Deed earned" in turn.content for turn in turns)


def test_finishing_quests_can_earn_word_kept(engine) -> None:
    from dndllm26.game.progression import finish_quest

    with Session(engine) as session:
        cid = _campaign(session)
        campaign = session.get(Campaign, cid)
        for index in range(3):
            quest = Quest(campaign_id=cid, title=f"Q{index}", objective="x", milestone_reward=0)
            session.add(quest)
            session.flush()
            finish_quest(session, campaign, quest)
        session.flush()
        assert "word_kept" in earned_ids(session, cid)

"""Playing a campaign built on an adventure: the GM gets the private guide and the plot pulls back."""

from __future__ import annotations

import hashlib
import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    AdventureBook,
    AdventureSection,
    CampaignAdventure,
    CampaignLore,
    LoreDocument,
)
from dndllm26.game.campaigns import build_campaign_context, create_campaign
from dndllm26.game.prompts import build_dm_prompt, build_lore_query
from tests.game.party import roster_hero

NOTES = {
    "summary": "Goblins ambush the wagon on the Triboar Trail.",
    "npcs": ["Klarg - bugbear boss of the goblins, wants loot"],
    "places": ["Cragmaw Hideout"],
    "hooks": ["A goblin trail leads to Cragmaw Hideout"],
    "secrets": ["Sildar is held captive in the hideout"],
    "read_aloud": "Two dead horses block the path ahead.",
}


def _adventure(session: Session, *, ready: bool = True) -> int:
    document = LoreDocument(
        filename="Lost Mine of Phandelver.pdf",
        storage_name="d" * 32 + ".pdf",
        content_sha256=hashlib.sha256(b"lmop-play").hexdigest(),
        status="ready",
    )
    session.add(document)
    session.commit()
    assert document.id is not None
    session.add(
        AdventureBook(
            document_id=document.id,
            status="ready" if ready else "building",
            sections_total=3,
            sections_done=3,
        )
    )
    for position, (title, notes) in enumerate(
        [
            ("Goblin Arrows", NOTES),
            (
                "Phandalin",
                {
                    "summary": "A frontier town bullied by the Redbrands.",
                    "hooks": ["Sister Garaele seeks help"],
                },
            ),
            ("Cragmaw Castle", {"summary": "The goblin king's fortress.", "hooks": []}),
        ]
    ):
        session.add(
            AdventureSection(
                document_id=document.id,
                position=position,
                title=title,
                notes_json=json.dumps(notes),
                status="ready",
            )
        )
    session.commit()
    return document.id


def _campaign(session: Session, adventure_id: int | None) -> int:
    hero = roster_hero(session, "Mira Voss")
    campaign = create_campaign(
        session,
        title="Phandelver",
        setting="The Sword Coast",
        tone="classic",
        protagonist_id=hero.id,
        companion_ids=[],
        lore_document_ids=[],
        adventure_document_id=adventure_id,
    )
    session.commit()
    assert campaign.id is not None
    return campaign.id


def test_a_new_campaign_can_play_an_adventure(engine) -> None:
    with Session(engine) as session:
        adventure_id = _adventure(session)
        campaign_id = _campaign(session, adventure_id)
        link = session.get(CampaignAdventure, campaign_id)
        lore = session.exec(
            select(CampaignLore).where(CampaignLore.campaign_id == campaign_id)
        ).all()
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    assert link is not None and link.document_id == adventure_id and link.current_position == 0
    assert [item.lore_document_id for item in lore] == [adventure_id]  # the book is searchable too
    assert context.adventure is not None
    assert context.adventure.current_title == "Goblin Arrows"
    assert context.adventure.next_title == "Phandalin"


def test_only_marked_adventures_can_be_played(engine) -> None:
    with Session(engine) as session:
        document = LoreDocument(
            filename="Monster Manual.pdf",
            storage_name="e" * 32 + ".pdf",
            content_sha256=hashlib.sha256(b"mm").hexdigest(),
            status="ready",
        )
        session.add(document)
        session.commit()
        with pytest.raises(ConflictError):
            _campaign(session, document.id)


def test_the_gm_prompt_carries_the_private_guide(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session, _adventure(session))
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    _system, user = build_dm_prompt(context, "Look around.", [])
    assert "Adventure guide (GM only" in user
    assert "Goblins ambush the wagon" in user and "Klarg" in user
    assert "Sildar is held captive" in user and "never reveal" in user.casefold()
    assert "Two dead horses block the path ahead." in user
    assert "Next part: Phandalin" in user and "Sister Garaele seeks help" in user
    assert "1. Goblin Arrows (you are here)" in user
    assert "Bring a hook" not in user


@pytest.mark.parametrize(
    ("turns", "expected"),
    [(7, None), (8, "Bring a hook"), (15, "Bring a hook"), (16, "the plot comes to the hero")],
)
def test_the_plot_pulls_back_after_the_hero_roams(engine, turns: int, expected: str | None) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session, _adventure(session))
        link = session.get(CampaignAdventure, campaign_id)
        link.turns_off_plot = turns
        session.add(link)
        session.commit()
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    _system, user = build_dm_prompt(context, "Wander the market.", [])
    if expected is None:
        assert "Bring a hook" not in user and "comes to the hero" not in user
    else:
        assert expected in user
        assert "never force" in user.casefold()


def test_book_searches_lean_on_the_current_section(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session, _adventure(session))
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    assert "Goblin Arrows" in build_lore_query(context, "Search the bodies.")


def test_a_campaign_whose_book_was_removed_keeps_playing(engine) -> None:
    with Session(engine) as session:
        adventure_id = _adventure(session)
        campaign_id = _campaign(session, adventure_id)
        session.delete(session.get(AdventureBook, adventure_id))
        for section in session.exec(select(AdventureSection)).all():
            session.delete(section)
        session.commit()
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    assert context.adventure is None
    _system, user = build_dm_prompt(context, "Look around.", [])
    assert "Adventure guide" not in user


def test_campaigns_without_an_adventure_are_unchanged(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session, None)
        assert session.get(CampaignAdventure, campaign_id) is None
        assert build_campaign_context(session, campaign_id, turn_limit=20).adventure is None


def test_the_opening_scene_starts_the_adventure(engine) -> None:
    from dndllm26.game.prompts import build_campaign_intro_messages

    with Session(engine) as session:
        with_adventure = build_campaign_context(
            session, _campaign(session, _adventure(session)), turn_limit=5
        )
    _system, user = build_campaign_intro_messages(with_adventure, [])
    assert "open the adventure at its current part" in user.casefold()


@pytest.mark.parametrize(
    ("pull", "turns", "expected"),
    [
        ("loose", 13, None),
        ("loose", 14, "Bring a hook"),
        ("loose", 28, "the plot comes to the hero"),
        ("firm", 4, "Bring a hook"),
        ("firm", 8, "the plot comes to the hero"),
        ("firm", 3, None),
    ],
)
def test_plot_pull_changes_how_soon_the_gm_steers(engine, pull, turns, expected) -> None:
    from dndllm26.db.models import CampaignAdventure
    from dndllm26.game.adventure_store import set_adventure_pull

    with Session(engine) as session:
        campaign_id = _campaign(session, _adventure(session))
        set_adventure_pull(session, campaign_id, pull)
        link = session.get(CampaignAdventure, campaign_id)
        link.turns_off_plot = turns
        session.add(link)
        session.commit()
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, user = build_dm_prompt(context, "I wander.", [])
        if expected is None:
            assert "Bring a hook" not in user and "comes to the hero" not in user
        else:
            assert expected in user


def test_the_journal_names_the_book_and_pull_but_no_chapters(engine) -> None:
    from dndllm26.game.adventure_store import set_adventure_pull
    from dndllm26.game.campaigns import campaign_detail

    with Session(engine) as session:
        campaign_id = _campaign(session, _adventure(session))
        assert campaign_detail(session, campaign_id, turn_limit=10)["adventure"] == {
            "book": "Lost Mine of Phandelver",
            "pull": "normal",
        }
        set_adventure_pull(session, campaign_id, "firm")
        assert campaign_detail(session, campaign_id, turn_limit=10)["adventure"]["pull"] == "firm"
        plain = _campaign(session, None)
        assert campaign_detail(session, plain, turn_limit=10)["adventure"] is None


def test_pull_needs_an_adventure_campaign(engine) -> None:
    from dndllm26.core.errors import NotFoundError
    from dndllm26.game.adventure_store import set_adventure_pull

    with Session(engine) as session:
        plain = _campaign(session, None)
        with pytest.raises(NotFoundError):
            set_adventure_pull(session, plain, "firm")

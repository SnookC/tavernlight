from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Campaign, Character, GameEvent, Turn
from dndllm26.game.story_export import story_markdown


def test_the_story_reads_like_a_book_with_party_chronicle_and_every_turn(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="The Shattered Gate", setting="A broken city.", tone="grim")
        session.add(campaign)
        session.flush()
        cid = campaign.id
        session.add(
            Character(
                campaign_id=cid,
                name="Ser Aldric",
                ancestry="Human",
                character_class="Paladin",
                role="protagonist",
                level=3,
            )
        )
        session.add(
            Character(campaign_id=cid, name="Mara", ancestry="Elf", character_class="Rogue")
        )
        session.add(
            GameEvent(
                campaign_id=cid,
                event_type="chronicle_entry",
                payload_json='{"text": "Aldric reached the gate."}',
            )
        )
        for speaker, content in [
            ("DM", "Rain falls on the broken gate."),
            ("Player", "I climb the wall."),
            ("Roll", "Athletics: 14 + 3 = 17 vs DC 12 - success"),
            ("System", "Ser Aldric spends a level 1 spell slot."),
            ("DM", "You haul yourself over.\n\nBeyond lies the old market."),
        ]:
            session.add(Turn(campaign_id=cid, speaker=speaker, content=content))
        session.commit()

        text = story_markdown(session, cid)

    assert text.startswith("# The Shattered Gate\n")
    assert "Ser Aldric - Human Paladin, level 3 (hero)" in text
    assert "Mara - Elf Rogue, level 1" in text
    assert "## Story so far\n\nAldric reached the gate." in text
    assert "> **Ser Aldric:** I climb the wall." in text
    assert "*Roll - Athletics: 14 + 3 = 17 vs DC 12 - success*" in text
    assert "*Ser Aldric spends a level 1 spell slot.*" in text
    assert "You haul yourself over.\n\nBeyond lies the old market." in text
    assert text.index("Rain falls") < text.index("I climb") < text.index("You haul")


def test_a_new_story_with_no_turns_or_chronicle_still_exports(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Fresh Start", setting="Nowhere yet.", tone="hopeful")
        session.add(campaign)
        session.commit()
        text = story_markdown(session, campaign.id)
    assert text.startswith("# Fresh Start\n")
    assert "## Story so far" not in text
    assert "The tale has not begun yet." in text

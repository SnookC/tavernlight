"""Captain Roz Tarn is a woman today as she was yesterday."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.holdings import take_over
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.pronouns import he_or_she, pronoun_line, told_as
from tests.game.test_gm_quests import _ready


def test_the_story_says_who_is_who() -> None:
    scenes = [
        "Lena shifts uncomfortably, glancing at Eli. “I heard he might know,” she says.",
        "Lena’s hand moves to her pouch. Darrick narrows his eyes.",
        "Kellen offers you a ledger. “Here,” he says.",
        "Grist hands Lena his hat.",
    ]
    assert told_as("Lena", scenes) == "she" and told_as("Kellen", scenes) == "he"
    assert told_as("Darrick", scenes) == "he" and told_as("Grist", scenes) == ""
    assert told_as("Mirabel", scenes) == ""


def test_the_captain_stays_a_woman(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        take_over(session, cid, "ship")
        session.add(
            Turn(campaign_id=cid, speaker="DM", content="Captain Roz Tarn grins, and he waves.")
        )
        session.add(
            Turn(
                campaign_id=cid,
                speaker="DM",
                content="Brin nods. He points at the hill. Brin wipes his face.",
            )
        )
        session.commit()
        assert he_or_she(session, cid, ["Captain Roz Tarn", "Brin", "the guard", "Zed"]) == (
            ("Captain Roz Tarn", "she"), ("Brin", "he"))  # fmt: skip
        world = build_campaign_context(session, cid, turn_limit=5)
        assert ("Captain Roz Tarn", "she") in world.world.who_is_who
        assert (
            "Captain Roz Tarn is a woman"
            in build_dm_prompt(world, "I ask Captain Tarn to hurry.", [])[1]
        )
        assert "is a woman" not in build_dm_prompt(world, "I walk away.", [])[1]
    assert pronoun_line((("Tam Weir", "he"),), "I go to Weir") == "Tam Weir is a man."

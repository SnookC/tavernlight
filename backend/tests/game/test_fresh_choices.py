"""Suggested actions should not repeat what was just offered or what the player already did.

The pairs below come from a real save where the same suggestions kept coming back.
"""

from __future__ import annotations

import asyncio

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.game.text import fresh_choices, is_similar_choice
from dndllm26.game.types import WorldSnapshot
from dndllm26.game.world import analyse_world_update
from tests.game.party import make_party


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Examine torn parchment for clues.", "Inspect torn parchment near wall."),
        ("Follow footprints into quarter.", "Follow faint footprints."),
        ("Wait for guard to pass.", "Wait for the guard to pass by."),
        ("Listen at the door.", "Listen at the door"),
        ("Open the splintered door.", "Open the door quietly."),
    ],
)
def test_reworded_repeats_count_as_the_same_choice(first: str, second: str) -> None:
    assert is_similar_choice(first, second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Talk to the guard.", "Sneak past the guard."),
        ("Search alley for clues.", "Search ancient records."),
        ("Attempt to persuade the guard.", "Try to sneak past the guard."),
        ("Search alley for clues.", "Search alley for hidden paths."),
    ],
)
def test_different_ideas_are_not_treated_as_repeats(first: str, second: str) -> None:
    assert not is_similar_choice(first, second)


def test_fresh_choices_drops_repeats_and_never_leaves_fewer_than_two() -> None:
    recent = ["Follow footprints into quarter.", "Examine torn parchment for clues."]
    result = fresh_choices(
        [
            "Follow faint footprints.",
            "Inspect torn parchment near wall.",
            "Climb the wall to scout.",
        ],
        recent,
    )
    assert result[0] == "Climb the wall to scout."
    assert len(result) >= 2
    assert not any(is_similar_choice(choice, old) for choice in result for old in recent)
    assert len({choice.casefold() for choice in result}) == len(result)


def test_fresh_choices_keeps_a_lone_choice_when_nothing_repeated() -> None:
    assert fresh_choices(["Approach the guard"], ["Talk to the archivist."]) == [
        "Approach the guard"
    ]


class RepeatingWorldModel:
    utility_model = "test"

    def __init__(self) -> None:
        self.user = ""

    async def chat_structured(
        self, _system: str, user: str, *_args, **_kwargs
    ) -> WorldUpdateOutput:
        self.user = user
        return WorldUpdateOutput(
            location="Alley",
            objective="Find the forger",
            summary="The guard paces.",
            choices=[
                "Follow footprints into quarter.",
                "Inspect torn parchment near wall.",
                "Climb the wall.",
            ],
            facts=[],
            npcs=[],
        )


def test_world_update_shows_history_to_the_model_and_filters_repeats() -> None:
    current = WorldSnapshot(
        current_location="Alley",
        active_objective="Find the forger",
        scene_summary="A guard paces.",
        choices=("Follow footprints into quarter.", "Wait for guard to pass."),
        recent_choices=("Follow footprints into quarter.", "Wait for guard to pass."),
        recent_actions=("Examine torn parchment for clues.",),
    )
    model = RepeatingWorldModel()
    result = asyncio.run(
        analyse_world_update(model, "The guard paces.", current, action="Look around.")  # type: ignore[arg-type]
    )
    assert "Follow footprints into quarter." in model.user
    assert "Examine torn parchment for clues." in model.user
    assert result.choices[0] == "Climb the wall."
    assert "Follow footprints into quarter." not in result.choices
    assert len(result.choices) >= 2


def test_context_carries_recent_suggestions_and_actions(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        for choices in (
            ["Old idea one.", "Old idea two."],
            ["Open the door.", "Listen at the door."],
        ):
            add_event(session, campaign_id, "choices_updated", {"choices": choices})
        session.add(Turn(campaign_id=campaign_id, speaker="Player", content="Knock on the door."))
        session.commit()
        world = build_campaign_context(session, campaign_id, turn_limit=20).world
    assert "Open the door." in world.recent_choices
    assert "Old idea one." in world.recent_choices
    assert world.recent_actions[-1] == "Knock on the door."


def test_fresh_choices_still_gives_two_when_every_spare_idea_was_used() -> None:
    from dndllm26.game.text import _FRESH_FALLBACKS

    result = fresh_choices(
        ["Follow faint footprints."], ["Follow footprints into quarter.", *_FRESH_FALLBACKS]
    )
    assert len(result) >= 2


def test_suggestions_on_screen_count_as_recent_even_without_history() -> None:
    current = WorldSnapshot(
        current_location="Alley",
        active_objective="Find the forger",
        scene_summary="A guard paces.",
        choices=("Follow footprints into quarter.", "Inspect torn parchment near wall."),
    )
    result = asyncio.run(
        analyse_world_update(RepeatingWorldModel(), "The guard paces.", current)  # type: ignore[arg-type]
    )
    assert "Follow footprints into quarter." not in result.choices
    assert result.choices[0] == "Climb the wall."


def test_opening_scene_suggestions_count_as_recent(engine) -> None:
    from dndllm26.db.models import CampaignOpening
    from dndllm26.game.openings import complete_opening
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        campaign_id = make_party(session)
        from sqlmodel import select

        opening = session.exec(
            select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
        ).one()
        opening.status = "processing"
        session.add(opening)
        session.commit()
        complete_opening(
            session,
            opening_id=opening.id,
            narration="A lantern gate looms.",
            world_update=WorldUpdate(
                location="Lantern Gate",
                objective="Get inside",
                summary="You arrive.",
                choices=("Ask Mara about the footprints", "Inspect the loose grate"),
                facts=(),
                npcs=(),
            ),
        )
        session.add(Turn(campaign_id=campaign_id, speaker="Player", content="Look around."))
        add_event(session, campaign_id, "choices_updated", {"choices": ["Check your gear."]})
        session.commit()
        world = build_campaign_context(session, campaign_id, turn_limit=20).world
    assert "Ask Mara about the footprints" in world.recent_choices


ESCAPE = (
    "The flickering light ahead grows more intense as you press deeper into the shadows. The "
    "guards pass without noticing your presence. As they round the corner, their heavy boots "
    "echo through the corridor before fading away. The passage ahead now offers a momentary "
    "respite, the flickering light inviting you to proceed further into the stone labyrinth."
)


def test_padding_comes_from_the_scene_not_a_stock_list() -> None:
    """After Mira hid from the guards and was alone in a passage, the padding offered
    'Ask someone nearby what they know.' and 'Change your approach entirely.' The padding now
    reads the scene: here, the passage ahead and the light."""
    result = fresh_choices([], ["Hide in the shadows until the guards pass."], scene=ESCAPE)
    assert len(result) >= 2
    joined = " ".join(result).casefold()
    assert "passage" in joined or "light" in joined, result
    assert not any("someone nearby" in choice.casefold() for choice in result), result
    assert "Change your approach entirely." not in result


def test_asking_around_is_offered_only_when_someone_is_there() -> None:
    crowd = "A tired keeper named Mara sits beside a brass lantern, turning a scrap of cloth."
    assert any(
        "Mara" in choice or "nearby" in choice
        for choice in fresh_choices([], ["Look around."], scene=crowd)
    )


def test_the_gm_is_told_to_suggest_talking_only_to_people_present() -> None:
    from dndllm26.game.prompts import build_world_update_messages

    _system, user = build_world_update_messages(ESCAPE, None, action="Hide.")
    assert "only with someone actually present" in user


def test_a_door_somebody_sees_you_to_is_no_idea() -> None:
    from dndllm26.game.text import scene_ideas

    assert scene_ideas("Dagny Holt's grateful smile follows you to the door.") == []
    assert scene_ideas("At the end stands a heavy iron door.") == ["Try the door."]
    assert scene_ideas("The gate is locked, and rusty.") == ["Try the gate."]
    assert scene_ideas("There is a trapdoor under the rug.") == ["Try the trapdoor."]


def test_people_keep_their_whole_name_in_an_idea() -> None:
    from dndllm26.game.text import scene_ideas

    assert scene_ideas("Tam Weir nods briskly.") == ["Talk some more with Tam Weir."]
    assert scene_ideas("The merchant Jorin grins.") == ["Talk some more with Jorin."]
    assert scene_ideas("He nods. Then Old Marta says no.") == ["Talk some more with Old Marta."]


def test_what_still_waits_comes_before_a_bland_idea() -> None:
    """On the ghost ship: the galley and the hold hadn't been looked at, and the button said to ask
    what was cheap today."""
    galley, hold = "Search the galley.", "Check the cargo hold."
    offered = ["Call out to the crew.", galley, hold]
    result = fresh_choices(
        ["Call out to the crew."], offered, done=["I call out to the crew."], earlier=offered,
        scene="Nobody answers. The lantern swings.",
    )  # fmt: skip
    assert result[:2] == [galley, hold]


def test_what_the_hero_has_taken_on_comes_before_what_was_offered() -> None:
    result = fresh_choices(
        [], ["Search the galley."], done=[], earlier=["Search the galley."],
        errands=["Go to the lighthouse."], scene="Rain.",
    )  # fmt: skip
    assert result == ["Go to the lighthouse.", "Search the galley."]

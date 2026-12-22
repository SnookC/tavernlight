"""Even a maxed-out turn must fit the GM's context window with room left for the reply."""

from __future__ import annotations

import dataclasses

from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.types import AdventureSnapshot
from tests.game.party import make_party

# 12288-token window, about 1,000 tokens kept for the reply, ~3.6 characters per token at worst.
PROMPT_CHAR_BUDGET = 38_000


def test_a_maxed_out_turn_fits_the_window(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=2)
        for number in range(30):
            session.add(Turn(campaign_id=campaign_id, speaker="DM", content="word " * 400))
        session.commit()
        context = build_campaign_context(session, campaign_id, turn_limit=14)
    long = "x" * 900
    context = dataclasses.replace(
        context,
        chronicle=tuple(f"Entry {n}: {long}" for n in range(8)),
        world=dataclasses.replace(
            context.world,
            npc_feelings=tuple(f"NPC {n}: friendly ({long[:400]})" for n in range(8)),
            places_visited=tuple(f"Place number {n} of the long road" for n in range(12)),
            roads=tuple(
                f"Place number {n} of the long road to Place number {n + 1}" for n in range(20)
            ),
            facts=tuple("A fact " + "y" * 150 for _ in range(20)),
        ),
        adventure=AdventureSnapshot(
            book="Lost Mine of Phandelver",
            outline=tuple(f"Part {n}: a long section title here" for n in range(25)),
            outline_here=3,
            current_title="Part 3: a long section title here",
            summary="s" * 1500,
            npcs=tuple("n" * 200 for _ in range(6)),
            places=tuple("p" * 200 for _ in range(6)),
            hooks=tuple("h" * 200 for _ in range(4)),
            secrets=tuple("c" * 200 for _ in range(4)),
            read_aloud="r" * 1500,
            next_title="Part 4: the next one",
            next_hooks=tuple("k" * 200 for _ in range(3)),
        ),
    )
    lore = [{"filename": "MM.pdf", "page": n, "text": "lore " * 300} for n in range(10)]
    system, story = build_dm_prompt(context, "I look around.", lore)
    assert len(system) + len(story) < PROMPT_CHAR_BUDGET, len(system) + len(story)


def test_budgets_keep_the_newest_chronicle_entries() -> None:
    from dndllm26.game.prompts import _newest_within

    entries = [f"Entry {n} " + "x" * 900 for n in range(8)]
    kept = _newest_within(entries, 3000)
    assert kept[-1].startswith("Entry 7") and kept[0].startswith("Entry 5") and len(kept) == 3
    feelings = ["Newest: friendly", "Older: wary", "Oldest: hostile"]
    assert _newest_within(feelings, 30, newest_first=True) == ["Newest: friendly", "Older: wary"]


def test_the_helper_has_room_to_answer_a_busy_turn() -> None:
    import asyncio

    from dndllm26.game.schemas import WorldUpdateOutput
    from dndllm26.game.types import WorldSnapshot
    from dndllm26.game.world import analyse_world_update

    seen: dict[str, int] = {}

    class Model:
        utility_model = "helper"

        async def chat_structured(self, *_args, num_predict: int = 0, **_kwargs):
            seen["num_predict"] = num_predict
            return WorldUpdateOutput(
                location="Road", objective="Go", summary="Rain.", choices=["Wait."]
            )

    snapshot = WorldSnapshot(
        current_location="Road", active_objective="Go", scene_summary="", choices=()
    )
    asyncio.run(analyse_world_update(Model(), "Rain falls.", snapshot))  # type: ignore[arg-type]
    # A realistic busy turn (new facts, NPCs, a quest, feelings, time) is about 660 tokens of JSON.
    assert seen["num_predict"] >= 1000

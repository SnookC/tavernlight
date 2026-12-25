from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
import logging
import re

from dndllm26.core.errors import ModelResponseError, ModelUnavailableError
from dndllm26.game.prompts import (
    build_identity_retry_messages,
    needs_rewriting,
    protagonist_identity_violations,
    safe_second_person_narration,
)
from dndllm26.game.text import MAX_DM_CHARS, mostly_told_before, runs_on, trim_dm_text
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)


async def bounded_narration(
    models: ModelService, system: str, prompt: str, *, narration_style: str, action: str = ""
) -> AsyncIterator[str]:
    """The scene as it is written. With the player's `action`, the writing stops where the GM starts
    to play the hero's part: nobody should wait for what will be struck out, or see it go."""
    remaining = MAX_DM_CHARS
    told = ""
    async with aclosing(
        models.stream_dm(system, prompt, narration_style=narration_style)
    ) as stream:
        async for token in stream:
            fragment = token[:remaining]
            if fragment:
                remaining -= len(fragment)
                yield fragment
                told += fragment
                if action and re.search(r"[.!?\"”\n]", fragment) and runs_on(told, action):
                    return
            if remaining == 0:
                return


async def collect_dm_narration(
    models: ModelService, system: str, prompt: str, *, narration_style: str
) -> str:
    return trim_dm_text(
        "".join(
            [
                fragment
                async for fragment in bounded_narration(
                    models, system, prompt, narration_style=narration_style
                )
            ]
        )
    )


_AGAIN = (
    "\n\nYour first draft repeated the last scene. Write this one new: nobody says a line again that "
    "they have said before, whatever the player asked is answered in the first two sentences, and "
    "something happens that hasn't happened yet."
)


SHORTEST = 8  # words; less than that is no scene
_IN_FULL = "\n\nWrite the whole scene, in English only."


async def told_afresh(
    models: ModelService, system: str, prompt: str, draft: str, told: Sequence[str],
    *, narration_style: str,
) -> str:  # fmt: skip
    """A scene that is mostly a copy of the last one gets written once more, and so does one that broke
    off after a few words."""
    broke_off = len(draft.split()) < SHORTEST
    if not (broke_off or mostly_told_before(draft, told)):
        return draft
    logger.info("The scene broke off or mostly repeated the last one; asking for another.")
    try:
        again = await collect_dm_narration(
            models, system, prompt + (_IN_FULL if broke_off else _AGAIN),
            narration_style=narration_style,
        )  # fmt: skip
    except (ModelUnavailableError, ModelResponseError):
        return draft
    if broke_off:
        return again if len(again.split()) > len(draft.split()) else draft
    return again if again and not mostly_told_before(again, told) else draft


async def ensure_second_person(
    models: ModelService,
    text: str,
    protagonist: str,
) -> str:
    if not protagonist_identity_violations(text, protagonist):
        return text
    if not needs_rewriting(text, protagonist):  # another trip to the model takes seconds
        return safe_second_person_narration(text, protagonist)
    system, prompt = build_identity_retry_messages(text, protagonist)
    try:
        retry = await collect_dm_narration(
            models,
            system,
            prompt,
            narration_style="focused",
        )
    except (ModelUnavailableError, ModelResponseError):
        logger.warning("Identity rewrite failed; applying deterministic second-person repair")
        retry = ""
    if retry and not protagonist_identity_violations(retry, protagonist):
        return retry
    return safe_second_person_narration(retry or text, protagonist)

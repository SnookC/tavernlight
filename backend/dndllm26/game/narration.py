from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
import logging
import re

from dndllm26.core.errors import ModelResponseError, ModelUnavailableError
from dndllm26.game.fresh_names import FreshNames
from dndllm26.game.arrivals import gone_hint, stayed_behind
from dndllm26.game.prompts import (
    build_identity_retry_messages,
    needs_rewriting,
    protagonist_identity_violations,
    safe_second_person_narration,
)
from dndllm26.game.story_people import alive_hint, found_dead
from dndllm26.game.telling import (
    AS_ALWAYS,
    TAKES,
    Manner,
    may_end_here,
    sound_until,
    whole_sentences,
    without_the_bad_part,
)
from dndllm26.game.plain_air import PlainAir
from dndllm26.game.text import (
    MAX_DM_CHARS,
    leave_to_player,
    mostly_told_before,
    runs_on,
    trim_dm_text,
)
from dndllm26.game.the_dead import (
    hint,
    hint_open,
    let_them_lie,
    lid_up,
    stays_shut,
    up_and_about,
)
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)


async def bounded_narration(
    models: ModelService, system: str, prompt: str, *, narration_style: str, action: str = "",
    manner: Manner = AS_ALWAYS, taken: list[str] | None = None, so_far: str = "", named: str = "",
) -> AsyncIterator[str]:  # fmt: skip
    """The scene as it's written, and nobody new in it is called Elara. `named` has been met before."""
    names, air = FreshNames(f"{system}\n{prompt}\n{named}\n{so_far}"), PlainAir()
    async with aclosing(
        _as_written(
            models,
            system,
            prompt,
            narration_style=narration_style,
            action=action,
            manner=manner,
            taken=taken,
            so_far=so_far,
        )  # fmt: skip
    ) as scene:
        async for fragment in scene:
            if shown := air.feed(names.feed(fragment)):
                yield shown
    if shown := air.feed(names.rest()) + air.rest():
        yield shown


async def _as_written(
    models: ModelService, system: str, prompt: str, *, narration_style: str, action: str = "",
    manner: Manner = AS_ALWAYS, taken: list[str] | None = None, so_far: str = "",
) -> AsyncIterator[str]:  # fmt: skip
    """The scene as it is written. With the player's `action`, the writing stops where the GM starts
    to play the hero's part: nobody should wait for what will be struck out, or see it go."""
    if manner.watch and action and models.goes_on:
        async with aclosing(
            _watched(models, system, prompt, narration_style, action, manner, taken, so_far)
        ) as scene:
            async for fragment in scene:
                yield fragment
        return
    remaining = MAX_DM_CHARS
    told = ""
    async with aclosing(
        models.stream_dm(system, prompt, narration_style=narration_style, warmth=manner.warmth)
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


async def _watched(
    models: ModelService, system: str, prompt: str, narration_style: str, action: str, manner: Manner,
    taken: list[str] | None = None, so_far: str = "",
) -> AsyncIterator[str]:  # fmt: skip
    """The scene, one sentence behind the writing. A sentence that doesn't belong in it is taken back before anybody
    has seen it, and the storyteller goes on from the one before."""
    shown = kept = so_far
    if so_far and may_end_here(so_far) and not _no_answer(so_far, action):
        return
    for take in range(TAKES + 1):
        text, spoilt, out = kept, False, ""
        looked = (
            take < TAKES
        )  # the last time it may go as it comes: what comes after this mends it as ever
        try:
            async with aclosing(
                models.stream_dm(
                    system, prompt, narration_style=narration_style, warmth=manner.warmth, so_far=kept
                )
            ) as stream:  # fmt: skip
                async for token in stream:
                    if text and text == kept and token[:1].isalnum() | (token[:1] in '"“'):
                        text += " "
                    text = (text + token)[:MAX_DM_CHARS]
                    if not re.search(r"\s", token) or len(whole := whole_sentences(text)) <= len(
                        kept
                    ):
                        continue
                    good = sound_until(whole, action) if looked else len(whole)
                    if good < len(whole) and good >= len(shown):
                        kept, spoilt = without_the_bad_part(whole, good, action), True
                        out = whole[good:].strip()
                        break
                    if runs_on(
                        whole + "\n", action
                    ):  # a deal, or the hero's turn: that's where it ends
                        text = kept = whole
                        break
                    kept = whole
                    # The newest one waits: only what comes after a line says who has spoken it.
                    ready = whole_sentences(whole)
                    if len(ready) > len(shown):
                        yield ready[len(shown) :]
                        shown = ready
                    if len(text) >= MAX_DM_CHARS:
                        break
        except (ModelResponseError, ModelUnavailableError):
            if not may_end_here(kept):
                raise
            break
        if not spoilt:
            good = sound_until(text.rstrip(), action, over=True) if looked else len(text)
            if good >= len(text.rstrip()) or good < len(shown):
                kept = text.rstrip()
                break
            kept, out = text[:good], text[good:].strip()
        logger.info("A sentence was taken back.")
        if taken is not None and out:
            taken.append(out)
        if may_end_here(kept) and not _no_answer(kept, action):
            break
    if len(kept) > len(shown):
        yield kept[len(shown) :]


async def collect_dm_narration(
    models: ModelService, system: str, prompt: str, *, narration_style: str, named: str = ""
) -> str:
    return trim_dm_text(
        "".join(
            [
                fragment
                async for fragment in bounded_narration(
                    models, system, prompt, narration_style=narration_style, named=named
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


_ANSWER_THEM = (
    "\n\nThe player's words above have been said and heard already. Don't have them said again, and don't "
    "have anybody ask what brings the hero here: whoever is spoken to answers them in the first two "
    "sentences, and then does something."
)
_ENDS_ASKING = re.compile(r"\?[\"”][^\"“”?]{0,90}$")


def _asks_it_back(told: str, action: str) -> bool:
    """ "Have you thought about my 75,000?" asks the hero. "Have you thought about my 75,000 gold
    pieces?" asks Orsolya."""

    def questions(text: str) -> list[set[str]]:
        spoken = " ".join(re.findall(r"[\"“]([^\"“”]*)[\"”]", text))
        return [
            words for one in re.findall(r"[^.!?]*\?", spoken)
            if len(words := set(re.findall(r"[a-z\d']+", one.casefold().replace("’", "'")))) >= 5
        ]  # fmt: skip

    asked = questions(action)
    return any(
        len(mine & theirs) >= 0.8 * len(mine) and len(mine & theirs) >= 0.7 * len(theirs)
        for mine in asked for theirs in questions(told)[:2]
    )  # fmt: skip


def _no_answer(draft: str, action: str) -> bool:
    """ "What brings you here?" she asks. "I need the bill of sale," you reply. And that was all."""
    if not action:
        return False
    left = leave_to_player(draft, action)
    if _asks_it_back(left, action):
        return True
    return len(left.split()) < min(45, len(draft.split())) and bool(
        _ENDS_ASKING.search(left.strip())
    )


async def _with_an_answer(
    models: ModelService, system: str, prompt: str, draft: str, action: str, narration_style: str,
    named: str = "",
) -> str:  # fmt: skip
    logger.info("The scene ended before anybody answered; asking for another.")
    try:
        again = await collect_dm_narration(
            models, system, prompt + _ANSWER_THEM, narration_style=narration_style, named=named
        )
    except (ModelUnavailableError, ModelResponseError):
        return draft
    words = len(leave_to_player(again, action).split())
    return again if words > len(leave_to_player(draft, action).split()) else draft


_GAINS = re.compile(
    r"\b(?:f[io]nd|found|notic|spot|discover|reveal|uncover|sees?\b|saw|learn|recogni|remember|reali[sz]|hears?\b|heard|open|giv|hand|agree|fall|stop|calm|come|appear|"
    r"stand|lie|point|show|lead|tell|explain|nod|smil|relax|yield|give|break|slip|reach|there (?:is|are)|make out|catch|lift|turn|pull|free|safe)\w*",
    re.I,
)
_IT_WORKED = (
    "\n\nThe check succeeded, and your first draft stopped before anything came of it. Write the scene again: the hero has what this "
    "move was after by the second sentence, and it has a name, a place or a shape."
)


def came_to_nothing(draft: str) -> bool:
    """ "Your eyes scan the streets, searching for another bridge." And that was a 21."""
    lines = [one for one in re.split(r"(?<=[.!?])\s+", draft.strip()) if one]
    return (
        bool(lines) and len(draft.split()) < 60 and not re.search(r"[\"“]", draft)
        and bool(re.search(r"\b(?:search|look|scan|seek|hunt|comb)\w*\b", lines[-1], re.I))
        and not _GAINS.search(re.sub(r"\bmake your way\b", " ", lines[-1]))
    )  # fmt: skip


async def told_afresh(
    models: ModelService, system: str, prompt: str, draft: str, told: Sequence[str],
    *, narration_style: str, action: str = "", dead: Sequence[str] = (),
    inside: str = "", won: bool = False, named: str = "", alive: Sequence[str] = (),
) -> str:  # fmt: skip
    """A scene that is mostly a copy of the last one gets written once more, and so does one that broke
    off after a few words, or that is over when the player's own lines are taken out of it, or that has
    somebody up and about who was killed."""
    broke_off = len(draft.split()) < SHORTEST
    if not broke_off and (name := up_and_about(draft, dead, action)):
        logger.info("Somebody dead was up and about; asking for another scene.")
        try:
            again = await collect_dm_narration(
                models, system, prompt + hint(name), narration_style=narration_style, named=named
            )
        except (ModelUnavailableError, ModelResponseError):
            again = ""
        draft = again if len(again.split()) >= SHORTEST else draft
        draft = let_them_lie(draft, dead) if up_and_about(draft, dead, action) else draft
        return lid_up(draft, inside) if inside and stays_shut(draft) else draft
    if not broke_off and (name := found_dead(draft, alive)):
        logger.info("Somebody whom the adventure needs was found dead; asking for another scene.")
        try:
            again = await collect_dm_narration(
                models,
                system,
                prompt + alive_hint(name),
                narration_style=narration_style,
                named=named,
            )
        except (ModelUnavailableError, ModelResponseError):
            return draft
        return again if len(again.split()) >= SHORTEST and not found_dead(again, alive) else draft
    if inside and not broke_off and stays_shut(draft):
        logger.info("The chest is open and the scene says that it isn't; asking for another.")
        try:
            again = await collect_dm_narration(
                models,
                system,
                prompt + hint_open(inside),
                narration_style=narration_style,
                named=named,
            )
        except (ModelUnavailableError, ModelResponseError):
            again = ""
        draft = again if len(again.split()) >= SHORTEST else draft
        return lid_up(draft, inside) if stays_shut(draft) else draft
    if not broke_off and _no_answer(draft, action):
        return await _with_an_answer(models, system, prompt, draft, action, narration_style, named)
    if not broke_off and (where := stayed_behind(draft, action)):
        logger.info("The hero has gone somewhere else, and the scene hasn't; asking for another.")
        try:
            again = await collect_dm_narration(
                models,
                system,
                prompt + gone_hint(where),
                narration_style=narration_style,
                named=named,
            )
        except (ModelUnavailableError, ModelResponseError):
            return draft
        return (
            again if len(again.split()) >= SHORTEST and not stayed_behind(again, action) else draft
        )
    if won and not broke_off and came_to_nothing(draft):
        logger.info("The check succeeded and nothing came of it; asking for another scene.")
        try:
            again = await collect_dm_narration(
                models, system, prompt + _IT_WORKED, narration_style=narration_style, named=named
            )
        except (ModelUnavailableError, ModelResponseError):
            return draft
        return again if len(again.split()) >= SHORTEST and not came_to_nothing(again) else draft
    if not (broke_off or mostly_told_before(draft, told)):
        return draft
    logger.info("The scene broke off or mostly repeated the last one; asking for another.")
    try:
        again = await collect_dm_narration(
            models, system, prompt + (_IN_FULL if broke_off else _AGAIN),
            narration_style=narration_style, named=named,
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

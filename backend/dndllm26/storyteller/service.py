"""Finds the storyteller, wakes it, or brings it: the engine first, then the model, with a line for the screen
all the while. What's been brought is never brought twice, also after a lost connection or a closed window."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
import hashlib
import logging
from pathlib import Path
import shutil
import ssl
import sys
from time import monotonic
from typing import Any, Literal

import certifi
import httpx2 as httpx

from dndllm26 import desktop
from dndllm26.core.errors import AppError, ConflictError, ModelUnavailableError, ValidationError
from dndllm26.llm.client import ModelService
from dndllm26.llm.providers import PRESETS
from dndllm26.storyteller import engine as engines
from dndllm26.storyteller.choices import (
    CHOICE,
    CHOICES,
    INDEX,
    INDEX_SIZE,
    Choice,
    gigabytes,
    suits,
    warning,
)
from dndllm26.storyteller.engine import OWN, SUMS, UNPACKED, Engine, Part, parts
from dndllm26.storyteller.pc import Card, best_card, free_space

logger = logging.getLogger(__name__)

State = Literal["ready", "elsewhere", "asleep", "missing", "none", "coming", "failed"]
COMES_FROM = ("github.com", "githubusercontent.com")  # and nowhere else
TRIES = 6
AWAKE = 40.0  # seconds it may take to start
SLOW = 5  # words a second


class Lost(Exception):
    """What went wrong, in a sentence for the player."""


@dataclass(slots=True)
class Errand:
    choice: str = ""
    step: str = ""
    told: str = ""
    done: int = 0
    total: int = 0
    began: float = 0.0
    speed: float = 0.0  # bytes a second


class Storyteller:
    def __init__(
        self,
        home: Path,
        models: ModelService,
        use: Callable[[str], None],
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        look: Callable[[], Card | None] = best_card,
        can_bring: bool | None = None,
    ) -> None:
        self.engine = Engine(home)
        self.home = home
        self._models = models
        self._use = use  # writes the chosen model into the settings
        self._transport = transport
        self._look = look
        self._can_bring = sys.platform == "win32" if can_bring is None else can_bring
        self._card: Card | None = None
        self._looked = False
        self._task: asyncio.Task[None] | None = None
        self._waking: asyncio.Task[None] | None = None
        self._errand = Errand()
        self._failed = ""
        self._note = ""
        self._insists = False  # on an engine of its own, although there's another

    # --- Coming and going with the game ------------------------------------------------------------------

    @property
    def _ours_to_keep(self) -> bool:
        """Only where the game talks to an Ollama on this PC at its usual address, or to its own."""
        return self._models.endpoint.identity in {"ollama:http://127.0.0.1:11434", f"ollama:{OWN}"}

    async def start(self) -> None:
        """Never in the way of the game's own start."""
        if self._ours_to_keep:
            self._waking = asyncio.create_task(self._wake_quietly())

    async def _wake_quietly(self) -> None:
        try:
            if self.engine.here:
                await self._wake()
            elif not await self._answers() and (theirs := engines.installed_elsewhere()):
                # Installed, and asleep: the commonest reason why nobody answers.
                self.engine.start(theirs, url=self._models.endpoint.base_url)
                await self._until_awake()
        except Exception:
            logger.warning("The storyteller's engine didn't start", exc_info=True)

    async def stop(self) -> None:
        for task in (self._task, self._waking):
            if task is not None and not task.done():
                task.cancel()
                with suppress(asyncio.CancelledError, Exception):
                    await task
        await asyncio.to_thread(self.engine.stop)

    async def _wake(self) -> None:
        self._models.move_to(OWN)
        if not await self._answers():
            self.engine.start()
            await self._until_awake()

    async def _answers(self) -> bool:
        try:
            await self._models.model_catalog(refresh=True)
        except AppError:
            return False
        return True

    async def _until_awake(self) -> None:
        end = monotonic() + AWAKE
        while monotonic() < end:
            if await self._answers():
                return
            if not self.engine.running:
                break
            await asyncio.sleep(0.4)
        raise Lost(
            "The storyteller is here, but it doesn't start. An antivirus program may be holding it back. "
            f"What it said itself is in {self.home / 'engine.log'}."
        )

    # --- For the screen ----------------------------------------------------------------------------------

    async def card(self) -> Card | None:
        if not self._looked:
            self._card = await asyncio.to_thread(self._look)
            self._looked = True
        return self._card

    async def view(self) -> dict[str, Any]:
        card = await self.card()
        state = await self._state()
        best = suits(card)
        errand = self._errand
        here = await self._here() if state != "elsewhere" else []
        room = await asyncio.to_thread(free_space, self.home)
        return {
            "state": state, "own": self.engine.here, "theirs": engines.installed_elsewhere() is not None, "can_bring": self._can_bring or state == "missing",
            "card": card and {"name": card.name, "gigabytes": card.gigabytes}, "free": room,
            "model": self._models.chat_model, "failed": self._failed, "note": self._note,
            "coming": {
                "choice": errand.choice, "step": errand.step, "told": errand.told, "done": errand.done,
                "total": errand.total, "left": self._left(errand),
            } if state == "coming" else None,
            "choices": [
                {
                    "key": one.key, "name": one.name, "model": one.model, "told": one.told, "best": one is best,
                    "here": one.model in here, "bring": self._to_bring(one, here, card), "warning": warning(card, one),
                    "fits": room >= self._room_for(one, here, card),
                }
                for one in CHOICES
            ] if state != "elsewhere" else [],
        }  # fmt: skip

    @staticmethod
    def _left(errand: Errand) -> int | None:
        """Seconds, once there's a speed to go by."""
        if errand.speed < 1000 or errand.total <= errand.done:
            return None
        return round((errand.total - errand.done) / errand.speed)

    async def _here(self) -> list[str]:
        try:
            names = await self._models.list_models()
        except AppError:
            return []
        return [*names, *(name.removesuffix(":latest") for name in names)]

    async def _state(self) -> State:
        if self._task is not None and not self._task.done():
            return "coming"
        if not self._ours_to_keep:
            return "elsewhere"
        if self._waking is not None and not self._waking.done():
            return "asleep"
        if self._failed:
            return "failed"
        try:
            names = await self._models.list_models()
        except AppError:
            return "none"
        return "ready" if self._models.chat_model in names else "missing"

    def _to_bring(self, choice: Choice, here: list[str], card: Card | None) -> int:
        size = 0 if choice.model in here else choice.size
        size += 0 if INDEX in here else INDEX_SIZE
        if self._wants_engine(here):
            size += sum(part.size for part in parts(card))
        return size

    def _room_for(self, choice: Choice, here: list[str], card: Card | None) -> int:
        size = self._to_bring(choice, here, card)
        if self._wants_engine(here):
            size += UNPACKED * sum(part.size for part in parts(card))
        return size

    def _wants_engine(self, here: list[str]) -> bool:
        if self._insists:
            return True
        return not self.engine.here and not here and not self._answering_elsewhere()

    def _answering_elsewhere(self) -> bool:
        """An Ollama that answers and has nothing in it yet is an engine all the same."""
        return self._models.reached and not self.engine.here

    # --- Bringing it -------------------------------------------------------------------------------------

    async def bring(self, key: str, *, own_engine: bool = False) -> None:
        """`own_engine`: also where there's an Ollama already, for whoever has trouble with theirs."""
        if key not in CHOICE:
            raise ValidationError("There's no such storyteller.")
        if self._task is not None and not self._task.done():
            raise ConflictError("It's on its way already.")
        if not self._ours_to_keep:
            raise ConflictError(
                "The game talks to another AI at the moment. Its settings.env says which."
            )
        here, card = await self._here(), await self.card()
        self._insists = own_engine and not self.engine.here
        if self._wants_engine(here) and not self._can_bring:
            raise ConflictError(
                "Bringing it works on Windows. Here, install Ollama from ollama.com, and start it."
            )
        choice = CHOICE[key]
        room, wanted = free_space(self.home), self._room_for(choice, here, card)
        if room < wanted:
            raise ConflictError(
                f"It needs {gigabytes(wanted)} of room on the disk while it's unpacked, and there are {gigabytes(room)}."
            )
        self._failed = self._note = ""
        self._errand = Errand(
            choice=key,
            step="begin",
            told="On its way",
            total=self._to_bring(choice, here, card),
            began=monotonic(),
        )
        self._task = asyncio.create_task(self._go(choice, here, card))

    async def halt(self) -> None:
        """What's here by now stays, and the next try goes on from there."""
        task = self._task
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await task
        self._failed = ""

    async def go_back(self) -> None:
        """To the player's own Ollama. The game's engine goes, and what both can use stays where it is."""
        if self._task is not None and not self._task.done():
            raise ConflictError("Something's on its way. Stop that first.")
        if not self.engine.here:
            raise ConflictError("The game has no engine of its own.")
        if engines.installed_elsewhere() is None:
            raise ConflictError("There's no Ollama on this PC to go back to.")
        await asyncio.to_thread(self.engine.stop)
        await asyncio.to_thread(shutil.rmtree, self.engine.folder, True)
        self._models.move_to(PRESETS["ollama"].url)
        self._failed = self._note = ""
        await self._wake_quietly()

    async def _go(self, choice: Choice, here: list[str], card: Card | None) -> None:
        desktop.activity.begin()  # with the window closed the game stays up until it's done
        try:
            if self._wants_engine(here):
                await self._bring_engine(card)
                self._insists = False
            if self.engine.here:
                self._say("wake", "Waking it")
                before = self._models.endpoint
                await self._wake()
                if before.base_url != OWN:
                    await self._models.let_go(before)
                here = await self._here()
            for model in (choice.model, INDEX):
                if model not in here:
                    await self._pull(model, optional=model == INDEX)
            self._use(choice.model)
            self._say("try", "Clearing its throat")
            await self._first_words()
        except asyncio.CancelledError:
            raise
        except (Lost, AppError) as problem:
            self._failed = problem.message if isinstance(problem, AppError) else str(problem)
        except Exception as problem:
            logger.exception("The storyteller didn't come")
            self._failed = f"Something went wrong on the way ({type(problem).__name__}). Try again: it goes on from where it was."
        finally:
            desktop.activity.end()
            with suppress(Exception):
                await self._models.model_catalog(refresh=True)

    def _say(self, step: str, told: str) -> None:
        self._errand.step, self._errand.told = step, told

    def _came(self, size: int, since: float, before: int) -> None:
        self._errand.done = min(self._errand.total, before + size)
        gone = monotonic() - since
        if gone > 2:
            self._errand.speed = size / gone

    def _web(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            verify=ssl.create_default_context(cafile=certifi.where()), follow_redirects=True, trust_env=True,
            timeout=httpx.Timeout(60, connect=20), headers={"User-Agent": "Tavernlight", "Accept-Encoding": "identity"},
            transport=self._transport, event_hooks={"request": [_only_from_github]},
        )  # fmt: skip

    async def _bring_engine(self, card: Card | None) -> None:
        coming = self.home / "coming"
        coming.mkdir(parents=True, exist_ok=True)
        async with self._web() as web:
            sums = await self._sums(web)
            files = []
            for part in parts(card):
                files.append(await self._download(web, part, coming, sums.get(part.name, "")))
        self._say("unpack", "Unpacking it")
        try:
            await asyncio.to_thread(engines.unpack, files, self.engine.folder, card)
        except OSError as problem:
            raise Lost(
                f"It couldn't be unpacked: {problem.strerror or problem}. Is there room on the disk?"
            ) from problem
        await asyncio.to_thread(shutil.rmtree, coming, True)

    async def _sums(self, web: httpx.AsyncClient) -> dict[str, str]:
        """What each file ought to add up to, from the people who made them."""
        try:
            reply = await web.get(SUMS)
            reply.raise_for_status()
        except httpx.HTTPError as problem:
            raise Lost(
                "GitHub, where the engine comes from, doesn't answer. Is the internet there?"
            ) from problem
        told = {}
        for line in reply.text.splitlines():
            value, _, name = line.strip().partition(" ")
            if len(value) == 64:
                told[name.strip().removeprefix("*").removeprefix("./")] = value.casefold()
        return told

    async def _download(
        self, web: httpx.AsyncClient, part: Part, folder: Path, wanted: str
    ) -> Path:
        if not wanted:
            raise Lost(f"Nobody says what {part.name} should add up to, so it stays where it is.")
        self._say("engine", "Bringing the engine")
        file, before = folder / part.name, self._errand.done
        tries = 0
        while True:
            have = file.stat().st_size if file.exists() else 0
            try:
                whole = await self._some(web, part, file, have, before)
            except httpx.HTTPError as problem:
                now = file.stat().st_size if file.exists() else 0
                tries = 1 if now > have else tries + 1
                if tries >= TRIES:
                    raise Lost(
                        "The connection keeps breaking off. Try again: it goes on from where it was."
                    ) from problem
                await asyncio.sleep(min(20, 2**tries))
                continue
            if whole:
                break
        if await asyncio.to_thread(_adds_up_to, file) != wanted:
            file.unlink(missing_ok=True)
            raise Lost("The engine arrived damaged, and has been thrown away. Try again.")
        self._errand.done = min(self._errand.total, before + part.size)
        return file

    async def _some(
        self, web: httpx.AsyncClient, part: Part, file: Path, have: int, before: int
    ) -> bool:
        """From where it broke off. True when there's no more to come."""
        since = monotonic()
        async with web.stream(
            "GET", part.url, headers={"Range": f"bytes={have}-"} if have else {}
        ) as reply:
            if reply.status_code == 416:  # it's all here
                return True
            reply.raise_for_status()
            if reply.status_code != 206:
                have = 0
            came = 0
            with open(file, "ab" if have else "wb") as out:
                async for chunk in reply.aiter_bytes():
                    out.write(chunk)
                    came += len(chunk)
                    self._came(came, since, before + have)
        return True

    async def _pull(self, model: str, *, optional: bool) -> None:
        self._say(
            "model",
            "Bringing the storyteller" if not optional else "Bringing what it looks things up with",
        )
        before = self._errand.done
        tries, most = 0, 0
        while True:
            since, first = monotonic(), None
            try:
                async for done in self._models.pull(model):
                    first = done if first is None else first
                    self._errand.done = min(self._errand.total, before + done)
                    if monotonic() - since > 2:
                        self._errand.speed = (done - first) / (monotonic() - since)
                    most = max(most, done)
                return
            except ModelUnavailableError as problem:
                now = self._errand.done - before
                tries = tries + 1 if now <= most else 1
                if tries >= TRIES:
                    if optional:
                        return  # the game plays without it
                    raise Lost(
                        f"The storyteller didn't get here: {problem.message} Try again: it goes on from where it was."
                    ) from problem
                await asyncio.sleep(min(20, 2**tries))

    async def _first_words(self) -> None:
        """It has to be read from the disk once in any case, and so the first scene doesn't wait for that."""
        try:
            words = await self._models.words_a_second()
        except AppError:
            return
        if words is not None:
            self._note = f"It writes about {round(words)} words a second."
            if words < SLOW:
                self._note += " That's slow. A smaller one would be quicker on this PC."


async def _only_from_github(request: httpx.Request) -> None:
    """Asked before every step, also when GitHub sends us on to where the file lies."""
    host = request.url.host
    if request.url.scheme != "https" or not any(
        host == one or host.endswith("." + one) for one in COMES_FROM
    ):
        raise Lost(f"The engine should come from GitHub, and not from {host}.")


def _adds_up_to(file: Path) -> str:
    with open(file, "rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()

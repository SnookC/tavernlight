"""The stage: the whole game once more, with a save file of its own that's thrown away afterwards. What's played
here goes the same ways as what's played on the screen, and can't touch it."""

from __future__ import annotations

from contextlib import AsyncExitStack
from dataclasses import dataclass
import json
from pathlib import Path
import random
import shutil
from typing import Any, Self
from uuid import uuid4

from fastapi import FastAPI
import httpx2 as httpx

from dndllm26.core.errors import ModelResponseError
from dndllm26.core.settings import Settings
from dndllm26.llm.client import ModelService
from dndllm26.rehearsal.lessons import LessonBook
from dndllm26.rehearsal.notebook import Notebook
from dndllm26.game.stories.open_stories import OPEN, open_story

PLACES = (
    ("A harbor town where the ships come back with the wrong crews.", "salty and a little sad"),
    ("A village in a valley that isn't on any map, in the week before the harvest feast.", "quiet, with something wrong under it"),
    ("A mountain pass with one inn, snowed in, and eleven guests.", "tense, with good food"),
    ("A city of bridges where every bridge belongs to another guild.", "busy and funny"),
    ("A forest road between two towns that don't talk to each other.", "dangerous, with kind people in it"),
    ("An old mine that was closed for a reason, and the town that lives from it.", "grim"),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Began:
    campaign: int
    story: str
    title: str = ""


class Stage:
    def __init__(
        self, home: Path, settings: Settings, models: ModelService, book: LessonBook
    ) -> None:
        self.home = home
        self.notebook = Notebook()
        self._models, self._book = models, book
        self._settings = settings.model_copy(
            update={
                "database_url": f"sqlite:///{(home / 'stage.db').as_posix()}", "upload_dir": home / "uploads",
                "lore_index_dir": home / "lore", "vault_dir": None, "frontend_dist": home / "nothing",
            }
        )  # fmt: skip
        self._open = AsyncExitStack()
        self._app: FastAPI | None = None
        self._web: httpx.AsyncClient | None = None

    async def __aenter__(self) -> Self:
        from dndllm26.main import create_app

        self.home.mkdir(parents=True, exist_ok=True)
        self._app = create_app(self._settings, stage=(self._models, self._book, self.notebook))
        await self._open.enter_async_context(self._app.router.lifespan_context(self._app))
        self._web = await self._open.enter_async_context(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self._app, raise_app_exceptions=False),
                base_url=f"http://127.0.0.1:{self._settings.api_port}/api", timeout=900,
            )
        )  # fmt: skip
        return self

    async def __aexit__(self, *_problem: object) -> None:
        await self._open.aclose()
        shutil.rmtree(self.home, ignore_errors=True)

    # --- Going there and back ---------------------------------------------------------------------------

    async def _ask(self, method: str, path: str, body: Any = None) -> Any:
        assert self._web is not None
        reply = await self._web.request(method, path, json=body, headers={"Idempotency-Key": uuid4().hex})  # fmt: skip
        if reply.status_code >= 400:
            raise ModelResponseError(f"The stage said no to {path}: {reply.text[:300]}")
        return reply.json()

    async def post(self, path: str, body: dict[str, Any]) -> tuple[int, str]:
        """One move, and everything that came back, whatever it was."""
        assert self._web is not None
        reply = await self._web.post(path, json=body, headers={"Idempotency-Key": uuid4().hex})
        return reply.status_code, reply.text

    async def look(self, campaign: int) -> dict[str, Any]:
        return await self._ask("GET", f"/campaigns/{campaign}")

    async def does(self, campaign: int, button: str, body: dict[str, Any]) -> bool:
        """A button pressed on the screen. The game may say no to it, and then the evening goes on without."""
        code, _text = await self.post(f"/campaigns/{campaign}/{button}", body)
        return code < 400

    async def begin(
        self, name: str, folk: str, klass: str, chance: random.Random, level: int = 1
    ) -> Began:
        """A new hero in one of the ready-made adventures, or somewhere else, half the time each."""
        hero = await self._ask("POST", "/heroes", {"name": name, "ancestry": folk, "character_class": klass})  # fmt: skip
        story, body = "a story of its own", {}
        if chance.random() < 0.5:
            shelf = [
                one for one in await self._ask("GET", "/stories") if one.get("level", 1) == level
            ]
            if shelf:
                one = chance.choice(shelf)
                story, body = str(one["title"]), {"adventure_story": one["number"], "title": one["title"]}  # fmt: skip
        if not body:
            setting, tone = chance.choice([*PLACES, *((one.setting, "") for one in OPEN)])
            title = (
                setting.split(" where ")[0]
                .split(" in the week")[0]
                .split(", ")[0]
                .removesuffix(".")
            )
            if own := open_story(setting):
                title = own.title
            body = {"title": title, "setting": setting, "tone": tone or "as the story asks for it"}
        made = await self._ask(
            "POST", "/campaigns", {"protagonist_id": hero["id"], "start_level": level, **body}
        )
        await self.post(f"/campaigns/{made['id']}/opening/stream", {})
        return Began(made["id"], story, str(made.get("title") or story))

    # --- What a player would see -------------------------------------------------------------------------

    @staticmethod
    def choices(detail: dict[str, Any]) -> list[str]:
        return [str(one) for one in detail.get("choices") or []]

    @staticmethod
    def place(detail: dict[str, Any]) -> str:
        return str((detail.get("world_state") or {}).get("current_location") or "")

    @staticmethod
    def fighting(detail: dict[str, Any]) -> bool:
        return (detail.get("encounter") or {}).get("status") == "active"

    @staticmethod
    def last_scene(detail: dict[str, Any]) -> str:
        told = [turn["content"] for turn in detail.get("turns") or [] if turn["speaker"] == "DM"]
        return told[-1] if told else ""

    def last_words(self, detail: dict[str, Any], turns: int = 4) -> str:
        """The last few lines, for the report."""
        told = [f"{turn['speaker']}: {turn['content'].strip()}" for turn in (detail.get("turns") or [])[-turns:]]  # fmt: skip
        return "\n".join([*told, f"Place: {self.place(detail)}", f"Suggested: {json.dumps(self.choices(detail), ensure_ascii=False)}"])  # fmt: skip

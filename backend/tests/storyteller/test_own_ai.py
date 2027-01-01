"""The game brings its own AI where there's none, and leaves a player's own alone."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
from pathlib import Path
import zipfile

import httpx2 as httpx
import pytest

from dndllm26.core.errors import ConflictError
from dndllm26.core.settings import Settings
from dndllm26.llm.client import ModelService
from dndllm26.storyteller import engine as engines
from dndllm26.storyteller.choices import CHOICES, suits, warning
from dndllm26.storyteller.pc import GIB, Card
from dndllm26.storyteller.service import Storyteller

RADEON = Card("AMD Radeon RX 9060 XT", 16 * GIB)
GEFORCE = Card("NVIDIA GeForce RTX 3060 Ti", 8 * GIB)


def box(**files: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as made:
        for name, text in files.items():
            made.writestr(name.replace("__", "/"), text)
    return out.getvalue()


class World:
    """GitHub, and an Ollama that comes alive when it's started."""

    def __init__(self, *, awake: bool = False, models: tuple[str, ...] = ()) -> None:
        self.awake, self.models, self.asked = awake, list(models), []
        self.boxes = {
            engines.MAIN.name: box(
                **{engines.NAME: "engine", "lib__ollama__cuda_v13__big.dll": "x" * 90}
            ),
            engines.FOR_AMD.name: box(**{"lib__ollama__rocm__amd.dll": "y"}),
        }
        self.break_off = 0  # how often a download breaks off in the middle
        self.on_the_card: set[tuple[int, str]] = set()  # which engine has which model there
        self.sums = {name: hashlib.sha256(data).hexdigest() for name, data in self.boxes.items()}

    def github(self, request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        since = request.headers.get("range", "")
        self.asked.append((name, since))
        if name == "sha256sum.txt":
            return httpx.Response(200, text="".join(f"{s}  ./{n}\n" for n, s in self.sums.items()))
        data = self.boxes[name]
        start = int(since.removeprefix("bytes=").rstrip("-")) if since else 0
        if start >= len(data):
            return httpx.Response(416)
        if self.break_off:
            self.break_off -= 1

            async def half():
                yield data[start : start + 20]
                raise httpx.ReadError("gone")

            return httpx.Response(206 if since else 200, content=half())
        return httpx.Response(206 if since else 200, content=data[start:])

    def ollama(self, request: httpx.Request) -> httpx.Response:
        if not self.awake:
            raise httpx.ConnectError("nobody")
        path = request.url.path
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"model": name} for name in self.models]})
        port = request.url.port or 0
        if path == "/api/ps":
            held = [name for where, name in self.on_the_card if where == port]
            return httpx.Response(200, json={"models": [{"model": name} for name in held]})
        body = json.loads(request.content)
        if path == "/api/generate" and body.get("keep_alive") == 0:
            self.on_the_card.discard((port, body["model"]))
            return httpx.Response(200, json={"done": True, "done_reason": "unload"})
        if path == "/api/chat":
            self.on_the_card.add((port, body["model"]))
        if path == "/api/pull":
            self.models.append(body["model"] if ":" in body["model"] else body["model"] + ":latest")
            lines = [
                {"status": "pulling", "digest": "a", "total": 9, "completed": n} for n in (3, 9)
            ]
            lines.append({"status": "success"})
            return httpx.Response(200, text="\n".join(json.dumps(line) for line in lines))
        return httpx.Response(200, json={"message": {"content": "Hi."}, "done": True, "eval_count": 40, "eval_duration": 1_000_000_000})  # fmt: skip


def made(world: World, home: Path, card: Card | None, monkeypatch, **more) -> tuple[Storyteller, list[str]]:  # fmt: skip
    used: list[str] = []
    models = ModelService(
        Settings(
            _env_file=None, ollama_chat_model="qwen2.5:14b", ollama_utility_model="qwen2.5:14b"
        ),
        transport=httpx.MockTransport(world.ollama),
    )

    def use(model: str) -> None:
        used.append(model)
        models.configure_models(
            chat_model=model, utility_model=model, embed_model="nomic-embed-text"
        )

    def start(self, program=None, *, url=engines.OWN) -> None:
        world.awake = True

    monkeypatch.setattr(engines.Engine, "start", start)
    monkeypatch.setattr(engines.Engine, "running", property(lambda self: world.awake))
    monkeypatch.setattr(engines, "installed_elsewhere", lambda: None)
    teller = Storyteller(
        home, models, use, transport=httpx.MockTransport(world.github),
        look=lambda: card, can_bring=True, **more,
    )  # fmt: skip
    return teller, used


async def done(teller: Storyteller) -> dict:
    assert teller._task is not None
    await asyncio.wait_for(asyncio.shield(teller._task), 20)
    return await teller.view()


@pytest.mark.parametrize(
    ("card", "key"),
    [(RADEON, "big"), (Card("RTX 4070", 12 * GIB), "big"), (GEFORCE, "middle"), (Card("GTX 1650", 4 * GIB), "small"), (None, "small")],
)  # fmt: skip
def test_the_biggest_that_fits(card, key) -> None:
    assert suits(card).key == key


def test_it_says_what_to_expect_when_it_doesnt_fit() -> None:
    assert warning(RADEON, CHOICES[0]) == ""
    assert "processor" in warning(GEFORCE, CHOICES[0])
    assert "minutes" in warning(None, CHOICES[2])


def test_it_brings_the_engine_and_the_model(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World()
        teller, used = made(world, tmp_path, RADEON, monkeypatch)
        first = await teller.view()
        assert first["state"] == "none" and first["card"] == {"name": RADEON.name, "gigabytes": 16}
        best = next(one for one in first["choices"] if one["best"])
        assert best["key"] == "big" and best["bring"] > 10_000_000_000
        await teller.bring("big")
        after = await done(teller)
        assert after["state"] == "ready" and after["own"] and used == ["qwen2.5:14b"]
        assert "30 words a second" in after["note"]
        assert teller._models.endpoint.base_url == engines.OWN
        assert (tmp_path / "engine" / engines.NAME).read_text() == "engine"
        assert (tmp_path / "engine/lib/ollama/rocm/amd.dll").exists(), "what an AMD card wants"
        assert not (tmp_path / "engine/lib/ollama/cuda_v13").exists(), "and not what it can't use"
        assert not (tmp_path / "coming").exists()
        assert world.models == ["qwen2.5:14b", "nomic-embed-text:latest"]

    asyncio.run(run())


def test_a_broken_line_goes_on_from_where_it_was(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World()
        world.break_off = 2
        teller, _used = made(world, tmp_path, GEFORCE, monkeypatch)
        monkeypatch.setattr("dndllm26.storyteller.service.asyncio.sleep", _no_wait)
        await teller.bring("middle")
        assert (await done(teller))["state"] == "ready"
        assert [since for name, since in world.asked if name == engines.MAIN.name] == ["", "bytes=20-", "bytes=40-"]  # fmt: skip
        assert engines.FOR_AMD.name not in [name for name, _since in world.asked]

    asyncio.run(run())


async def _no_wait(_seconds: float) -> None:
    return None


def test_a_damaged_engine_is_thrown_away(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World()
        world.sums[engines.MAIN.name] = "0" * 64
        teller, used = made(world, tmp_path, GEFORCE, monkeypatch)
        await teller.bring("middle")
        after = await done(teller)
        assert after["state"] == "failed" and "damaged" in after["failed"] and not used
        assert not (tmp_path / "engine").exists() and not list((tmp_path / "coming").iterdir())

    asyncio.run(run())


def test_it_comes_from_github_and_nowhere_else(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World()
        teller, _used = made(world, tmp_path, GEFORCE, monkeypatch)

        def elsewhere(request: httpx.Request) -> httpx.Response:
            if request.url.host == "github.com" and request.url.path.endswith(".zip"):
                return httpx.Response(302, headers={"location": "https://evil.example/engine.zip"})
            return world.github(request)

        teller._transport = httpx.MockTransport(elsewhere)
        await teller.bring("middle")
        assert "not from evil.example" in (await done(teller))["failed"]

    asyncio.run(run())


def test_a_players_own_ollama_only_lacks_the_model(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World(awake=True)
        teller, used = made(world, tmp_path, GEFORCE, monkeypatch)
        before = await teller.view()
        assert before["state"] == "missing"
        assert max(one["bring"] for one in before["choices"]) < 10_000_000_000, "no second engine"
        await teller.bring("middle")
        after = await done(teller)
        assert after["state"] == "ready" and not after["own"] and used == ["qwen2.5:7b"]
        assert not world.asked and teller._models.endpoint.base_url.endswith(":11434")

    asyncio.run(run())


def test_it_wakes_with_the_game_and_keeps_its_index(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World(models=("qwen2.5:14b",))
        teller, _used = made(world, tmp_path, RADEON, monkeypatch)
        before = teller._models.embedding_identity
        (tmp_path / "engine").mkdir()
        (tmp_path / "engine" / engines.NAME).write_text("engine")
        await teller.start()
        await asyncio.wait_for(teller._waking, 10)
        assert (await teller.view())["state"] == "ready"
        assert teller._models.embedding_identity == before, "nothing has to be read again"
        await teller.stop()

    asyncio.run(run())


def test_another_ai_is_left_alone(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        models = ModelService(
            Settings(_env_file=None, llm_provider="lmstudio", llm_chat_model="mine", llm_embed_provider="disabled"),
            transport=httpx.MockTransport(World().ollama),
        )  # fmt: skip
        teller = Storyteller(tmp_path, models, lambda model: None, look=lambda: None)
        await teller.start()
        assert teller._waking is None and (await teller.view())["state"] == "elsewhere"
        with pytest.raises(ConflictError, match="another AI"):
            await teller.bring("big")

    asyncio.run(run())


def test_a_full_disk_is_said_before_and_not_after(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        teller, _used = made(World(), tmp_path, RADEON, monkeypatch)
        monkeypatch.setattr("dndllm26.storyteller.service.free_space", lambda where: 5_000_000_000)
        assert not any(one["fits"] for one in (await teller.view())["choices"])
        with pytest.raises(ConflictError, match="of room on the disk"):
            await teller.bring("big")

    asyncio.run(run())


def test_a_box_cant_reach_outside_its_folder(tmp_path) -> None:
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as made_:
        made_.writestr("../outside.txt", "x")
    with pytest.raises(ValueError, match="unsafe"):
        engines.unpack([bad], tmp_path / "engine", None)
    assert not (tmp_path / "outside.txt").exists() and not (tmp_path / "engine").exists()


def test_an_engine_of_its_own_beside_the_players(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World(awake=True, models=("qwen2.5:14b", "nomic-embed-text:latest"))
        teller, used = made(world, tmp_path, GEFORCE, monkeypatch)
        monkeypatch.setattr(engines, "installed_elsewhere", lambda: tmp_path / "theirs.exe")
        assert (await teller.view())["state"] == "ready"
        # It has just told a scene, and keeps the model for ten minutes. So does somebody else's program.
        world.on_the_card = {(11434, "qwen2.5:14b"), (11434, "somebody-elses:7b")}
        await teller.bring("big", own_engine=True)
        after = await done(teller)
        assert (11434, "qwen2.5:14b") not in world.on_the_card, "two of them don't fit on a card"
        assert (11434, "somebody-elses:7b") in world.on_the_card, "that one isn't ours"
        assert (
            after["state"] == "ready"
            and after["own"]
            and after["theirs"]
            and used == ["qwen2.5:14b"]
        )
        assert teller._models.endpoint.base_url == engines.OWN
        await teller.go_back()
        back = await teller.view()
        assert back["state"] == "ready" and not back["own"] and not teller.engine.here
        assert teller._models.endpoint.base_url.endswith(":11434")
        with pytest.raises(ConflictError, match="no engine"):
            await teller.go_back()

    asyncio.run(run())


def test_nobody_brings_nine_gigabytes_twice(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "theirs"))
    engine = engines.Engine(tmp_path / "home")
    assert engine.models == tmp_path / "home" / "models"
    (tmp_path / "theirs" / "manifests").mkdir(parents=True)
    assert engine.models == tmp_path / "theirs"


def test_an_engine_that_wont_let_go_is_no_reason_to_stop(tmp_path, monkeypatch) -> None:
    async def run() -> None:
        world = World(awake=True, models=("qwen2.5:14b", "nomic-embed-text:latest"))
        world.on_the_card = {(11434, "qwen2.5:14b")}
        real = world.ollama

        def stubborn(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/generate":
                return httpx.Response(500, json={"error": "no"})
            return real(request)

        monkeypatch.setattr(world, "ollama", stubborn)
        teller, _used = made(world, tmp_path, GEFORCE, monkeypatch)
        await teller.bring("big", own_engine=True)
        assert (await done(teller))["state"] == "ready"

    asyncio.run(run())

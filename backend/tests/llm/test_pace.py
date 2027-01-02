"""The game knows how quickly the storyteller can write, and notices when something else is in its way."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx2 as httpx

from dndllm26.core.settings import Settings
from dndllm26.llm import client
from dndllm26.llm.client import ModelService
from dndllm26.llm.pace import Pace


def heard(pace: Pace, speed: float, times: int = 3, tokens: int = 200) -> None:
    for _ in range(times):
        pace.heard("m", {"eval_count": tokens, "eval_duration": int(tokens / speed * 1e9)})


def test_slow_is_slower_than_it_has_been(tmp_path) -> None:
    pace = Pace(tmp_path / "pace.json")
    heard(pace, 12)
    assert not pace.slow("m"), "nothing better is known"
    heard(pace, 40)
    assert pace.steady("m") and not pace.slow("m")
    heard(pace, 30)
    assert not pace.slow("m"), "a bit slower isn't slow"
    heard(pace, 15)
    assert pace.slow("m") and not pace.steady("m")
    assert pace.words("m") == 30
    assert Pace(tmp_path / "pace.json").best == {"m": 40.0}, "it's known the next time as well"


def test_one_slow_answer_says_nothing() -> None:
    pace = Pace()
    heard(pace, 40)
    heard(pace, 5, times=1)
    assert not pace.slow("m")
    heard(pace, 5, times=5, tokens=10)
    assert not pace.slow("m"), "and short ones don't count at all"


def test_what_it_never_reaches_any_more_is_forgotten_in_time() -> None:
    """Another graphics card, or a model that got more room and doesn't fit on it any more."""
    pace = Pace()
    heard(pace, 40)
    rounds = 0
    while True:
        heard(pace, 20)
        if not pace.slow("m"):
            break
        pace.forget("m")
        assert not pace.slow("m"), "it's measured afresh"
        rounds += 1
    assert 3 <= rounds <= 10


def test_a_broken_file_is_no_file(tmp_path) -> None:
    for told in ("{", "[1]", '{"m": "quick"}', "null"):
        (tmp_path / "pace.json").write_text(told)
        assert Pace(tmp_path / "pace.json").best == {}


class Ollama:
    def __init__(self) -> None:
        self.speed, self.loaded, self.let_go = 40.0, True, 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"model": "m"}] if self.loaded else []})
        if request.url.path == "/api/generate":
            assert json.loads(request.content) == {"model": "m", "keep_alive": 0}
            self.loaded, self.let_go = False, self.let_go + 1
            return httpx.Response(200, json={"done": True})
        last = {"message": {"content": "The ferry goes."}, "done": True, "model": "m", "eval_count": 200, "eval_duration": int(200 / self.speed * 1e9)}  # fmt: skip
        return httpx.Response(200, text=json.dumps(last) + "\n")


def _service(tmp_path: Path, ollama: Ollama) -> ModelService:
    settings = Settings(_env_file=None, ollama_chat_model="m", ollama_utility_model="m")
    return ModelService(settings, transport=httpx.MockTransport(ollama), remember=tmp_path / "window.json")  # fmt: skip


async def _scenes(models: ModelService, many: int) -> None:
    for _ in range(many):
        async for _ in models.stream_dm("s", "p", narration_style="balanced"):
            pass


def test_a_storyteller_that_has_become_slow_is_loaded_anew(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(client, "QUIET", 0.05)

    async def run() -> None:
        ollama = Ollama()
        models = _service(tmp_path, ollama)
        await _scenes(models, 3)
        ollama.speed = 12
        await _scenes(models, 3)
        told = models.runtime_status()["narrator"]["detail"]
        assert told == (
            "Writes about 9 words a second. It can do about 30 words a second, so another program is probably using the "
            "graphics card"
        )
        assert ollama.let_go == 0, "not while somebody may be waiting for the next scene"
        await asyncio.sleep(0.4)
        assert ollama.let_go == 1
        assert "graphics card" not in (models.runtime_status()["narrator"]["detail"] or "")
        await _scenes(models, 4)
        await asyncio.sleep(0.4)
        assert ollama.let_go == 1, "once is enough for a while"
        await models.close()

    asyncio.run(run())

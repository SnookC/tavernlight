from __future__ import annotations

import asyncio
import json

import httpx2 as httpx
import pytest
from pydantic import BaseModel

from dndllm26.core.errors import ModelResponseError, ModelUnavailableError
from dndllm26.core.settings import Settings
from dndllm26.llm.client import ModelService


def stream_response(*events):
    wire = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=wire)


@pytest.mark.parametrize(
    ("preset", "route", "stream", "auth"),
    [
        ("ollama", "/api/chat", '{"message":{"content":"You arrive."},"done":true}\n', None),
        ("openai", "/v1/chat/completions", None, "authorization"),
        ("lmstudio", "/v1/chat/completions", None, None),
        ("gemini", "/v1beta/openai/chat/completions", None, "authorization"),
        ("anthropic", "/v1/messages", None, "x-api-key"),
    ],
)
def test_streaming_protocols(preset, route, stream, auth) -> None:
    def endpoint(request):
        assert request.url.path == route
        assert json.loads(request.content)["stream"] is True
        if auth:
            assert request.headers[auth].endswith("example-key")
        if preset == "ollama":
            assert json.loads(request.content)["think"] is False
            return httpx.Response(200, text=stream)
        if preset == "anthropic":
            assert request.headers["anthropic-version"] == "2023-06-01"
            return stream_response(
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": "You arrive."},
                },
                {"type": "message_stop"},
            )
        return stream_response(
            {"choices": [{"delta": {"content": "You arrive."}, "finish_reason": None}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        )

    async def run():
        service = ModelService(
            Settings(
                llm_provider=preset,
                llm_chat_model="test-model",
                llm_allow_remote=True,
                llm_api_key="example-key" if auth else "",
            ),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            assert [text async for text in service.stream_dm("system", "prompt")] == ["You arrive."]
            assert service.runtime_status()["narrator"]["status"] == "healthy"
        finally:
            await service.close()

    asyncio.run(run())


def test_utility_validates_schema_locally_and_embeddings_restore_order():
    class Decision(BaseModel):
        location: str

    def endpoint(request):
        payload = json.loads(request.content)
        if request.url.path.endswith("/embeddings"):
            assert payload["input"] == ["one", "two"]
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 1, "embedding": [0.0, 1.0]},
                        {"index": 0, "embedding": [1.0, 0.0]},
                    ]
                },
            )
        assert "JSON object matching" in payload["messages"][0]["content"]
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"location":"The camp"}'}}]}
        )

    async def run():
        service = ModelService(
            Settings(
                llm_provider="lmstudio",
                llm_chat_model="story",
                llm_embed_provider="same",
                llm_embed_model="vectors",
            ),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            assert (
                await service.chat_structured("system", "prompt", Decision)
            ).location == "The camp"
            assert await service.embed_batch(["one", "two"]) == [[1, 0], [0, 1]]
        finally:
            await service.close()

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["truncated", "redirect"])
def test_truncated_output_and_redirect_cannot_commit_or_forward_key(failure):
    hits = []

    def endpoint(request):
        hits.append(str(request.url))
        if failure == "redirect":
            return httpx.Response(307, headers={"location": "https://example.invalid/"})
        return stream_response({"choices": [{"delta": {"content": "Unfinished"}}]})

    async def run():
        service = ModelService(
            Settings(
                llm_provider="openai",
                llm_api_key="example-key",
                llm_allow_remote=True,
                llm_chat_model="story",
            ),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            with pytest.raises(
                (ModelResponseError, ModelUnavailableError), match="ended early|HTTP 307"
            ):
                _ = [text async for text in service.stream_dm("system", "prompt")]
        finally:
            await service.close()

    asyncio.run(run())
    assert hits == ["https://api.openai.com/v1/chat/completions"]


def test_ollama_requests_set_a_context_window_big_enough_for_the_gm_prompt():
    """Real GM prompts reach ~4,000 tokens; Ollama's 4,096 default would silently drop the
    instructions at the start. Every chat call sets the same window so the model never reloads."""
    seen: list[dict] = []

    def endpoint(request):
        payload = json.loads(request.content)
        seen.append(payload)
        if payload.get("stream"):
            body = json.dumps({"message": {"content": "The gate creaks."}, "done": True}) + "\n"
            return httpx.Response(200, content=body.encode())
        return httpx.Response(200, json={"message": {"content": "ok"}, "done": True})

    async def run():
        service = ModelService(
            Settings(
                llm_provider="ollama", ollama_chat_model="story", ollama_utility_model="helper"
            ),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            async for _ in service.stream_dm("system", "prompt"):
                pass
            await service.chat_text("system", "prompt")
        finally:
            await service.close()

    asyncio.run(run())
    assert [payload["options"]["num_ctx"] for payload in seen] == [8192, 8192]


def test_a_near_miss_structured_reply_is_mended() -> None:
    from dndllm26.game.schemas import RollDecisionOutput

    reply = {
        "requires_roll": True,
        "ability": "Dexterity",
        "skill": "Saving Throw",
        "dc": 40,
        "reason": "Falling rocks",
        "encounter_enemies": ["space_whale"],
        "mood": "grim",
    }

    def endpoint(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(reply)}}]})

    async def run():
        service = ModelService(
            Settings(llm_provider="lmstudio", llm_chat_model="story"),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            decision = await service.chat_structured("system", "prompt", RollDecisionOutput)
            assert decision.dc == 25 and decision.encounter_enemies == []
        finally:
            await service.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    ("size", "vram", "expected"),
    [
        (9_000_000_000, 9_000_000_000, 100),
        (9_000_000_000, 0, 0),
        (9_000_000_000, 4_500_000_000, 50),
    ],
)
def test_it_reports_how_much_of_the_model_sits_on_the_graphics_card(size, vram, expected) -> None:
    """A model Ollama runs on the processor is many times slower: say so."""

    def endpoint(request):
        assert request.url.path == "/api/ps"
        return httpx.Response(
            200,
            json={
                "models": [
                    {"model": "qwen2.5:14b", "name": "qwen2.5:14b", "size": size, "size_vram": vram}
                ]
            },
        )

    async def run():
        service = ModelService(
            Settings(ollama_chat_model="qwen2.5:14b"), transport=httpx.MockTransport(endpoint)
        )
        try:
            assert await service.gpu_share() == {"qwen2.5:14b": expected}
        finally:
            await service.close()

    asyncio.run(run())


def test_no_answer_about_the_card_is_no_problem() -> None:
    def endpoint(request):
        return httpx.Response(404)

    async def run():
        service = ModelService(Settings(), transport=httpx.MockTransport(endpoint))
        try:
            assert await service.gpu_share() == {}
        finally:
            await service.close()

    asyncio.run(run())


def test_the_status_panel_learns_how_fast_the_narrator_writes() -> None:
    """Ollama's last line says how many tokens it wrote and how long that took."""
    wire = (
        '{"message":{"content":"You arrive."},"done":false}\n'
        '{"message":{"content":""},"done":true,"eval_count":200,"eval_duration":10000000000,'
        '"load_duration":6000000000}\n'
    )

    def endpoint(request):
        return httpx.Response(200, text=wire)

    async def run():
        service = ModelService(
            Settings(ollama_chat_model="qwen2.5:14b"), transport=httpx.MockTransport(endpoint)
        )
        try:
            assert [t async for t in service.stream_dm("system", "prompt")] == ["You arrive."]
            detail = service.runtime_status()["narrator"]["detail"] or ""
            assert "15 words a second" in detail  # 20 tokens a second, about 0.75 words each
            assert "6 seconds to load" in detail
        finally:
            await service.close()

    asyncio.run(run())


def test_a_scene_stops_before_another_alphabet() -> None:
    def endpoint(request):
        body = json.loads(request.content)
        if not body.get("stream"):
            reply = {
                "location": "harbor 码头",
                "people": ["Tam Weir", "莉娜"],
                "note": "He nods. 忙碌地",
            }
            return httpx.Response(
                200, json={"message": {"content": json.dumps(reply)}, "done": True}
            )
        told = ("Tam Weir nods. ", "As the bargemen", "忙碌地搬运盐，", "you wait.")
        lines = [json.dumps({"message": {"content": one}, "done": False}) for one in told]
        lines.append(json.dumps({"message": {"content": ""}, "done": True}))
        return httpx.Response(200, text="\n".join(lines) + "\n")

    class Place(BaseModel):
        location: str
        people: list[str]
        note: str

    async def run():
        service = ModelService(
            Settings(
                llm_provider="ollama", ollama_chat_model="story", ollama_utility_model="helper"
            ),
            transport=httpx.MockTransport(endpoint),
        )
        try:
            told = "".join([one async for one in service.stream_dm("system", "I load the barges.")])
            assert told == "Tam Weir nods. As the bargemen"
            own = "".join([one async for one in service.stream_dm("system", "我把盐装上船。")])
            assert own.endswith("you wait.")
            found = await service.chat_structured("system", "prompt", Place)
            assert found.people == ["Tam Weir"] and found.note == "He nods."
        finally:
            await service.close()

    asyncio.run(run())


def test_whole_sentences_before_the_slip() -> None:
    from dndllm26.llm.script import before_the_slip

    told = 'Tam nods. "We\'ll have your barges ready," he promises. As the bargemen忙碌地 carry. “你在”'
    assert before_the_slip(told) == 'Tam nods. "We\'ll have your barges ready," he promises.'
    assert (
        before_the_slip("“Good. 你") == "" and before_the_slip("Crème brûlée, 5 gp… “fine”") != ""
    )

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Collection, Sequence
from contextlib import AsyncExitStack, aclosing, asynccontextmanager
from dataclasses import replace
from datetime import datetime, timezone
import json
import logging
import math
from pathlib import Path
import ssl
from time import monotonic
from typing import Any, TypeVar

import certifi
import httpx2 as httpx
from pydantic import BaseModel, ValidationError

from dndllm26.core.errors import AppError, ModelResponseError, ModelUnavailableError
from dndllm26.core.settings import Settings
from dndllm26.llm.script import clean_reply, slip
from dndllm26.llm.providers import PRESETS, Endpoint, configuration, model_id
from dndllm26.llm.repair import lenient_validate
from dndllm26.llm.pace import Pace
from dndllm26.llm.window import Window

logger = logging.getLogger(__name__)

StructuredModel = TypeVar("StructuredModel", bound=BaseModel)
_ROLES = ("narrator", "utility", "embeddings")
_PROFILES = {"focused": (0.65, 320), "balanced": (0.75, 460), "cinematic": (0.85, 620),
             "beat": (0.7, 130)}  # one exchange of a fight  # fmt: skip
# Laid out over many lines, the same answer takes a local model almost twice as long to write.
ONE_LINE = "Write the JSON on one line, with no line breaks or indentation."
_MAX_REPLY_BYTES = 16 * 1024 * 1024
_MAX_STREAM_LINE = 256 * 1024


def _object(raw: bytes | str) -> dict[str, Any]:
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise ModelResponseError("The endpoint returned invalid JSON.") from exc
    if not isinstance(value, dict):
        raise ModelResponseError("The endpoint returned an unexpected response.")
    if "error" in value or value.get("type") == "error":
        raise ModelUnavailableError("The endpoint rejected the model request.")
    return value


async def _records(response: httpx.Response, *, sse: bool) -> AsyncIterator[str]:
    buffer = bytearray()
    data_lines: list[bytes] = []
    frame_size = 0
    total = 0
    async for chunk in response.aiter_bytes():
        total += len(chunk)
        if total > _MAX_REPLY_BYTES:
            raise ModelResponseError("The model stream exceeded its size limit.")
        buffer.extend(chunk)
        offset = 0
        while (end := buffer.find(b"\n", offset)) >= 0:
            if end - offset > _MAX_STREAM_LINE:
                raise ModelResponseError("The model stream contained an oversized record.")
            line = bytes(buffer[offset:end]).rstrip(b"\r")
            offset = end + 1
            if not sse:
                if line.strip():
                    yield line.decode("utf-8")
                continue
            if not line and data_lines:
                yield b"\n".join(data_lines).decode("utf-8")
                data_lines.clear()
                frame_size = 0
            elif line.startswith(b"data:"):
                frame_size += len(line)
                if frame_size > _MAX_STREAM_LINE:
                    raise ModelResponseError("The model stream contained an oversized event.")
                data_lines.append(line[5:].removeprefix(b" "))
        del buffer[:offset]
        if len(buffer) > _MAX_STREAM_LINE:
            raise ModelResponseError("The model stream contained an oversized record.")
    if not sse and buffer.strip():
        yield buffer.decode("utf-8")


def _assistant_text(protocol: str, data: dict[str, Any], *, stream: bool) -> str:
    if protocol == "ollama":
        content = (data.get("message") or {}).get("content")
    elif protocol == "anthropic":
        if stream:
            delta = data.get("delta") or {}
            content = delta.get("text") if delta.get("type") == "text_delta" else None
        else:
            content = "".join(
                str(block.get("text") or "")
                for block in data.get("content", [])
                if block.get("type") == "text"
            )
    else:
        choices = data.get("choices") or []
        message = choices[0].get("delta" if stream else "message") if choices else None
        content = (message or {}).get("content")
    return content if isinstance(content, str) else ""


ONLY_WHEN_TRUE = "x-only-when-true"  # {switch: fields that only matter when it is true}


def strict_schema(schema: dict[str, Any], leave_out: Collection[str] = ()) -> dict[str, Any]:
    """The same shape with every field required. A model held to a schema may skip whatever isn't
    required, and small ones do: they'd name the new place and never say that anybody moved."""
    only_when_true: dict[str, Any] = schema.get(ONLY_WHEN_TRUE) or {}
    properties = {
        name: {
            key: value
            for key, value in shape.items()
            if key not in {"title", "default"} and value is not None
        }
        for name, shape in schema.get("properties", {}).items()
        if name not in leave_out
    }
    schema = {key: value for key, value in schema.items() if key != ONLY_WHEN_TRUE}
    whole = {**schema, "properties": properties, "required": list(properties)}
    switch, details = next(iter(only_when_true.items()), ("", ()))
    if switch not in properties:
        return whole
    # Two shapes: with the switch on, everything; with it off, nobody waits for the details.
    short = {name: shape for name, shape in properties.items() if name not in details}

    def told(shapes: dict[str, Any], on: bool) -> dict[str, Any]:
        shapes = {**shapes, switch: {**shapes[switch], "enum": [on]}}
        return {"type": "object", "additionalProperties": False, "properties": shapes,
                "required": list(shapes)}  # fmt: skip

    rest = {key: value for key, value in schema.items() if key in {"$defs", "title"}}
    return {**rest, "anyOf": [told(short, False), told(properties, True)]}


def _chat_request(
    endpoint: Endpoint,
    model: str,
    system: str,
    prompt: str,
    *,
    stream: bool,
    temperature: float,
    tokens: int,
    schema: dict[str, Any] | None = None,
    context_window: int = 12288,
    so_far: str = "",
) -> tuple[str, dict[str, Any]]:
    if schema is not None and endpoint.protocol != "ollama":
        shown = schema.get("anyOf", [schema])[-1]  # put in words, one full shape is clearest
        system += "\nReturn only one JSON object matching this schema:\n" + json.dumps(shown)
    user = {"role": "user", "content": prompt}
    payload: dict[str, Any] = {"model": model, "stream": stream}
    if endpoint.protocol == "anthropic":
        return "/messages", {**payload, "system": system, "messages": [user], "max_tokens": tokens}
    payload["messages"] = [{"role": "system", "content": system}, user]
    if endpoint.protocol == "ollama":
        payload.update(
            options={"temperature": temperature, "num_predict": tokens, "num_ctx": context_window},
            think=False,
            keep_alive="10m",
        )
        if schema is not None:
            payload["format"] = schema
        if so_far:  # it goes on from there, and needn't read the rest again
            payload["messages"].append({"role": "assistant", "content": so_far})
        return "/api/chat", payload
    token_key = "max_completion_tokens" if endpoint.name in {"openai", "azure"} else "max_tokens"
    payload[token_key] = tokens
    if not endpoint.remote:
        payload["temperature"] = temperature
    return "/chat/completions", payload


SLOW_WORDS = 7  # a second: slower than people read
QUIET = 20.0  # seconds without a question: then it may be loaded anew
UNSTICK_EVERY = 1200.0


def _speed_note(data: dict[str, Any]) -> str | None:
    """'Writes about 15 words a second (took 6 seconds to load).' from Ollama's last line."""
    try:
        tokens, nanos = int(data.get("eval_count") or 0), int(data.get("eval_duration") or 0)
        load = int(data.get("load_duration") or 0) / 1e9
    except (TypeError, ValueError):
        return None
    if tokens < 5 or nanos <= 0:
        return None
    words = round(tokens / (nanos / 1e9) * 0.75)
    note = f"Writes about {words} words a second"
    if load >= 2:
        note += f" (took {round(load)} seconds to load the model first)"
    if words < SLOW_WORDS:
        note += (
            ". That's slow: the graphics card may be short of memory. Closing other programs or "
            "choosing a smaller model helps"
        )
    return note + "."


class ModelService:
    """One transport for native Ollama, Claude and OpenAI-compatible APIs."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        remember: Path | None = None,
    ) -> None:
        config = configuration(settings)
        self.endpoint = config.chat
        self.embedding_endpoint = config.embeddings
        self.chat_model = config.chat_model
        self.utility_model = config.utility_model
        self.embed_model = config.embed_model
        self.timeout = settings.llm_timeout_seconds or settings.ollama_timeout_seconds
        self.window = Window(settings.ollama_context_window, remember)
        self.pace = Pace(remember.with_name("model_pace.json") if remember else None)
        self._last_call = 0.0
        self._unstuck_at = -UNSTICK_EVERY
        self._unsticking: asyncio.Task[None] | None = None
        # The last requests, for finding out why it's slow: sizes and seconds, never a word of the story.
        self.calls: deque[dict[str, Any]] = deque(maxlen=60)
        self.catalog_timeout = settings.ollama_health_timeout_seconds
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._moved_to: Endpoint | None = None
        self._runtime = {
            role: {"status": "unverified", "detail": None, "updated_at": None} for role in _ROLES
        }
        self._catalog: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._catalog_lock = asyncio.Lock()
        self.reached = False  # whether it answered when it was last asked what it has

    @property
    def embedding_identity(self) -> str:
        """The same for every Ollama on this PC: the numbers come from the model, and not from who runs it."""
        if self.embedding_endpoint and self.embedding_endpoint == self._moved_to:
            return f"ollama:{PRESETS['ollama'].url}"
        return self.embedding_endpoint.identity if self.embedding_endpoint else ""

    def move_to(self, url: str) -> None:
        """To another Ollama on this PC, with everything that was asked of the first."""
        if self.endpoint.protocol != "ollama" or self.endpoint.base_url == url:
            return
        before, moved = self.endpoint, replace(self.endpoint, base_url=url)
        if self.embedding_endpoint == before:
            self.embedding_endpoint = moved
        self.endpoint = self._moved_to = moved
        self._catalog.clear()

    def configure_models(self, *, chat_model: str, utility_model: str, embed_model: str) -> None:
        for role, field, value in (
            ("narrator", "chat_model", chat_model),
            ("utility", "utility_model", utility_model),
            ("embeddings", "embed_model", embed_model),
        ):
            if getattr(self, field) != value:
                self._runtime[role] = {"status": "unverified", "detail": None, "updated_at": None}
                setattr(self, field, value)

    def _count(self, what: str, letters: int, room: int, data: dict[str, Any]) -> None:
        self.window.learn(letters, data)
        self.pace.heard(str(data.get("model") or self.chat_model), data)
        self._last_call = monotonic()
        if self.pace.slow(self.chat_model) and monotonic() - self._unstuck_at > UNSTICK_EVERY:
            self._unstuck_at = monotonic()
            self._unsticking = asyncio.create_task(self._unstick())

        def seconds(name: str) -> float:
            return round(int(data.get(name) or 0) / 1e9, 1)

        self.calls.append(
            {
                "what": what, "letters": letters, "room": room,
                "read": data.get("prompt_eval_count"), "wrote": data.get("eval_count"),
                "load_s": seconds("load_duration"), "read_s": seconds("prompt_eval_duration"),
                "write_s": seconds("eval_duration"),
            }
        )  # fmt: skip

    async def _unstick(self) -> None:
        """A model that was loaded while another program had the graphics card stays slow until it's loaded anew. That
        takes some seconds, so it's done when nobody is waiting for it."""
        while (quiet := monotonic() - self._last_call) < QUIET:
            await asyncio.sleep(QUIET - quiet + 0.1)
        if self.pace.slow(self.chat_model):
            logger.info("The storyteller is slower than it can be, so it's loaded anew")
            await self.let_go(self.endpoint)
            self.pace.forget(self.chat_model)

    def runtime_status(self) -> dict[str, dict[str, str | None]]:
        told = {key: value.copy() for key, value in self._runtime.items()}
        if self.pace.slow(self.chat_model) and told["narrator"]["status"] == "healthy":
            told["narrator"]["detail"] = (
                f"{(told['narrator']['detail'] or 'Writes slowly').rstrip('.')}. It can do about {self.pace.words(self.chat_model)} words a "
                "second, so another program is probably using the graphics card"
            )
        return told

    def _mark(self, role: str, status: str, detail: str | None = None) -> None:
        self._runtime[role] = {
            "status": status,
            "detail": detail,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            context = ssl.create_default_context(cafile=certifi.where())
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            self._client = httpx.AsyncClient(
                verify=context,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(self.timeout, connect=5.0),
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
                headers={"Accept-Encoding": "identity"},
                transport=self._transport,
            )
        return self._client

    async def close(self) -> None:
        if self._unsticking is not None:
            self._unsticking.cancel()
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @asynccontextmanager
    async def _response(self, endpoint: Endpoint, path: str, payload: dict | None = None):
        try:
            async with self._http().stream(
                "GET" if payload is None else "POST",
                endpoint.base_url + path,
                headers=endpoint.headers,
                json=payload,
            ) as response:
                code = response.status_code
                if not 200 <= code < 300:
                    if code in {401, 403}:
                        reason = "Check the server-side API key and permissions."
                    elif code == 429:
                        reason = "The endpoint is rate limited or has exhausted its quota."
                    elif code in {400, 404, 422}:
                        reason = "Check the model ID and the endpoint configuration."
                    else:
                        reason = "Check the endpoint status and retry."
                    raise ModelUnavailableError(f"{endpoint.label} returned HTTP {code}. {reason}")
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise ModelResponseError(
                        "The endpoint returned an unsupported content encoding."
                    )
                yield response
        except httpx.HTTPError as exc:
            raise ModelUnavailableError(
                f"Could not reach {endpoint.label}. Check its endpoint and try again."
            ) from exc

    async def _json(
        self,
        endpoint: Endpoint,
        path: str,
        payload: dict | None = None,
        *,
        timeout: float | None = None,
    ):
        try:
            async with (
                asyncio.timeout(timeout or self.timeout),
                self._response(endpoint, path, payload) as response,
            ):
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > _MAX_REPLY_BYTES:
                        raise ModelResponseError("The model reply exceeded its size limit.")
                    body.extend(chunk)
                return _object(bytes(body))
        except TimeoutError as exc:
            raise ModelUnavailableError(f"{endpoint.label} did not respond in time.") from exc

    async def model_catalog(
        self, *, embeddings: bool = False, refresh: bool = False
    ) -> list[dict[str, Any]]:
        endpoint = self.embedding_endpoint if embeddings else self.endpoint
        if endpoint is None:
            return []
        async with self._catalog_lock:
            cache_key = endpoint.identity + (
                ":embed" if embeddings and endpoint != self.endpoint else ""
            )
            cached = self._catalog.get(cache_key)
            if not refresh and cached and monotonic() - cached[0] < 45:
                return cached[1]
            native = endpoint.protocol == "ollama"
            try:
                result = await self._json(
                    endpoint, "/api/tags" if native else "/models", timeout=self.catalog_timeout
                )
            except ModelUnavailableError:
                self.reached = False
                raise
            self.reached = True
            values = result.get("models" if native else "data")
            if not isinstance(values, list):
                raise ModelResponseError("The endpoint did not return a model catalogue.")
            names = set()
            for entry in values[:2000]:
                if not isinstance(entry, dict):
                    continue
                name = entry.get("model" if native else "id") or entry.get("name")
                if isinstance(name, str):
                    try:
                        names.add(model_id(name))
                    except ValueError:
                        pass
            # Catalogue results are suggestions. Some servers return incomplete capabilities or use aliases.
            models = [{"name": name, "capabilities": []} for name in sorted(names)[:500]]
            self._catalog[cache_key] = (monotonic(), models)
            return models

    async def pull(self, model: str) -> AsyncIterator[int]:
        """Brings a model (Ollama only), and says how many bytes are here so far, whatever they're bytes of."""
        came: dict[str, int] = {}
        async with self._response(self.endpoint, "/api/pull", {"model": model}) as response:
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                except ValueError as exc:
                    raise ModelResponseError("Ollama sent something that can't be read.") from exc
                if data.get("error"):
                    raise ModelUnavailableError(f"{str(data['error'])[:200].rstrip('.')}.")
                if data.get("status") == "success":
                    return
                if isinstance(data.get("digest"), str) and isinstance(data.get("completed"), int):
                    came[data["digest"]] = data["completed"]
                    yield sum(came.values())
        raise ModelUnavailableError("It broke off.")

    async def words_a_second(self) -> float | None:
        """A first sentence, which also puts the model where it's quick (Ollama only)."""
        if self.endpoint.protocol != "ollama" or not self.chat_model:
            return None
        path, body = _chat_request(
            self.endpoint, self.chat_model, "You tell stories.",
            "Say in two sentences that the fire is lit, the door is open, and a story may begin.",
            stream=False, temperature=0.7, tokens=80, context_window=self.window.size,
        )  # fmt: skip
        data = await self._json(self.endpoint, path, body, timeout=max(self.timeout, 300))
        try:
            return int(data["eval_count"]) / (int(data["eval_duration"]) / 1e9) * 0.75
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None

    @property
    def goes_on(self) -> bool:
        """Whether it can be given half a scene, and writes the other half."""
        return self.endpoint.protocol == "ollama"

    async def let_go(self, endpoint: Endpoint, *, patience: float = 15.0) -> None:
        """Ask the Ollama at this address to take the game's own models off the graphics card. It would keep them
        for ten minutes, and the same model twice doesn't fit. What other programs have loaded isn't touched."""
        if endpoint.protocol != "ollama":
            return
        mine = {self.chat_model, self.utility_model} - {""}

        async def held() -> set[str]:
            told = await self._json(endpoint, "/api/ps", timeout=self.catalog_timeout)
            loaded = (told.get("models") or []) if isinstance(told, dict) else []
            return {str(one.get("model") or one.get("name") or "") for one in loaded if isinstance(one, dict)} & mine  # fmt: skip

        try:
            for model in await held():
                await self._json(endpoint, "/api/generate", {"model": model, "keep_alive": 0}, timeout=patience)  # fmt: skip
            async with asyncio.timeout(patience):
                while await held():
                    await asyncio.sleep(0.5)
        except (AppError, TimeoutError):  # then it goes by itself, later
            logger.info("The other engine didn't let go of its model")

    async def gpu_share(self) -> dict[str, int]:
        """How much of each loaded model sits on the graphics card, in percent (Ollama only).

        A model on the processor answers many times slower, which is the usual reason
        a local Game Master feels sluggish on a new or unsupported card.
        """
        endpoint = self.endpoint
        if endpoint is None or endpoint.protocol != "ollama":
            return {}
        try:
            result = await self._json(endpoint, "/api/ps", timeout=self.catalog_timeout)
        except Exception:
            return {}
        shares: dict[str, int] = {}
        for entry in (result.get("models") or [])[:20] if isinstance(result, dict) else []:
            if not isinstance(entry, dict):
                continue
            name, size, vram = (
                entry.get("model") or entry.get("name"),
                entry.get("size"),
                entry.get("size_vram"),
            )
            if (
                isinstance(name, str)
                and isinstance(size, int)
                and size > 0
                and isinstance(vram, int)
            ):
                shares[name] = max(0, min(100, round(vram * 100 / size)))
        return shares

    async def list_models(self) -> list[str]:
        return [item["name"] for item in await self.model_catalog()]

    async def stream_dm(
        self,
        system: str,
        prompt: str,
        *,
        narration_style: str = "balanced",
        model: str | None = None,
        warmth: float = 1.0,
        so_far: str = "",
    ) -> AsyncIterator[str]:
        """The storyteller's own words, or another one's, when it's somebody's turn to be heard. With `so_far` it
        goes on from the middle of a scene, where `goes_on` says that it can."""
        teller = model or self.chat_model
        if not teller:
            raise ModelUnavailableError("Choose a Dungeon Master model in Settings first.")
        temperature, limit = _PROFILES.get(narration_style, _PROFILES["balanced"])
        limit = max(60, limit - len(so_far) // 4)  # the whole scene is no longer for that
        room, limit = self.window.room_for(len(system) + len(prompt) + len(so_far), limit)
        path, body = _chat_request(
            self.endpoint,
            teller,
            system,
            prompt,
            stream=True,
            temperature=round(temperature * warmth, 2),
            tokens=limit,
            context_window=room,
            so_far=so_far,
        )
        own = slip(prompt) >= 0  # the player's own alphabet
        emitted = False
        terminal = False
        speed: str | None = None
        deadline = asyncio.get_running_loop().time() + self.timeout
        try:
            # Do not leave an asyncio timeout armed across a yielded token.
            async with AsyncExitStack() as stack:
                async with asyncio.timeout_at(deadline):
                    response = await stack.enter_async_context(
                        self._response(self.endpoint, path, body)
                    )
                async with aclosing(
                    _records(response, sse=self.endpoint.protocol != "ollama")
                ) as records:
                    while True:
                        async with asyncio.timeout_at(deadline):
                            raw = await anext(records, None)
                        if raw is None:
                            break
                        if raw.strip() == "[DONE]":
                            terminal = True
                            break
                        data = _object(raw)
                        choice = (data.get("choices") or [{}])[0]
                        terminal = terminal or bool(
                            data.get("done")
                            or data.get("type") == "message_stop"
                            or choice.get("finish_reason")
                        )
                        if data.get("done") and self.endpoint.protocol == "ollama":
                            speed = _speed_note(data)
                            self._count("scene", len(system) + len(prompt), room, data)
                        content = _assistant_text(self.endpoint.protocol, data, stream=True)
                        if content:
                            if not emitted:
                                self._mark("narrator", "healthy")
                            emitted = True
                            slipped = -1 if own else slip(content)
                            if slipped >= 0:
                                logger.info("The narrator slipped into another alphabet; stopped.")
                                if content[:slipped].strip():
                                    yield content[:slipped]
                                return
                            yield content.encode("utf-8", errors="replace").decode("utf-8")
                        if terminal and self.endpoint.protocol != "openai":
                            break
            if not emitted and not so_far:  # half a scene may turn out to be a whole one
                raise ModelResponseError("The narrator returned no playable text.")
            if not terminal:
                raise ModelResponseError("The narrator stream ended early. Retry this turn.")
        except (ValueError, AttributeError, TypeError, IndexError, KeyError) as exc:
            failure = ModelResponseError("The narrator returned an invalid stream.")
            self._mark("narrator", "failed", failure.message)
            raise failure from exc
        except TimeoutError as exc:
            failure = ModelUnavailableError("The narrator timed out. Retry this turn.")
            self._mark("narrator", "failed", failure.message)
            raise failure from exc
        except (ModelUnavailableError, ModelResponseError) as exc:
            self._mark("narrator", "failed", exc.message)
            raise
        self._mark("narrator", "healthy", speed)

    @property
    def shares_reading(self) -> bool:
        """One local model does everything: it needn't read again what it has just read."""
        return self.endpoint.protocol == "ollama" and self.utility_model == self.chat_model

    async def chat_text(
        self,
        system: str,
        prompt: str,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        num_predict: int = 500,
        format_schema: dict[str, Any] | None = None,
    ) -> str:
        selected = model or self.utility_model
        try:
            if not selected:
                raise ModelUnavailableError("The utility model is unset.")
            # Few answers are as long as they may be, and a bigger window costs far more than it's worth.
            room, num_predict = self.window.room_for(
                len(system) + len(prompt),
                num_predict,
                max(min(num_predict, 300), num_predict * 6 // 10),
            )
            path, body = _chat_request(
                self.endpoint,
                selected,
                system,
                prompt,
                stream=False,
                temperature=temperature,
                tokens=num_predict,
                schema=format_schema,
                context_window=room,
            )
            data = await self._json(self.endpoint, path, body)
            if self.endpoint.protocol == "ollama":
                self._count("facts", len(system) + len(prompt), room, data)
            content = _assistant_text(self.endpoint.protocol, data, stream=False).strip()
            if not content or len(content) > 65_536:
                raise ModelResponseError("The utility model returned no usable content.")
        except (AttributeError, TypeError, IndexError) as exc:
            failure = ModelResponseError("The utility model returned an invalid response.")
            self._mark("utility", "failed", failure.message)
            raise failure from exc
        except (ModelResponseError, ModelUnavailableError) as exc:
            self._mark("utility", "failed", exc.message)
            raise
        self._mark("utility", "healthy")
        return content

    async def chat_structured(
        self,
        system: str,
        user: str,
        schema: type[StructuredModel],
        *,
        model: str | None = None,
        temperature: float = 0.0,
        num_predict: int = 500,
        leave_out: Collection[str] = (),
    ) -> StructuredModel:
        """An answer in the shape of `schema`, every field of it but those in `leave_out`, which
        can't matter this time and keep their defaults."""
        raw = await self.chat_text(
            system,
            f"{user}\n{ONE_LINE}",  # last, where it can't be missed, and the system words stay shared
            model=model,
            temperature=temperature,
            num_predict=num_predict,
            format_schema=strict_schema(schema.model_json_schema(), leave_out),
        )
        if slip(user) < 0:
            raw = clean_reply(raw)
        try:
            if raw.startswith("```"):
                _, _, raw = raw.partition("\n")
                raw = raw.removesuffix("```").strip()
            return schema.model_validate_json(raw)
        except ValidationError as exc:
            mended = lenient_validate(schema, raw)
            if mended is not None:
                logger.info("Mended a near-miss structured reply for %s", schema.__name__)
                return mended
            message = "The utility model returned data outside the required schema."
            self._mark("utility", "failed", message)
            raise ModelResponseError(message) from exc

    async def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        endpoint = self.embedding_endpoint
        try:
            if not endpoint or not self.embed_model:
                raise ModelUnavailableError("Choose an embedding model in Settings to index lore.")
            native = endpoint.protocol == "ollama"
            result = await self._json(
                endpoint,
                "/api/embed" if native else "/embeddings",
                {"model": self.embed_model, "input": list(texts)},
            )
            if native:
                ordered = result["embeddings"]
            else:
                rows = sorted(result["data"], key=lambda item: item["index"])
                if [item["index"] for item in rows] != list(range(len(texts))):
                    raise ValueError("invalid indices")
                ordered = [item["embedding"] for item in rows]
            if not isinstance(ordered, list) or len(ordered) != len(texts):
                raise ValueError("invalid vector count")
            dimension = len(ordered[0])
            if not 0 < dimension <= 8192:
                raise ValueError("invalid dimensions")
            vectors = []
            for values in ordered:
                if (
                    not isinstance(values, list)
                    or len(values) != dimension
                    or any(type(n) not in {int, float} or not math.isfinite(n) for n in values)
                ):
                    raise ValueError("invalid vector")
                vectors.append([float(n) for n in values])
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
            failure = ModelResponseError("The embedding endpoint returned invalid vectors.")
            self._mark("embeddings", "failed", failure.message)
            raise failure from exc
        except (ModelResponseError, ModelUnavailableError) as exc:
            self._mark("embeddings", "failed", exc.message)
            raise
        self._mark("embeddings", "healthy")
        return vectors

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

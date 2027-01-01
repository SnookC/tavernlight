"""The Game Master listens: what the player says into the microphone becomes their move.

It's written down on the player's own PC, by Parakeet (NVIDIA, CC-BY-4.0) through onnx-asr (MIT). Nothing that's
said leaves it, and nothing's kept: the sound is gone as soon as it's text."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from difflib import SequenceMatcher
import importlib.util
import io
from pathlib import Path
import re
from typing import Any
import wave

from dndllm26.voice import VoiceService, VoiceUnavailableError

MODEL = "nemo-parakeet-tdt-0.6b-v2"
BASE = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v2-onnx/resolve/13288b36e8b7a7e90d46f10cae60d9c5ec7b1d45/"
FILES: dict[str, tuple[str, str]] = {
    name: (BASE + name, digest)
    for name, digest in (
        ("config.json", "eaab520009b972fb278a2ecdadb80661031aac7d14cda8b23b6a89eefe1ddd1c"),
        ("vocab.txt", "ec182b70dd42113aff6c5372c75cac58c952443eb22322f57bbd7f53977d497d"),
        ("decoder_joint-model.int8.onnx", "097d6c656ab40d266b8030c369a4d836934cb7f3aaea7b8827a37784a1b6ee19"),
        ("encoder-model.int8.onnx", "4aa078000b297e76b2620d1d07becfb1fd612971845fd3e27fcca35e9114d89d"),
    )
}  # fmt: skip
DOWNLOAD_MB = 650
RATE = 16_000
LONGEST = 40  # seconds
LIKE = 0.8  # how much a word has to look like somebody's name


def _default_ear(folder: Path) -> Any:
    import onnx_asr

    return onnx_asr.load_model(
        MODEL, str(folder), quantization="int8", providers=["CPUExecutionProvider"]
    )


def samples_of(sound: bytes) -> Any:
    """Out of a WAV file as the game's own screen makes them: one channel, 16 bits, 16,000 a second."""
    import numpy as np

    try:
        with wave.open(io.BytesIO(sound)) as clip:
            if (clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) != (1, 2, RATE):
                raise ValueError("It has to be one channel of 16 bits at 16 kHz.")
            if clip.getnframes() > LONGEST * RATE:
                raise ValueError(f"That's longer than {LONGEST} seconds.")
            frames = clip.readframes(clip.getnframes())
    except (wave.Error, EOFError) as exc:
        raise ValueError("That isn't a sound that can be read.") from exc
    return np.frombuffer(frames, dtype="<i2").astype("float32") / 32768.0


def names_from(people: Sequence[str]) -> list[str]:
    """ "Tobiah Crane, a lighthouse keeper" has two words that may be misheard."""
    found: list[str] = []
    for one in people:
        for word in re.findall(r"[A-Z][a-z'’]{3,}", re.split(r"\s+[-–—]\s+|[,:(]", one, maxsplit=1)[0]):  # fmt: skip
            if word not in found:
                found.append(word)
    return found


def set_right(text: str, names: Sequence[str]) -> str:
    """Somebody called Tobiah is heard as Tobias. Only words with a capital in the middle of a sentence are looked at,
    and only when they're very like a name that's known, and aren't one themselves."""
    known = {name.casefold() for name in names}

    def one(found: re.Match[str]) -> str:
        word = found.group(0)
        if word.casefold() in known or len(word) < 4:
            return word
        best = max(
            names, key=lambda name: SequenceMatcher(None, name.casefold(), word.casefold()).ratio(), default=""
        )  # fmt: skip
        near = SequenceMatcher(None, best.casefold(), word.casefold()).ratio() if best else 0.0
        return best if near >= LIKE and best[0].casefold() == word[0].casefold() else word

    return re.sub(r"(?<=[a-z,;] )[A-Z][a-z'’]+", one, text)


class HearingService(VoiceService):
    def __init__(
        self,
        folder: Path,
        *,
        files: dict[str, tuple[str, str]] | None = None,
        ear: Callable[[Path], Any] = _default_ear,
        package_present: Callable[[], bool] | None = None,
        **more: Any,
    ) -> None:
        super().__init__(
            folder,
            files=FILES if files is None else files,
            engine_factory=lambda *_paths: ear(folder),
            package_present=package_present
            or (lambda: importlib.util.find_spec("onnx_asr") is not None),
            download_mb=DOWNLOAD_MB,
            what="listening",
            **more,
        )

    def hear(self, sound: bytes, people: Sequence[str] = ()) -> str:
        """What was said, as a player would have typed it."""
        samples = samples_of(sound)
        if len(samples) < RATE // 5:
            return ""
        ear = self._engine_ready()
        with self._engine_lock:
            told = ear.recognize(samples, sample_rate=RATE)
        text = " ".join(str(told).split())
        return set_right(text, names_from(people)) if re.search(r"[A-Za-z]{2}", text) else ""


__all__ = ["HearingService", "VoiceUnavailableError", "names_from", "set_right"]

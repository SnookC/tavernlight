"""The speaking Game Master: free, local voices with Kokoro.

Kokoro (Apache-2.0) runs on the player's own PC through the optional kokoro-onnx add-on.
The narrator reads narration; each NPC's quoted lines get their own consistent voice.
If the add-on or its model files are missing, the game simply stays silent.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import re
import subprocess
import sys
import threading
import urllib.request
import wave
from array import array
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

MODEL_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES: dict[str, tuple[str, str]] = {
    "kokoro-v1.0.int8.onnx": (
        MODEL_BASE + "kokoro-v1.0.int8.onnx",
        "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    ),
    "voices-v1.0.bin": (
        MODEL_BASE + "voices-v1.0.bin",
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    ),
}
DOWNLOAD_MB = 120
NARRATOR_DEFAULT = "bm_george"
FEMALE_VOICES = ("af_bella", "af_nicole", "bf_emma", "bf_isabella", "af_sarah", "bf_lily")
MALE_VOICES = ("am_michael", "bm_lewis", "am_fenrir", "bm_daniel", "am_onyx", "am_eric")
VOICE_NAME = re.compile(r"^[a-z]{2}_[a-z]{2,20}$")
MAX_SEGMENT = 400
CACHE_LIMIT_BYTES = 200 * 1024 * 1024

_QUOTE = re.compile(r"“([^”]*)”|\"([^\"]*)\"")
_FEMALE_WORDS = re.compile(
    r"\b(she|her|hers|herself|woman|women|girl|lady|queen|mother|sister|daughter|wife|"
    r"priestess|witch|matron|maiden|grandmother|aunt)\b",
    re.I,
)
_MALE_WORDS = re.compile(
    r"\b(he|him|his|himself|man|men|boy|lord|king|father|brother|son|husband|priest|"
    r"grandfather|uncle|sir)\b",
    re.I,
)
_TITLES = {"old", "young", "sir", "lady", "lord", "the", "captain", "brother", "sister", "mother"}


@dataclass(frozen=True, slots=True)
class Segment:
    text: str
    speaker: str
    voice: str


# Spoken narration tells the story; the dice tray already showed the numbers.
_MECHANICS_SENTENCE = re.compile(
    r"\b\d*d(4|6|8|10|12|20|100)\b|\b(DC|AC)\s*\d+|\brolled?\s+(a|an)\s+\d+|"
    r"\b\d+\s*(vs\.?|versus|against)\s*(DC|AC)?\s*\d+|\btotal(\s+of)?\s+\d+|\bmodifier\b",
    re.I,
)
_MECHANICS_PHRASES = (
    (re.compile(r"\s+for\s+\d+\s+(points?\s+of\s+)?damage", re.I), ""),
    (re.compile(r"\brolls?\s+a\s+natural\s+\d+\s+and\s+", re.I), ""),
    (re.compile(r"\s+with\s+\d+\s+HP\b", re.I), ""),
    (re.compile(r"\brestores\s+\d+\s+HP\s+to\b", re.I), "heals"),
)


def speech_text(text: str) -> str:
    """Drop dice math from what the voice says; keep the story and ordinary numbers."""
    spoken_paragraphs = []
    for paragraph in re.split(r"\n\s*\n", text):
        sentences = re.split(r"(?<=[.!?…])\s+", paragraph.strip())
        kept = []
        for sentence in sentences:
            for pattern, replacement in _MECHANICS_PHRASES:
                sentence = pattern.sub(replacement, sentence)
            if sentence and not _MECHANICS_SENTENCE.search(sentence):
                kept.append(sentence)
        if kept:
            spoken_paragraphs.append(" ".join(kept))
    return "\n\n".join(spoken_paragraphs)


def guess_gender(*texts: str) -> str | None:
    text = " ".join(texts)
    female, male = len(_FEMALE_WORDS.findall(text)), len(_MALE_WORDS.findall(text))
    if female > male:
        return "f"
    if male > female:
        return "m"
    return None


def voice_for(name: str, gender: str | None) -> str:
    pool = (
        FEMALE_VOICES
        if gender == "f"
        else MALE_VOICES
        if gender == "m"
        else (FEMALE_VOICES + MALE_VOICES)
    )
    digest = hashlib.sha256(name.casefold().encode()).digest()
    return pool[digest[0] % len(pool)]


def _npc_entries(npcs: Sequence[str]) -> list[tuple[str, str, list[str]]]:
    """(canonical name, description, words that refer to them)."""
    entries = []
    for description in npcs:
        name = re.split(r"\s+[-–—]\s+|[,:(]", description, maxsplit=1)[0].strip()
        if not name:
            continue
        words = [name] + [
            word for word in name.split() if len(word) >= 3 and word.casefold() not in _TITLES
        ]
        entries.append((name, description, words))
    return entries


def _mentions(text: str, entries: list[tuple[str, str, list[str]]]) -> list[tuple[int, str, str]]:
    """(position, word as written, canonical name) for each NPC mention."""
    found = []
    for canonical, _description, words in entries:
        for word in words:
            for match in re.finditer(rf"\b{re.escape(word)}\b", text):
                found.append((match.start(), match.group(0), canonical))
    return sorted(found)


def _chunks(text: str, limit: int = MAX_SEGMENT) -> list[str]:
    sentences = re.split(r"(?<=[.!?…])\s+", " ".join(text.split()))
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if current:
                chunks.append(current)
                current = ""
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        # Keep the first chunk short so speech starts quickly; later ones can be longer.
        soft = 160 if not chunks else limit
        if current and len(current) + 1 + len(sentence) > soft:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if re.search(r"\w", chunk)]


def split_segments(text: str, npcs: Sequence[str], narrator: str) -> list[Segment]:
    entries = _npc_entries(npcs)
    descriptions = {canonical: description for canonical, description, _ in entries}
    segments: list[Segment] = []
    last_named: str | None = None  # most recent NPC mentioned or speaking

    def narrate(piece: str) -> None:
        nonlocal last_named
        piece = piece.replace('"', "").replace("“", "").replace("”", "")
        piece = piece.strip().lstrip(",;:—–- ").strip()
        mentions = _mentions(piece, entries)
        if mentions:
            last_named = mentions[-1][2]
        for chunk in _chunks(piece):
            segments.append(Segment(chunk, "Narrator", narrator))

    for paragraph in re.split(r"\n\s*\n", text):
        if not paragraph.strip():
            continue
        cursor = 0
        quotes = list(_QUOTE.finditer(paragraph))
        for index, match in enumerate(quotes):
            before = paragraph[cursor : match.start()]
            next_start = quotes[index + 1].start() if index + 1 < len(quotes) else len(paragraph)
            after = paragraph[match.end() : next_start]
            narrate(before)
            spoken = (match.group(1) if match.group(1) is not None else match.group(2)) or ""
            # The attribution is the clause right after the quote ("she mutters."); past that,
            # the narration is about something else.
            attribution = re.split(r"(?<=[.!?…])\s", after, maxsplit=1)[0][:80]
            lead_in = re.split(r"(?<=[.!?…])\s", before.strip())[-1] if before.strip() else ""
            after_mentions = _mentions(attribution, entries)
            before_mentions = _mentions(before, entries)
            if after_mentions:
                label, canonical = after_mentions[0][1], after_mentions[0][2]
            elif before_mentions:
                label, canonical = before_mentions[-1][1], before_mentions[-1][2]
            elif last_named:
                label = canonical = last_named
            else:
                label, canonical = "Stranger", ""
            gender = guess_gender(attribution) or guess_gender(
                lead_in, descriptions.get(canonical, "")
            )
            key = canonical or f"stranger-{gender or 'x'}"
            voice = voice_for(key, gender if canonical == "" else _stable_gender(canonical, gender))
            for chunk in _chunks(spoken):
                segments.append(Segment(chunk, label if canonical else "Stranger", voice))
            if canonical:
                last_named = canonical
            cursor = match.end()
        narrate(paragraph[cursor:])
    return segments


_learned_genders: dict[str, str] = {}


def _stable_gender(name: str, guess: str | None) -> str | None:
    """Remember an NPC's voice gender once known, so their voice doesn't change between scenes."""
    if guess:
        _learned_genders.setdefault(name.casefold(), guess)
    return _learned_genders.get(name.casefold(), guess)


def _wav(samples: Any, rate: int) -> bytes:
    try:
        import numpy as np

        pcm = (np.clip(np.asarray(samples, dtype="float32"), -1.0, 1.0) * 32767).astype("<i2")
        frames = pcm.tobytes()
    except ImportError:
        frames = array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in samples)).tobytes()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(2)
        clip.setframerate(rate)
        clip.writeframes(frames)
    return buffer.getvalue()


def _pip_runner(command: list[str]) -> int:
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=1800,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result.returncode


def _python_for_pip() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def _default_engine(model: Path, voices: Path) -> Any:
    from kokoro_onnx import Kokoro

    return Kokoro(str(model), str(voices))


class VoiceUnavailableError(RuntimeError):
    pass


class VoiceService:
    def __init__(
        self,
        voice_dir: Path,
        *,
        narrator: str = NARRATOR_DEFAULT,
        files: dict[str, tuple[str, str]] | None = None,
        engine_factory: Callable[..., Any] = _default_engine,
        package_present: Callable[[], bool] | None = None,
        addon_requirements: Path | None = None,
        installer: Callable[[list[str]], int] = _pip_runner,
        download_mb: int = DOWNLOAD_MB,
        what: str = "voice",
    ) -> None:
        self.download_mb, self.what = download_mb, what
        self.voice_dir = voice_dir
        self.cache_dir = voice_dir / "cache"
        self.narrator = narrator if VOICE_NAME.match(narrator) else NARRATOR_DEFAULT
        self.files = dict(files if files is not None else FILES)
        self.engine_factory = engine_factory
        self.package_present = package_present or (
            lambda: importlib.util.find_spec("kokoro_onnx") is not None
        )
        self._engine: Any = None
        self._engine_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._downloading = False
        self._progress = 0.0
        self._error: str | None = None
        self._installing = False
        self._install_error: str | None = None
        self.addon_requirements = addon_requirements
        self.installer = installer

    # -- status and download -------------------------------------------------
    def _files_present(self) -> bool:
        return all((self.voice_dir / name).is_file() for name in self.files)

    def status(self) -> dict[str, object]:
        with self._state_lock:
            if self._installing:
                return {"state": "installing", "download_mb": self.download_mb}
            if not self.package_present():
                can_install = bool(self.addon_requirements and self.addon_requirements.is_file())
                message = self._install_error or (
                    f"The {self.what} add-on isn't installed yet."
                    if can_install
                    else f"The {self.what} add-on isn't installed. Run Tavernlight setup again to add it."
                )
                return {
                    "state": "missing_package",
                    "message": message,
                    "can_install": can_install,
                    "download_mb": self.download_mb,
                }
            if self._downloading:
                return {
                    "state": "downloading",
                    "progress": round(self._progress, 3),
                    "download_mb": self.download_mb,
                }
            if self._error:
                return {"state": "error", "message": self._error, "download_mb": self.download_mb}
            if not self._files_present():
                return {"state": "needs_download", "download_mb": self.download_mb}
            return {"state": "ready", "narrator": self.narrator}

    def start_install(self) -> bool:
        with self._state_lock:
            if self._installing:
                return False
            self._installing, self._install_error = True, None
        threading.Thread(target=self._install_worker, name="voice-install", daemon=True).start()
        return True

    def install_addon(self) -> None:
        """Blocking install of the optional voice package into this app's own Python."""
        with self._state_lock:
            self._installing, self._install_error = True, None
        self._install_worker()

    def _install_worker(self) -> None:
        try:
            if not self.addon_requirements or not self.addon_requirements.is_file():
                raise FileNotFoundError("requirements-voice.txt")
            code = self.installer(
                [
                    _python_for_pip(),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-input",
                    "-r",
                    str(self.addon_requirements),
                ]
            )
            importlib.invalidate_caches()
            if code != 0:
                raise RuntimeError(f"pip exited with {code}")
        except Exception as exc:  # noqa: BLE001 - shown to the player
            with self._state_lock:
                self._install_error = f"The {self.what} add-on couldn't install ({exc}). Check your internet and try again."
        finally:
            with self._state_lock:
                self._installing = False

    def start_download(self) -> bool:
        with self._state_lock:
            if self._downloading:
                return False
            self._downloading, self._progress, self._error = True, 0.0, None
        threading.Thread(target=self._download_worker, name="voice-download", daemon=True).start()
        return True

    def download(self) -> None:
        """Blocking download (used by tests and the background worker)."""
        with self._state_lock:
            self._downloading, self._progress, self._error = True, 0.0, None
        self._download_worker()

    def _download_worker(self) -> None:
        self.voice_dir.mkdir(parents=True, exist_ok=True)
        try:
            names = list(self.files)
            for index, name in enumerate(names):
                target = self.voice_dir / name
                if target.is_file():
                    continue
                url, expected = self.files[name]
                part = target.with_suffix(target.suffix + ".part")
                digest = hashlib.sha256()
                try:
                    with (
                        urllib.request.urlopen(url, timeout=60) as response,
                        open(part, "wb") as out,
                    ):
                        total = int(response.headers.get("Content-Length") or 0)
                        done = 0
                        while block := response.read(1 << 20):
                            out.write(block)
                            digest.update(block)
                            done += len(block)
                            if total:
                                self._progress = (index + done / total) / len(names)
                    if digest.hexdigest() != expected:
                        raise ValueError(f"{name} did not match its checksum")
                    part.replace(target)
                finally:
                    part.unlink(missing_ok=True)
            with self._state_lock:
                self._progress = 1.0
        except Exception as exc:  # noqa: BLE001 - shown to the player, never raised
            with self._state_lock:
                self._error = f"The {self.what} download failed ({exc}). Try again."
        finally:
            with self._state_lock:
                self._downloading = False

    # -- speech -----------------------------------------------------------------
    def _engine_ready(self) -> Any:
        if self.status()["state"] != "ready":
            raise VoiceUnavailableError("The voice isn't ready yet.")
        with self._engine_lock:
            if self._engine is None:
                paths = [self.voice_dir / name for name in self.files]
                self._engine = self.engine_factory(*paths)
            return self._engine

    def speak(self, text: str, voice: str, speed: float = 1.0) -> bytes:
        if not VOICE_NAME.match(voice):
            raise ValueError("Unknown voice.")
        key = hashlib.sha256(f"{voice}|{speed}|{text}".encode()).hexdigest()
        cached = self.cache_dir / f"{key}.wav"
        if cached.is_file():
            return cached.read_bytes()
        engine = self._engine_ready()
        with self._engine_lock:
            samples, rate = engine.create(text, voice=voice, speed=speed, lang="en-us")
        audio = _wav(samples, rate)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(audio)
        self._prune_cache()
        return audio

    def _prune_cache(self) -> None:
        files = sorted(self.cache_dir.glob("*.wav"), key=lambda path: path.stat().st_mtime)
        total = sum(path.stat().st_size for path in files)
        while files and total > CACHE_LIMIT_BYTES:
            oldest = files.pop(0)
            total -= oldest.stat().st_size
            oldest.unlink(missing_ok=True)

    def segments(self, text: str, npcs: Sequence[str]) -> list[dict[str, str]]:
        spoken = speech_text(text)
        return [asdict(segment) for segment in split_segments(spoken, npcs, self.narrator)]

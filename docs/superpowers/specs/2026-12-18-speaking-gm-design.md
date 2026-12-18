# Speaking GM (Tavernlight 0.1.2)

## Why
The player wants the GM to speak, like HAL-XP's voiced game master, but free, local and
sellable. Picked in chat: speaking GM before the map. HAL-XP (AGPL + NC content) is a blueprint
only; no code or assets copied.

## Goals
- The GM reads each new scene aloud: narrator voice for narration, a separate consistent voice
  for each NPC's quoted lines.
- Free and offline: Kokoro-82M (Apache-2.0) via kokoro-onnx (MIT) on the player's PC.
- One click to turn voice on/off; replay any GM turn.

## Non-goals
Music/ambience/sound effects (need licensed audio; later). Player voice input. Voice picker UI
(settings.env only for now).

## Anti-goals
Voice problems must never break play: missing package or model = silent game, clear message.

## Approach
Considered: (1) browser built-in speech (robotic, no per-NPC voices), (2) cloud TTS like
ElevenLabs (costs money, needs a key), (3) local Kokoro. Picked (3).
Kokoro is an optional add-on installed best-effort with a loose version (`kokoro-onnx>=0.4.7`),
because its newest release skips Python 3.14 and its numpy skips 3.11; the main app stays on the
hash-pinned lock. Model files (int8 model 92 MB + voices 28 MB) download on first use from the
kokoro-onnx GitHub release, checked by SHA-256.

## Design
- `dndllm26/voice.py`: status (missing_package, needs_download, downloading, ready, error),
  download with checksum, lazy engine, WAV synthesis with a disk cache (200 MB cap).
- Segmenting: paragraphs split into narration and quoted dialogue; long narration split into
  sentences so audio starts fast.
- Speaker for a quote: nearest NPC name from the world's NPC list in the same paragraph, else the
  paragraph's last speaker, else "a stranger". Gender guess from she/he words near the quote or in
  the NPC description; voice = stable hash of the name into a female, male or mixed pool.
  Narrator default `bm_george`, overridable with `VOICE_NARRATOR` in settings.env.
- API: GET /api/voice/status, POST /api/voice/download, POST /api/voice/segments
  {campaign_id, text}, POST /api/voice/speak {text, voice} → audio/wav.
- Interface: speaker button in the top bar (off/on/downloading), auto-reads each new GM turn when
  on, "Read aloud" on the current scene, stop when turned off. Choice remembered per window.
- Setup and updater install the add-on best-effort and report, never fail on it.

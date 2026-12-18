# Speaking GM Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use `- [ ]`.

**Goal:** Local Kokoro voices read the GM's scenes aloud with per-NPC voices.
**Architecture:** optional `voice.py` service + 4 endpoints; frontend `useVoice` hook + button.
**Tech Stack:** kokoro-onnx, onnxruntime, FastAPI, React.
**Spec:** `docs/superpowers/specs/2026-12-18-speaking-gm-design.md`

## Global Constraints
- Add-on spec `kokoro-onnx>=0.4.7`, not in uv.lock; model URLs under
  `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/`:
  `kokoro-v1.0.int8.onnx` sha256 6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb,
  `voices-v1.0.bin` sha256 bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d.
- Narrator `bm_george`; female pool af_bella, af_nicole, bf_emma, bf_isabella, af_sarah, bf_lily;
  male pool am_michael, bm_lewis, am_fenrir, bm_daniel, am_onyx, am_eric.
- Cache cap 200 MB; segment max 400 chars.

## Review Focus
- Voice package missing → status missing_package, UI explains, play unaffected (test_status_without_package).
- Download interrupted / wrong checksum → file removed, status error, retry works (test_bad_checksum_is_rejected).
- Text with no quotes, curly quotes, unmatched quote → sensible segments (test_segments_handle_quote_styles).
- Very long scene → chunks ≤ 400 chars (test_long_narration_is_chunked).
- Voice turned off mid-playback → audio stops, queue cleared (frontend test "stops when turned off").

### Task 1: voice service + API (backend/dndllm26/voice.py, api/routes/voice.py, tests/test_voice.py)
- [ ] Tests: segmentation, speaker/gender/voice assignment, status, download checksum, speak WAV + cache, endpoints.
- [ ] Implement; full suite green; commit.
### Task 2: interface (frontend/src/hooks/useVoice.ts, components/VoiceButton.tsx, tests)
- [ ] Tests: button states, auto-read on new DM turn, stop when turned off.
- [ ] Implement; build; commit.
### Task 3: packaging + release 0.1.2
- [ ] requirements-voice.txt; setup.ps1 + updater best-effort install; version 0.1.2; build; e2e with real Kokoro here; deliver.

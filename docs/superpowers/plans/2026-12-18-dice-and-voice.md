# 3D Dice and Number-free Voice Plan
> REQUIRED SUB-SKILL: superpowers:executing-plans. Spec: docs/superpowers/specs/2026-12-18-dice-and-voice-design.md

## Review Focus
- Advantage/disadvantage rolls (2 dice) → both dice shown (diceNotation test).
- Unknown formula → no animation, banner still shows (DiceTray test).
- WebGL unavailable → banner only, no crash (DiceTray test with failing createBox).
- Two rolls in quick succession → second replaces first (DiceTray test).
- Numbers inside story text ("12 guards") are not stripped by the speech filter (speech_text test).

### Task 1: backend — speech_text filter + number-free roll narration (voice.py, prompts.py, tests)
### Task 2: frontend — diceNotation, DiceTray overlay, lastRoll in play state, voice opening fix
### Task 3: release 0.1.3 via the repo (version.json), verify Update button end to end

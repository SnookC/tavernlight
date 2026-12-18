# Tavernlight

A solo tabletop adventure with an AI Game Master that runs on your own Windows PC.

- **Runs locally and free** with [Ollama](https://ollama.com) (default model `qwen2.5:14b`).
- **A true GM:** the code owns dice, combat and difficulty; the AI narrates. Heroes can die,
  losing a fight has consequences, failed checks stick, and fallen heroes become history while
  a new hero carries the story on.
- **A speaking GM:** free local voices (Kokoro) read each scene, with a voice for every character.
- **Obsidian vault:** campaigns, party, NPCs, places, sessions and the fallen are written to
  `Documents\Tavernlight Vault` as you play.
- **Desktop app:** one installer, a desktop icon, no console windows, and an in-app Update
  button that installs new versions from this repository.

## Install

Download `TavernlightSetup-<version>.exe`, run it, and follow the window. You need
Python 3.11–3.14 and Ollama installed.

## How updates work

The app reads `version.json` on the `main` branch. When the version is newer than yours, the
Update button appears; it downloads this repository, swaps the new version in, and keeps your
saves, settings and vault.

## Credits

Built on DNDLLM26 by tegridydev. See `NOTICE.md` for credits and licences, including the
SRD 5.2.1 (CC-BY-4.0) and Kokoro (Apache-2.0). Tavernlight is an independent fan project and
is not affiliated with Wizards of the Coast.

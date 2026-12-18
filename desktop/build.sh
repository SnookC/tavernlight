#!/usr/bin/env bash
# Build Tavernlight: interface, staged app folder, and TavernlightSetup-<version>.exe
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/dist-installer}"
VERSION="$(python3 -c "import json;print(json.load(open('$ROOT/version.json'))['version'])")"
STAGE="$OUT/stage"

echo "Building Tavernlight $VERSION"
(cd "$ROOT/frontend" && bun install --frozen-lockfile >/dev/null && bun run build >/dev/null)
(cd "$ROOT" && uv export --locked --no-dev --no-emit-project --format requirements-txt 2>/dev/null > requirements.txt)

rm -rf "$STAGE" && mkdir -p "$STAGE/backend" "$STAGE/frontend" "$STAGE/desktop"
cp -r "$ROOT/backend/dndllm26" "$STAGE/backend/" && find "$STAGE" -name __pycache__ -type d -prune -exec rm -rf {} +
cp -r "$ROOT/frontend/dist" "$STAGE/frontend/dist"
cp "$ROOT/launcher.pyw" "$ROOT/updater.py" "$ROOT/requirements.txt" "$ROOT/requirements-voice.txt" "$ROOT/version.json" \
   "$ROOT/LICENSE" "$ROOT/NOTICE.md" "$STAGE/"
cp "$ROOT/desktop/setup.ps1" "$ROOT/desktop/tavernlight.ico" "$ROOT/desktop/tavernlight.png" "$STAGE/desktop/"
# Windows line endings for the PowerShell script.
sed -i 's/\r\?$/\r/' "$STAGE/desktop/setup.ps1"

(cd "$ROOT/desktop" && makensis -V2 -DVERSION="$VERSION" -DSTAGE="$STAGE" installer.nsi)
mv "$ROOT/desktop/TavernlightSetup-$VERSION.exe" "$OUT/"
echo "Built $OUT/TavernlightSetup-$VERSION.exe"

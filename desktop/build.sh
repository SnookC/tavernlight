#!/usr/bin/env bash
# Build Tavernlight: interface, staged app folder, and TavernlightSetup-<version>.exe
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/dist-installer}"
VERSION="$(python3 -c "import json;print(json.load(open('$ROOT/version.json'))['version'])")"
STAGE="$OUT/stage"

echo "Building Tavernlight $VERSION"
(cd "$ROOT/frontend" && bun install --frozen-lockfile >/dev/null && bun run build >/dev/null)
(cd "$ROOT" && uv export --locked --no-dev --no-emit-project --format requirements-txt -o requirements.txt >/dev/null 2>&1)

rm -rf "$STAGE" && mkdir -p "$STAGE/backend" "$STAGE/frontend" "$STAGE/desktop"
cp -r "$ROOT/backend/dndllm26" "$STAGE/backend/" && find "$STAGE" -name __pycache__ -type d -prune -exec rm -rf {} +
cp -r "$ROOT/frontend/dist" "$STAGE/frontend/dist"
cp "$ROOT/launcher.pyw" "$ROOT/updater.py" "$ROOT/requirements.txt" "$ROOT/requirements-voice.txt" "$ROOT/version.json" \
   "$ROOT/LICENSE" "$ROOT/NOTICE.md" "$STAGE/"
cp "$ROOT/desktop/setup.py" "$ROOT/desktop/tavernlight.ico" "$ROOT/desktop/tavernlight.png" "$STAGE/desktop/"

# The Python that goes along, from the Python project's own package. Stay on 3.13: the packages in a player's
# environment are made for it.
PY_VERSION=3.13.17
PY_SUM=dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5
PY_BOX="$OUT/python.$PY_VERSION.nupkg"
[ -f "$PY_BOX" ] || curl -fsSL -o "$PY_BOX" "https://api.nuget.org/v3-flatcontainer/python/$PY_VERSION/python.$PY_VERSION.nupkg"
echo "$PY_SUM  $PY_BOX" | sha256sum -c --quiet
rm -rf "$OUT/python" && mkdir -p "$OUT/python"
python3 - "$PY_BOX" "$OUT/python" <<'PYTHON'
import sys, zipfile
from pathlib import Path
box, into = zipfile.ZipFile(sys.argv[1]), Path(sys.argv[2])
for member in box.infolist():
    name = member.filename
    if name.startswith("tools/") and not member.is_dir() and not name.startswith(("tools/include/", "tools/libs/", "tools/Lib/test/")):
        target = into / name.removeprefix("tools/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(box.read(member))
PYTHON

(cd "$ROOT/desktop" && makensis -V2 -DVERSION="$VERSION" -DSTAGE="$STAGE" -DPYTHON="$OUT/python" installer.nsi)
mv "$ROOT/desktop/TavernlightSetup-$VERSION.exe" "$OUT/"
echo "Built $OUT/TavernlightSetup-$VERSION.exe"

#!/usr/bin/env bash
# Launch the hack-client pygame frontend against a hack2bridge engine.
#
# Expects HACK2_ENGINE to point at a compiled NetHack binary (or any other
# process that speaks the hack2bridge stdio protocol). If unset, defaults
# to the sibling nethack-protohack checkout's built binary.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

: "${HACK2_ENGINE:=$SCRIPT_DIR/../nethack-protohack/builddir/nethack}"
: "${HACK2_TILESET:=$SCRIPT_DIR/images/tilesets/duskhack16x-1-370.bmp}"
export HACK2_ENGINE HACK2_TILESET

if [ ! -x "$HACK2_ENGINE" ]; then
    echo "[run.sh] HACK2_ENGINE not found or not executable: $HACK2_ENGINE" >&2
    echo "[run.sh] Build it with: cd ../nethack-protohack && ninja -C builddir" >&2
    exit 1
fi

VENV_DIR="$SCRIPT_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "[run.sh] Creating venv at $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
    "$VENV_DIR/bin/pip" install --quiet -e "$SCRIPT_DIR[pygame]"
fi

exec "$VENV_DIR/bin/python" "$SCRIPT_DIR/pygame_frontend/main.py"

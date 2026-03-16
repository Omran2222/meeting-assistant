#!/bin/bash
# PhantomEar — Stealth Meeting AI Assistant Launcher
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"

# Activate venv (required for dependencies)
if [ -f "$DIR/venv/bin/activate" ]; then
    source "$DIR/venv/bin/activate"
else
    echo "ERROR: venv not found. Run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt" >&2
    exit 1
fi

cd "$DIR"

# Ensure PipeWire is running (needed for audio capture)
if ! pgrep -x pipewire > /dev/null 2>&1; then
    systemctl --user start pipewire.service 2>/dev/null || true
    sleep 0.5
fi

exec python3 main.py "$@"

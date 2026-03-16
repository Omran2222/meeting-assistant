#!/bin/bash
# PhantomEar — Stealth Meeting AI Assistant Launcher
DIR="$(cd "$(dirname "$0")" && pwd)"

# Activate venv if available (dev mode)
if [ -f "$DIR/venv/bin/activate" ]; then
    source "$DIR/venv/bin/activate"
fi

cd "$DIR"

# Ensure PipeWire is running
if ! pgrep -x pipewire > /dev/null 2>&1; then
    systemctl --user start pipewire.service 2>/dev/null
    sleep 0.5
fi

exec python3 main.py "$@"

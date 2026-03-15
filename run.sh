#!/bin/bash
# Meeting Assistant Launcher
DIR="$(cd "$(dirname "$0")" && pwd)"
source "$DIR/venv/bin/activate"
cd "$DIR"

# Ensure single instance: Kill existing meeting-assistant before launching new one
pkill -f "python3 main.py" 2>/dev/null
sleep 0.2

# Ensure PipeWire is running
if ! pgrep -x pipewire > /dev/null 2>&1; then
    systemctl --user start pipewire.service 2>/dev/null
    sleep 0.5
fi

exec python3 main.py "$@"

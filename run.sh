#!/bin/bash
# Borrows the Python environment from the music video sidecar.
cd "$(dirname "$0")" || exit 1

# If a breeder is already running, stop it first (only a breeder from this folder, nothing else).
for pid in $(pgrep -f "python server.py"); do
  if [ "$(readlink /proc/$pid/cwd)" = "$PWD" ]; then
    echo "Replacing the breeder that was already running."
    [ "$1" = "--check" ] && { echo "(check only: would stop $pid)"; exit; }
    kill "$pid"
    for _ in $(seq 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
    kill -0 "$pid" 2>/dev/null && kill -9 "$pid" && sleep 0.5
  fi
done
[ "$1" = "--check" ] && { echo "No breeder running."; exit; }
exec ../../t3/music-ttranscribe/sidecar/.venv/bin/python server.py

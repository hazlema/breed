#!/bin/bash
cd "$(dirname "$0")" || exit 1

# Prefer a standalone install. Keep the original shared environment working.
if [ -x .venv/bin/python ]; then
  python=.venv/bin/python
elif [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then
  python="$VIRTUAL_ENV/bin/python"
elif [ -x ../../t3/music-ttranscribe/sidecar/.venv/bin/python ]; then
  python=../../t3/music-ttranscribe/sidecar/.venv/bin/python
else
  python=python3
fi

# If a breeder is already running, stop it first (only a breeder from this folder, nothing else).
for pid in $(pgrep -f '(^|/)python3? server[.]py$'); do
  if [ "$(readlink /proc/$pid/cwd)" = "$PWD" ]; then
    [ "$1" = "--check" ] && { echo "(check only: would stop $pid)"; exit; }
    echo "Replacing the breeder that was already running."
    kill "$pid"
    for _ in $(seq 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
    kill -0 "$pid" 2>/dev/null && kill -9 "$pid" && sleep 0.5
  fi
done
[ "$1" = "--check" ] && { echo "No breeder running."; exit; }
exec "$python" server.py

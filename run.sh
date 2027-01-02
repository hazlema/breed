#!/bin/bash
cd -P "$(dirname "$0")" || exit 1

# Prefer a standalone install. Keep the original shared environment working.
if [ -x "${MOONGEN_HOME:-.}/.venv/bin/python" ]; then
  python="${MOONGEN_HOME:-.}/.venv/bin/python"
elif [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then
  python="$VIRTUAL_ENV/bin/python"
elif [ -x ../../t3/music-ttranscribe/sidecar/.venv/bin/python ]; then
  python=../../t3/music-ttranscribe/sidecar/.venv/bin/python
else
  python=python3
fi

# Only replace a MoonGen instance running from this folder.
for pid in $(pgrep -f '(^|/)python3? server[.]py$'); do
  if [ "$(readlink /proc/$pid/cwd)" = "$PWD" ]; then
    [ "$1" = "--check" ] && { echo "(check only: would stop $pid)"; exit; }
    echo "Replacing the running MoonGen server."
    kill "$pid"
    for _ in $(seq 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
    kill -0 "$pid" 2>/dev/null && kill -9 "$pid" && sleep 0.5
  fi
done
[ "$1" = "--check" ] && { echo "MoonGen is not running."; exit; }
exec "$python" server.py

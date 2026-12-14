#!/bin/sh
# Run the portrait editor from any directory. Do not change the caller's working directory.
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
export PYTHONDONTWRITEBYTECODE=1
entry=studio
if [ "${1:-}" = transcribe ]; then
    entry=transcribe
    shift
fi
if [ -n "${FISH_PYTHON:-}" ]; then
    exec "$FISH_PYTHON" "$root/scripts/journal_fx/$entry.py" "$@"
fi
if command -v uv >/dev/null 2>&1; then
    exec uv run --python 3.12 --script "$root/scripts/journal_fx/$entry.py" "$@"
fi
exec python3 "$root/scripts/journal_fx/$entry.py" "$@"

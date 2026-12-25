#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v python3.13 >/dev/null 2>&1; then
  echo "Install CPython 3.13 (python.org) and add python3.13 to PATH." >&2
  exit 1
fi
exec python3.13 run.py "$@"

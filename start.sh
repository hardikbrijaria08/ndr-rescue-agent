#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
PYTHON="${PYTHON:-python3}"
if [ ! -x .venv/bin/python ]; then
 "$PYTHON" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
 .venv/bin/python -m pip install -r requirements.txt
 cp requirements.txt .venv/installed.txt
fi
export RESCUE_SANDBOX=0
case "${1:-demo}" in
  demo) ;;
  test) exec .venv/bin/python -m unittest -v ;;
  sandbox|import)
    export RESCUE_SANDBOX=1
    if [ -z "${TMS_API_KEY:-}" ]; then
      read -rs -p "Sandbox API key (hidden): " TMS_API_KEY
      echo
      export TMS_API_KEY
    fi
    if [ "$1" = import ]; then exec .venv/bin/python import_stops.py "${2:?Provide path to old rescue.db}"; fi ;;
  *) echo "Use demo, test, sandbox or import"; exit 1 ;;
esac
exec .venv/bin/python server.py

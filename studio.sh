#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT=43127
LIBRARY="$(dirname "$ROOT")/PhiloForge-Library"
HOME_DIR="$ROOT/.scriptorium/studio"
NO_BROWSER=0
REBUILD=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port)
      PORT="$2"
      shift 2
      ;;
    --library)
      LIBRARY="$2"
      shift 2
      ;;
    --home)
      HOME_DIR="$2"
      shift 2
      ;;
    --no-browser)
      NO_BROWSER=1
      shift
      ;;
    --rebuild)
      REBUILD=1
      shift
      ;;
    -h|--help)
      echo "Usage: ./studio.sh [--port PORT] [--library PATH] [--home PATH] [--no-browser] [--rebuild]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

export PYTHONUTF8=1
cd "$ROOT"

PYTHON_BIN="${PYTHON:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

CLI_BIN="target/debug/scriptorium-cli"
if [[ "$REBUILD" -eq 1 || ! -f "$CLI_BIN" ]]; then
  cargo build --locked -p scriptorium-cli
fi

if [[ "$REBUILD" -eq 1 || ! -f "apps/studio/dist/index.html" ]]; then
  npm --prefix apps/studio ci --no-audit --no-fund
  npm --prefix apps/studio run build
fi

"$PYTHON_BIN" -c 'import pydantic, docx, httpx, matplotlib, pymupdf, typst, networkx' \
  || { echo "Install Python 3.12+ dependencies: $PYTHON_BIN -m pip install -r apps/host/requirements.txt" >&2; exit 1; }

ARGS=(-m apps.host.server --port "$PORT" --library "$LIBRARY" --home "$HOME_DIR")
if [[ "$NO_BROWSER" -eq 1 ]]; then
  ARGS+=(--no-browser)
fi

exec "$PYTHON_BIN" "${ARGS[@]}"

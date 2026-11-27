#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERRO] python3 não encontrado. Instale Python 3 ou execute install_ptbr.py no PC."
  exit 1
fi

python3 "$SCRIPT_DIR/install_ptbr.py" "$@"
sync 2>/dev/null || true

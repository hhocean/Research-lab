#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON="$ROOT/.venv/bin/python"
else
  PYTHON="${PYTHON:-python3}"
fi

echo "== environment =="
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit(f"Python >= 3.10 is required, found {sys.version.split()[0]}")
import pydantic
import researchos
print(f"python {sys.version.split()[0]}")
print(f"pydantic {pydantic.__version__}")
print(f"researchos {researchos.__version__}")
PY

echo "== lint =="
"$PYTHON" -m ruff check src tests

echo "== typecheck =="
"$PYTHON" -m mypy src/researchos

echo "== tests =="
"$PYTHON" -m pytest -q

echo "== doctor =="
"$PYTHON" -m researchos doctor --json >/dev/null

echo "verify: ok"

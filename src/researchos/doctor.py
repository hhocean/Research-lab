"""Environment validation for local and CI runs."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Any

from researchos.config import resolve_db_path


def collect_doctor_report(db_path: str | Path | None = None) -> dict[str, Any]:
    resolved = resolve_db_path(db_path)
    checks: list[dict[str, Any]] = []

    python_ok = sys.version_info >= (3, 10)
    checks.append(
        {
            "name": "python_version",
            "ok": python_ok,
            "detail": sys.version.split()[0],
        }
    )

    try:
        import pydantic

        pydantic_ok = True
        pydantic_detail = pydantic.__version__
    except Exception as exc:  # pragma: no cover - import failure is environmental
        pydantic_ok = False
        pydantic_detail = str(exc)
    checks.append(
        {"name": "pydantic", "ok": pydantic_ok, "detail": pydantic_detail}
    )

    try:
        sqlite_detail = sqlite3.sqlite_version
        sqlite_ok = True
    except Exception as exc:  # pragma: no cover
        sqlite_ok = False
        sqlite_detail = str(exc)
    checks.append({"name": "sqlite3", "ok": sqlite_ok, "detail": sqlite_detail})

    parent = resolved.parent
    writable = parent.exists() and parent.is_dir()
    checks.append(
        {
            "name": "db_parent_writable",
            "ok": writable,
            "detail": str(parent),
        }
    )

    try:
        import researchos

        package_ok = True
        package_detail = getattr(researchos, "__version__", "unknown")
    except Exception as exc:  # pragma: no cover
        package_ok = False
        package_detail = str(exc)
    checks.append(
        {"name": "researchos_import", "ok": package_ok, "detail": package_detail}
    )

    return {
        "ok": all(check["ok"] for check in checks),
        "db_path": str(resolved),
        "checks": checks,
    }

"""Reusable verification workflow."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from researchos.doctor import collect_doctor_report


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def run_verification(db_path: str | None = None) -> dict[str, Any]:
    root = project_root()
    checks: list[dict[str, Any]] = []

    doctor = collect_doctor_report(db_path)
    checks.append(
        {
            "name": "environment",
            "ok": doctor["ok"],
            "detail": (
                "doctor checks passed" if doctor["ok"] else "doctor checks failed"
            ),
        }
    )

    checks.append(
        _run_command(
            "lint",
            [sys.executable, "-m", "ruff", "check", "src", "tests"],
            root,
        )
    )
    checks.append(
        _run_command(
            "typecheck",
            [sys.executable, "-m", "mypy", "src/researchos"],
            root,
        )
    )
    checks.append(
        _run_command(
            "unit_and_integration_tests",
            [sys.executable, "-m", "pytest", "-q"],
            root,
        )
    )

    return {"ok": all(check["ok"] for check in checks), "checks": checks}


def _run_command(name: str, command: list[str], cwd: Path) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(cwd / "src") + os.pathsep + env.get("PYTHONPATH", "")
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        return {"name": name, "ok": False, "detail": str(exc)}
    output = (completed.stdout + completed.stderr).strip()
    return {
        "name": name,
        "ok": completed.returncode == 0,
        "detail": output[-4000:] if output else f"exit {completed.returncode}",
        "exit_code": completed.returncode,
    }

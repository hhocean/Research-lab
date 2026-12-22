from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def run_cli(db_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["RESEARCHOS_DB"] = str(db_path)
    return subprocess.run(
        [sys.executable, "-m", "researchos", "--db", str(db_path), *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def test_help_exits_zero() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "researchos", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "experiment" in completed.stdout
    assert "doctor" in completed.stdout
    assert "verify" in completed.stdout


def test_doctor_json(tmp_path: Path) -> None:
    completed = run_cli(tmp_path / "researchos.db", "doctor", "--json")
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    names = {check["name"] for check in payload["checks"]}
    assert "python_version" in names
    assert "pydantic" in names


def test_cli_create_get_list_and_status_workflow(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.db"
    created = run_cli(
        db_path,
        "experiment",
        "create",
        "--json",
        "--experiment-id",
        "agent-eval-001",
        "--hypothesis",
        "Structured memory improves task completion on multi-step tasks",
        "--task-name",
        "research_task_completion",
        "--dataset-version",
        "tasks-v1",
        "--model-name",
        "baseline-agent",
        "--parameters",
        '{"temperature": 0, "max_steps": 10}',
        "--random-seed",
        "7",
        "--code-revision",
        "abc1234",
    )
    assert created.returncode == 0, created.stderr
    created_payload = json.loads(created.stdout)
    assert created_payload["ok"] is True
    assert created_payload["experiment"]["status"] == "CREATED"

    fetched = run_cli(db_path, "experiment", "get", "--json", "agent-eval-001")
    assert fetched.returncode == 0, fetched.stderr
    fetched_payload = json.loads(fetched.stdout)
    assert fetched_payload["experiment"]["experiment_id"] == "agent-eval-001"
    assert fetched_payload["experiment"]["random_seed"] == 7

    listed = run_cli(db_path, "experiment", "list", "--json")
    assert listed.returncode == 0, listed.stderr
    listed_payload = json.loads(listed.stdout)
    assert listed_payload["count"] == 1

    running = run_cli(
        db_path, "experiment", "set-status", "--json", "agent-eval-001", "RUNNING"
    )
    assert running.returncode == 0, running.stderr
    assert json.loads(running.stdout)["experiment"]["status"] == "RUNNING"

    metrics = run_cli(
        db_path,
        "experiment",
        "set-metrics",
        "--json",
        "agent-eval-001",
        "--metrics",
        '{"success_rate": 0.81}',
    )
    assert metrics.returncode == 0, metrics.stderr

    completed = run_cli(
        db_path,
        "experiment",
        "set-status",
        "--json",
        "agent-eval-001",
        "COMPLETED",
    )
    assert completed.returncode == 0, completed.stderr
    final_record = json.loads(completed.stdout)["experiment"]
    assert final_record["status"] == "COMPLETED"
    assert final_record["metrics"]["success_rate"] == 0.81

    replay = run_cli(db_path, "experiment", "get", "--json", "agent-eval-001")
    replay_record = json.loads(replay.stdout)["experiment"]
    assert replay_record == final_record


def test_cli_duplicate_and_missing_errors(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.db"
    args = [
        "experiment",
        "create",
        "--json",
        "--experiment-id",
        "agent-eval-001",
        "--hypothesis",
        "Structured memory improves task completion on multi-step tasks",
        "--task-name",
        "research_task_completion",
        "--dataset-version",
        "tasks-v1",
        "--model-name",
        "baseline-agent",
    ]
    first = run_cli(db_path, *args)
    assert first.returncode == 0, first.stderr
    duplicate = run_cli(db_path, *args)
    assert duplicate.returncode == 1
    duplicate_payload = json.loads(duplicate.stdout)
    assert duplicate_payload["error"]["code"] == "DUPLICATE_EXPERIMENT_ID"

    missing = run_cli(db_path, "experiment", "get", "--json", "missing-id")
    assert missing.returncode == 1
    missing_payload = json.loads(missing.stdout)
    assert missing_payload["error"]["code"] == "EXPERIMENT_NOT_FOUND"


def test_cli_illegal_transition_is_deterministic(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.db"
    created = run_cli(
        db_path,
        "experiment",
        "create",
        "--json",
        "--experiment-id",
        "agent-eval-001",
        "--hypothesis",
        "Structured memory improves task completion on multi-step tasks",
        "--task-name",
        "research_task_completion",
        "--dataset-version",
        "tasks-v1",
        "--model-name",
        "baseline-agent",
    )
    assert created.returncode == 0, created.stderr
    illegal = run_cli(
        db_path,
        "experiment",
        "set-status",
        "--json",
        "agent-eval-001",
        "COMPLETED",
    )
    assert illegal.returncode == 1
    payload = json.loads(illegal.stdout)
    assert payload["error"]["code"] == "ILLEGAL_TRANSITION"
    loaded = run_cli(db_path, "experiment", "get", "--json", "agent-eval-001")
    assert json.loads(loaded.stdout)["experiment"]["status"] == "CREATED"

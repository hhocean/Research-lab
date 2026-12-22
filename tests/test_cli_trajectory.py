from __future__ import annotations

import json
from pathlib import Path

from tests.test_cli import run_cli
from tests.test_cli_eval import write_submission


def _create_running(db_path: Path, experiment_id: str, memory: str) -> None:
    created = run_cli(
        db_path,
        "experiment",
        "create",
        "--json",
        "--experiment-id",
        experiment_id,
        "--hypothesis",
        "Structured memory improves task completion on multi-step tasks",
        "--task-name",
        "cite-sources-001",
        "--dataset-version",
        "tasks-v1",
        "--model-name",
        "baseline-agent",
        "--parameters",
        json.dumps({"memory": memory}),
    )
    assert created.returncode == 0, created.stderr
    running = run_cli(
        db_path, "experiment", "set-status", "--json", experiment_id, "RUNNING"
    )
    assert running.returncode == 0, running.stderr


def test_cli_trajectory_and_compare_workflow(tmp_path: Path) -> None:
    db_path = tmp_path / "traj.db"
    loaded = run_cli(db_path, "dataset", "load-builtin", "--json")
    assert loaded.returncode == 0, loaded.stderr
    submission = write_submission(tmp_path / "submission.json")

    _create_running(db_path, "with-memory", "on")
    first = run_cli(
        db_path,
        "trajectory",
        "append",
        "--json",
        "with-memory",
        "--action",
        "read_source",
        "--observation",
        "Opened src-notes.",
        "--source-ids",
        "src-notes",
    )
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["step"]["step_index"] == 0

    listed = run_cli(db_path, "trajectory", "list", "--json", "with-memory")
    assert listed.returncode == 0, listed.stderr
    assert json.loads(listed.stdout)["summary"]["step_count"] == 1

    evaluated = run_cli(
        db_path,
        "experiment",
        "evaluate",
        "--json",
        "with-memory",
        "--submission",
        str(submission),
    )
    assert evaluated.returncode == 0, evaluated.stderr

    _create_running(db_path, "without-memory", "off")
    run_cli(
        db_path,
        "trajectory",
        "append",
        "--json",
        "without-memory",
        "--action",
        "read_source",
        "--observation",
        "Opened src-notes.",
        "--source-ids",
        "src-notes",
    )
    run_cli(
        db_path,
        "trajectory",
        "append",
        "--json",
        "without-memory",
        "--action",
        "read_source",
        "--observation",
        "Opened src-notes again.",
        "--source-ids",
        "src-notes",
    )
    evaluated_right = run_cli(
        db_path,
        "experiment",
        "evaluate",
        "--json",
        "without-memory",
        "--submission",
        str(submission),
    )
    assert evaluated_right.returncode == 0, evaluated_right.stderr

    compared = run_cli(
        db_path, "compare", "--json", "with-memory", "without-memory"
    )
    assert compared.returncode == 0, compared.stderr
    comparison = json.loads(compared.stdout)["comparison"]
    assert comparison["left"]["trajectory"]["step_count"] == 1
    assert comparison["right"]["trajectory"]["step_count"] == 2
    assert comparison["score_delta"] == 0.0


def test_cli_append_before_running_fails(tmp_path: Path) -> None:
    db_path = tmp_path / "traj.db"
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
        "cite-sources-001",
        "--dataset-version",
        "tasks-v1",
        "--model-name",
        "baseline-agent",
    )
    assert created.returncode == 0, created.stderr
    failed = run_cli(
        db_path,
        "trajectory",
        "append",
        "--json",
        "agent-eval-001",
        "--action",
        "read_source",
        "--observation",
        "Too early.",
    )
    assert failed.returncode == 1
    assert json.loads(failed.stdout)["error"]["code"] == "TRAJECTORY_STATE_ERROR"

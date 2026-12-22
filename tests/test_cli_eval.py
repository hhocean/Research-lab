from __future__ import annotations

import json
from pathlib import Path

from tests.test_cli import run_cli


def write_submission(path: Path, **overrides: object) -> Path:
    payload = {
        "task_id": "cite-sources-001",
        "conclusion": "Structured notes helped reuse prior evidence in this pilot.",
        "claims": [
            {
                "text": "Notes increased evidence reuse from 3 to 9 runs.",
                "source_ids": ["src-notes"],
            },
            {
                "text": "The pilot is too small to claim a general effect.",
                "source_ids": ["src-limits"],
            },
        ],
        "steps_used": 4,
    }
    payload.update(overrides)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_cli_dataset_task_and_evaluate_workflow(tmp_path: Path) -> None:
    db_path = tmp_path / "eval.db"
    loaded = run_cli(db_path, "dataset", "load-builtin", "--json")
    assert loaded.returncode == 0, loaded.stderr
    dataset = json.loads(loaded.stdout)["dataset"]
    assert dataset["version"] == "tasks-v1"

    listed = run_cli(db_path, "dataset", "list", "--json")
    assert json.loads(listed.stdout)["count"] == 1

    task = run_cli(
        db_path, "task", "get", "--json", "--dataset", "tasks-v1", "cite-sources-001"
    )
    assert task.returncode == 0, task.stderr
    assert json.loads(task.stdout)["task"]["max_steps"] == 8

    submission = write_submission(tmp_path / "submission.json")
    scored = run_cli(
        db_path,
        "evaluate",
        "--json",
        "--dataset",
        "tasks-v1",
        "--submission",
        str(submission),
    )
    assert scored.returncode == 0, scored.stderr
    report = json.loads(scored.stdout)["report"]
    assert report["passed"] is True
    assert report["metrics"]["score"] == 1.0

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
    running = run_cli(
        db_path, "experiment", "set-status", "--json", "agent-eval-001", "RUNNING"
    )
    assert running.returncode == 0, running.stderr
    evaluated = run_cli(
        db_path,
        "experiment",
        "evaluate",
        "--json",
        "agent-eval-001",
        "--submission",
        str(submission),
    )
    assert evaluated.returncode == 0, evaluated.stderr
    payload = json.loads(evaluated.stdout)
    assert payload["report"]["passed"] is True
    assert payload["experiment"]["metrics"]["score"] == 1.0

    replay = run_cli(db_path, "experiment", "get", "--json", "agent-eval-001")
    assert json.loads(replay.stdout)["experiment"]["metrics"]["score"] == 1.0


def test_cli_failing_submission_is_scored_not_crashed(tmp_path: Path) -> None:
    db_path = tmp_path / "eval.db"
    loaded = run_cli(db_path, "dataset", "load-builtin", "--json")
    assert loaded.returncode == 0, loaded.stderr
    submission = write_submission(
        tmp_path / "bad.json",
        conclusion="short",
        claims=[{"text": "No sources.", "source_ids": []}],
        steps_used=12,
    )
    scored = run_cli(
        db_path,
        "evaluate",
        "--json",
        "--dataset",
        "tasks-v1",
        "--submission",
        str(submission),
    )
    assert scored.returncode == 0, scored.stderr
    report = json.loads(scored.stdout)["report"]
    assert report["passed"] is False
    assert report["metrics"]["score"] < 1.0
    assert report["reasons"]

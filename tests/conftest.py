from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from researchos.experiment import Experiment
from researchos.store import SQLiteStore


def make_experiment(**overrides: object) -> Experiment:
    payload = {
        "experiment_id": "agent-eval-001",
        "hypothesis": "Structured memory improves task completion on multi-step tasks",
        "task_name": "research_task_completion",
        "dataset_version": "tasks-v1",
        "model_name": "baseline-agent",
        "parameters": {"temperature": 0, "max_steps": 10},
        "random_seed": 7,
        "code_revision": "abc1234",
        "created_at": datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc),
    }
    payload.update(overrides)
    return Experiment(**payload)


@pytest.fixture
def experiment() -> Experiment:
    return make_experiment()


@pytest.fixture
def store(tmp_path: Path) -> SQLiteStore:
    return SQLiteStore(tmp_path / "researchos.db")

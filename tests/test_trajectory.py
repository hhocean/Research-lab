from __future__ import annotations

import pytest
from tests.conftest import make_experiment

from researchos.errors import TrajectoryStateError, TrajectoryValidationError
from researchos.experiment import ExperimentStatus
from researchos.store import SQLiteStore
from researchos.trajectory import summarize_trajectory


def test_append_assigns_sequential_indexes(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    first = store.append_trajectory_step(
        "agent-eval-001",
        action="read_source",
        observation="Opened src-notes.",
        source_ids=["src-notes"],
    )
    second = store.append_trajectory_step(
        "agent-eval-001",
        action="read_source",
        observation="Opened src-limits.",
        source_ids=["src-limits"],
    )
    steps = store.list_trajectory("agent-eval-001")
    assert first.step_index == 0
    assert second.step_index == 1
    assert [step.step_index for step in steps] == [0, 1]
    summary = summarize_trajectory(steps)
    assert summary["step_count"] == 2
    assert summary["cited_source_ids"] == ["src-notes", "src-limits"]
    assert summary["repeated_action_count"] == 1


def test_cannot_append_unless_running(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    with pytest.raises(TrajectoryStateError) as exc_info:
        store.append_trajectory_step(
            "agent-eval-001",
            action="read_source",
            observation="Too early.",
        )
    assert exc_info.value.code == "TRAJECTORY_STATE_ERROR"
    assert store.list_trajectory("agent-eval-001") == []


def test_blank_action_is_rejected(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    with pytest.raises(TrajectoryValidationError):
        store.append_trajectory_step(
            "agent-eval-001",
            action="   ",
            observation="No action name.",
        )
    assert store.list_trajectory("agent-eval-001") == []


def test_completed_experiment_keeps_readable_trajectory(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    store.append_trajectory_step(
        "agent-eval-001",
        action="write_conclusion",
        observation="Drafted a sourced conclusion.",
        source_ids=["src-notes", "src-limits"],
    )
    store.persist_metrics("agent-eval-001", {"score": 1.0})
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.COMPLETED)
    steps = store.list_trajectory("agent-eval-001")
    assert len(steps) == 1
    with pytest.raises(TrajectoryStateError):
        store.append_trajectory_step(
            "agent-eval-001",
            action="rewrite",
            observation="Should be frozen.",
        )
    assert len(store.list_trajectory("agent-eval-001")) == 1

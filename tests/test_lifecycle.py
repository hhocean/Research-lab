from __future__ import annotations

import pytest
from tests.conftest import make_experiment

from researchos.errors import (
    ExperimentValidationError,
    IllegalTransitionError,
    MetricsStateError,
)
from researchos.experiment import ExperimentStatus
from researchos.lifecycle import allowed_targets, assert_transition
from researchos.store import SQLiteStore


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ExperimentStatus.CREATED, ExperimentStatus.RUNNING),
        (ExperimentStatus.CREATED, ExperimentStatus.FAILED),
        (ExperimentStatus.RUNNING, ExperimentStatus.COMPLETED),
        (ExperimentStatus.RUNNING, ExperimentStatus.FAILED),
    ],
)
def test_legal_transitions_are_accepted(
    current: ExperimentStatus, target: ExperimentStatus
) -> None:
    assert target in allowed_targets(current)
    assert_transition("agent-eval-001", current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ExperimentStatus.CREATED, ExperimentStatus.COMPLETED),
        (ExperimentStatus.CREATED, ExperimentStatus.CREATED),
        (ExperimentStatus.RUNNING, ExperimentStatus.CREATED),
        (ExperimentStatus.RUNNING, ExperimentStatus.RUNNING),
        (ExperimentStatus.COMPLETED, ExperimentStatus.RUNNING),
        (ExperimentStatus.FAILED, ExperimentStatus.RUNNING),
        (ExperimentStatus.COMPLETED, ExperimentStatus.FAILED),
    ],
)
def test_illegal_transitions_fail_deterministically(
    current: ExperimentStatus, target: ExperimentStatus
) -> None:
    with pytest.raises(IllegalTransitionError) as exc_info:
        assert_transition("agent-eval-001", current, target)
    assert exc_info.value.code == "ILLEGAL_TRANSITION"
    assert f"{current.value} -> {target.value}" in exc_info.value.message


def test_store_enforces_lifecycle_and_metrics(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    running = store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    assert running.status == ExperimentStatus.RUNNING

    with_metrics = store.persist_metrics("agent-eval-001", {"success_rate": 0.81})
    assert with_metrics.metrics["success_rate"] == pytest.approx(0.81)

    completed = store.update_lifecycle_state(
        "agent-eval-001", ExperimentStatus.COMPLETED
    )
    assert completed.status == ExperimentStatus.COMPLETED
    assert completed.metrics["success_rate"] == pytest.approx(0.81)

    with pytest.raises(IllegalTransitionError):
        store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)


def test_cannot_complete_without_metrics(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    with pytest.raises(ExperimentValidationError):
        store.update_lifecycle_state("agent-eval-001", ExperimentStatus.COMPLETED)
    loaded = store.get_experiment("agent-eval-001")
    assert loaded.status == ExperimentStatus.RUNNING
    assert loaded.metrics == {}


def test_metrics_rejected_while_created(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    with pytest.raises(MetricsStateError):
        store.persist_metrics("agent-eval-001", {"success_rate": 0.2})
    loaded = store.get_experiment("agent-eval-001")
    assert loaded.status == ExperimentStatus.CREATED
    assert loaded.metrics == {}

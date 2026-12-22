"""Deterministic comparison of two scored experiments."""

from __future__ import annotations

from typing import Any

from researchos.errors import ComparisonError
from researchos.experiment import Experiment
from researchos.store import SQLiteStore
from researchos.trajectory import TrajectoryStep, summarize_trajectory


def compare_experiments(
    store: SQLiteStore,
    left_id: str,
    right_id: str,
) -> dict[str, Any]:
    if left_id == right_id:
        raise ComparisonError("cannot compare an experiment with itself")
    left = store.get_experiment(left_id)
    right = store.get_experiment(right_id)
    _assert_comparable(left, right)
    left_steps = store.list_trajectory(left_id)
    right_steps = store.list_trajectory(right_id)
    metric_names = sorted(set(left.metrics) | set(right.metrics))
    deltas: dict[str, float | None] = {}
    for name in metric_names:
        if name in left.metrics and name in right.metrics:
            deltas[name] = right.metrics[name] - left.metrics[name]
        else:
            deltas[name] = None
    return {
        "left": _side(left, left_steps),
        "right": _side(right, right_steps),
        "same_task": True,
        "same_dataset": True,
        "metric_deltas_right_minus_left": deltas,
        "score_delta": deltas.get("score"),
    }


def _assert_comparable(left: Experiment, right: Experiment) -> None:
    if left.task_name != right.task_name:
        raise ComparisonError(
            "experiments must share task_name: "
            f"{left.task_name} != {right.task_name}"
        )
    if left.dataset_version != right.dataset_version:
        raise ComparisonError(
            "experiments must share dataset_version: "
            f"{left.dataset_version} != {right.dataset_version}"
        )
    if not left.metrics or not right.metrics:
        raise ComparisonError("both experiments must have persisted metrics")


def _side(experiment: Experiment, steps: list[TrajectoryStep]) -> dict[str, Any]:
    return {
        "experiment_id": experiment.experiment_id,
        "status": experiment.status.value,
        "model_name": experiment.model_name,
        "parameters": experiment.parameters,
        "metrics": experiment.metrics,
        "trajectory": summarize_trajectory(steps),
    }

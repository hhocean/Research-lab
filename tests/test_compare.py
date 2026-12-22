from __future__ import annotations

import pytest
from tests.conftest import make_experiment
from tests.test_evaluate import passing_submission

from researchos.builtin import BUILTIN_TASK_ID, builtin_tasks_v1
from researchos.compare import compare_experiments
from researchos.errors import ComparisonError
from researchos.evaluate import evaluate_experiment
from researchos.experiment import ExperimentStatus
from researchos.store import SQLiteStore


def _run_scored_experiment(
    store: SQLiteStore,
    experiment_id: str,
    *,
    memory: bool,
) -> None:
    store.create_experiment(
        make_experiment(
            experiment_id=experiment_id,
            task_name=BUILTIN_TASK_ID,
            dataset_version="tasks-v1",
            parameters={"memory": memory},
        )
    )
    store.update_lifecycle_state(experiment_id, ExperimentStatus.RUNNING)
    if memory:
        store.append_trajectory_step(
            experiment_id,
            action="read_source",
            observation="Read notes once and reused them.",
            source_ids=["src-notes"],
        )
        store.append_trajectory_step(
            experiment_id,
            action="read_source",
            observation="Read limits once.",
            source_ids=["src-limits"],
        )
    else:
        store.append_trajectory_step(
            experiment_id,
            action="read_source",
            observation="Read notes.",
            source_ids=["src-notes"],
        )
        store.append_trajectory_step(
            experiment_id,
            action="read_source",
            observation="Read notes again.",
            source_ids=["src-notes"],
        )
        store.append_trajectory_step(
            experiment_id,
            action="read_source",
            observation="Read limits.",
            source_ids=["src-limits"],
        )
    evaluate_experiment(store, experiment_id, passing_submission())
    store.update_lifecycle_state(experiment_id, ExperimentStatus.COMPLETED)


def test_compare_reports_metric_and_trajectory_deltas(store: SQLiteStore) -> None:
    store.register_dataset(builtin_tasks_v1())
    _run_scored_experiment(store, "with-memory", memory=True)
    _run_scored_experiment(store, "without-memory", memory=False)
    comparison = compare_experiments(store, "with-memory", "without-memory")
    assert comparison["same_task"] is True
    assert comparison["same_dataset"] is True
    assert comparison["score_delta"] == pytest.approx(0.0)
    assert comparison["left"]["trajectory"]["step_count"] == 2
    assert comparison["right"]["trajectory"]["step_count"] == 3
    assert comparison["right"]["trajectory"]["repeated_action_count"] == 2


def test_compare_requires_same_task(store: SQLiteStore) -> None:
    store.register_dataset(builtin_tasks_v1())
    _run_scored_experiment(store, "with-memory", memory=True)
    store.create_experiment(
        make_experiment(
            experiment_id="other-task",
            task_name="different-task",
            dataset_version="tasks-v1",
        )
    )
    store.update_lifecycle_state("other-task", ExperimentStatus.RUNNING)
    store.persist_metrics("other-task", {"score": 0.5})
    with pytest.raises(ComparisonError) as exc_info:
        compare_experiments(store, "with-memory", "other-task")
    assert exc_info.value.code == "COMPARISON_ERROR"


def test_compare_requires_metrics(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment(experiment_id="left"))
    store.create_experiment(make_experiment(experiment_id="right"))
    with pytest.raises(ComparisonError):
        compare_experiments(store, "left", "right")

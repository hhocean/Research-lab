from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from tests.conftest import make_experiment

from researchos.errors import (
    DuplicateExperimentError,
    ExperimentNotFoundError,
    ExperimentValidationError,
    IllegalTransitionError,
)
from researchos.experiment import Experiment, ExperimentStatus
from researchos.store import SQLiteStore


def test_create_get_and_list_round_trip(store: SQLiteStore) -> None:
    created = store.create_experiment(make_experiment())
    loaded = store.get_experiment("agent-eval-001")
    listed = store.list_experiments()

    assert loaded.canonical_json() == created.canonical_json()
    assert [item.experiment_id for item in listed] == ["agent-eval-001"]
    restored = Experiment.model_validate(json.loads(loaded.canonical_json()))
    assert restored.canonical_json() == loaded.canonical_json()


def test_duplicate_ids_are_rejected(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    with pytest.raises(DuplicateExperimentError) as exc_info:
        store.create_experiment(make_experiment(model_name="other-agent"))
    assert exc_info.value.code == "DUPLICATE_EXPERIMENT_ID"
    listed = store.list_experiments()
    assert len(listed) == 1
    assert listed[0].model_name == "baseline-agent"


def test_missing_records_raise(store: SQLiteStore) -> None:
    with pytest.raises(ExperimentNotFoundError) as exc_info:
        store.get_experiment("missing-id")
    assert exc_info.value.code == "EXPERIMENT_NOT_FOUND"


def test_list_order_is_reproducible(store: SQLiteStore) -> None:
    store.create_experiment(
        make_experiment(
            experiment_id="exp-b",
            created_at=make_experiment().created_at,
            updated_at=make_experiment().updated_at,
        )
    )
    store.create_experiment(make_experiment(experiment_id="exp-a"))
    first = [item.experiment_id for item in store.list_experiments()]
    second = [item.experiment_id for item in store.list_experiments()]
    assert first == ["exp-a", "exp-b"]
    assert first == second


def test_update_experiment_persists_parameter_changes(store: SQLiteStore) -> None:
    created = store.create_experiment(make_experiment())
    updated = store.update_experiment(
        created.model_copy(update={"parameters": {"temperature": 0.2}})
    )
    loaded = store.get_experiment("agent-eval-001")
    assert updated.parameters == {"temperature": 0.2}
    assert loaded.parameters == {"temperature": 0.2}
    assert loaded.created_at == created.created_at
    assert loaded.updated_at >= created.updated_at


def test_created_at_is_immutable(store: SQLiteStore) -> None:
    created = store.create_experiment(make_experiment())
    mutated = created.model_copy(
        update={"created_at": created.created_at.replace(year=2025)}
    )
    with pytest.raises(ExperimentValidationError):
        store.update_experiment(mutated)
    loaded = store.get_experiment("agent-eval-001")
    assert loaded.created_at == created.created_at


def test_metrics_persistence(store: SQLiteStore) -> None:
    store.create_experiment(make_experiment())
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    stored = store.persist_metrics(
        "agent-eval-001", {"success_rate": 0.77, "steps": 9.0}
    )
    loaded = store.get_experiment("agent-eval-001")
    assert stored.metrics == {"success_rate": 0.77, "steps": 9.0}
    assert loaded.metrics == stored.metrics


def test_failed_write_rolls_back(tmp_path: Path) -> None:
    class FailingStore(SQLiteStore):
        def _write_row(
            self,
            connection: sqlite3.Connection,
            experiment: Experiment,
            insert: bool,
        ) -> None:
            super()._write_row(connection, experiment, insert=insert)
            raise RuntimeError("forced write failure")

    db_path = tmp_path / "rollback.db"
    healthy = SQLiteStore(db_path)
    failing = FailingStore(db_path)
    with pytest.raises(RuntimeError, match="forced write failure"):
        failing.create_experiment(make_experiment())
    with pytest.raises(ExperimentNotFoundError):
        healthy.get_experiment("agent-eval-001")
    assert healthy.list_experiments() == []


def test_illegal_status_update_leaves_record_unchanged(store: SQLiteStore) -> None:
    created = store.create_experiment(make_experiment())
    with pytest.raises(IllegalTransitionError):
        store.update_lifecycle_state("agent-eval-001", ExperimentStatus.COMPLETED)
    loaded = store.get_experiment("agent-eval-001")
    assert loaded.canonical_json() == created.canonical_json()

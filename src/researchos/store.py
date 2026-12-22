"""SQLite persistence for experiment records."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timezone
from pathlib import Path

from pydantic import ValidationError

from researchos.dataset import DatasetVersion
from researchos.errors import (
    DatasetNotFoundError,
    DatasetValidationError,
    DatasetVersionConflictError,
    DuplicateExperimentError,
    ExperimentNotFoundError,
    ExperimentValidationError,
    StoreError,
    TrajectoryStateError,
    TrajectoryValidationError,
)
from researchos.experiment import Experiment, ExperimentStatus, utc_now
from researchos.lifecycle import assert_metrics_writable, assert_transition
from researchos.trajectory import TrajectoryStep

SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    experiment_id TEXT PRIMARY KEY NOT NULL,
    record_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_experiments_created
    ON experiments (created_at, experiment_id);
CREATE TABLE IF NOT EXISTS datasets (
    version TEXT PRIMARY KEY NOT NULL,
    record_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trajectory_steps (
    experiment_id TEXT NOT NULL,
    step_index INTEGER NOT NULL,
    record_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (experiment_id, step_index),
    FOREIGN KEY (experiment_id) REFERENCES experiments(experiment_id)
);
"""


class SQLiteStore:
    """Transactional SQLite store with canonical JSON records."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _initialize(self) -> None:
        try:
            with self._connect() as connection:
                connection.executescript(SCHEMA)
                connection.commit()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to initialize SQLite store: {exc}") from exc

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def create_experiment(self, experiment: Experiment) -> Experiment:
        record = self._validated(experiment)
        try:
            with self._transaction() as connection:
                try:
                    self._write_row(connection, record, insert=True)
                except sqlite3.IntegrityError as exc:
                    raise DuplicateExperimentError(record.experiment_id) from exc
        except DuplicateExperimentError:
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to create experiment: {exc}") from exc
        return self.get_experiment(record.experiment_id)

    def get_experiment(self, experiment_id: str) -> Experiment:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT record_json FROM experiments WHERE experiment_id = ?",
                    (experiment_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to read experiment: {exc}") from exc
        if row is None:
            raise ExperimentNotFoundError(experiment_id)
        return self._decode(row["record_json"])

    def list_experiments(self) -> list[Experiment]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT record_json FROM experiments
                    ORDER BY created_at ASC, experiment_id ASC
                    """
                ).fetchall()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to list experiments: {exc}") from exc
        return [self._decode(row["record_json"]) for row in rows]

    def update_experiment(self, experiment: Experiment) -> Experiment:
        record = self._validated(experiment)
        try:
            with self._transaction() as connection:
                current = self._get_locked(connection, record.experiment_id)
                if record.created_at != current.created_at:
                    raise ExperimentValidationError(
                        "created_at is immutable after the experiment is stored"
                    )
                if record.status != current.status:
                    assert_transition(
                        record.experiment_id, current.status, record.status
                    )
                updated = record.model_copy(update={"updated_at": utc_now()})
                updated = self._validated(updated)
                self._write_row(connection, updated, insert=False)
        except (ExperimentNotFoundError, ExperimentValidationError):
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to update experiment: {exc}") from exc
        return self.get_experiment(record.experiment_id)

    def update_lifecycle_state(
        self,
        experiment_id: str,
        status: ExperimentStatus | str,
        metrics: dict[str, float] | None = None,
    ) -> Experiment:
        target = ExperimentStatus(status)
        try:
            with self._transaction() as connection:
                current = self._get_locked(connection, experiment_id)
                assert_transition(experiment_id, current.status, target)
                updates: dict[str, object] = {
                    "status": target,
                    "updated_at": utc_now(),
                }
                if metrics is not None:
                    updates["metrics"] = metrics
                updated = self._validated(current.model_copy(update=updates))
                self._write_row(connection, updated, insert=False)
        except (ExperimentNotFoundError, ExperimentValidationError):
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to update lifecycle state: {exc}") from exc
        return self.get_experiment(experiment_id)

    def register_dataset(self, dataset: DatasetVersion) -> DatasetVersion:
        record = self._validated_dataset(dataset)
        try:
            with self._transaction() as connection:
                row = connection.execute(
                    "SELECT record_json, content_hash FROM datasets WHERE version = ?",
                    (record.version,),
                ).fetchone()
                if row is not None:
                    if row["content_hash"] == record.content_hash:
                        return self._decode_dataset(row["record_json"])
                    raise DatasetVersionConflictError(record.version)
                connection.execute(
                    """
                    INSERT INTO datasets (
                        version, record_json, content_hash, created_at
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        record.version,
                        record.canonical_json(),
                        record.content_hash,
                        record.created_at.isoformat(),
                    ),
                )
        except DatasetVersionConflictError:
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to register dataset: {exc}") from exc
        return self.get_dataset(record.version)

    def get_dataset(self, version: str) -> DatasetVersion:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT record_json FROM datasets WHERE version = ?",
                    (version,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to read dataset: {exc}") from exc
        if row is None:
            raise DatasetNotFoundError(version)
        return self._decode_dataset(row["record_json"])

    def list_datasets(self) -> list[DatasetVersion]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT record_json FROM datasets
                    ORDER BY created_at ASC, version ASC
                    """
                ).fetchall()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to list datasets: {exc}") from exc
        return [self._decode_dataset(row["record_json"]) for row in rows]

    def append_trajectory_step(
        self,
        experiment_id: str,
        action: str,
        observation: str,
        source_ids: list[str] | None = None,
    ) -> TrajectoryStep:
        try:
            with self._transaction() as connection:
                current = self._get_locked(connection, experiment_id)
                if current.status != ExperimentStatus.RUNNING:
                    raise TrajectoryStateError(
                        "trajectory steps can only be appended while RUNNING; "
                        f"{experiment_id} is {current.status.value}"
                    )
                row = connection.execute(
                    """
                    SELECT COALESCE(MAX(step_index), -1) AS max_index
                    FROM trajectory_steps WHERE experiment_id = ?
                    """,
                    (experiment_id,),
                ).fetchone()
                step_index = int(row["max_index"]) + 1
                try:
                    step = TrajectoryStep(
                        experiment_id=experiment_id,
                        step_index=step_index,
                        action=action,
                        observation=observation,
                        source_ids=source_ids or [],
                    )
                except Exception as exc:
                    raise TrajectoryValidationError(str(exc)) from exc
                connection.execute(
                    """
                    INSERT INTO trajectory_steps (
                        experiment_id, step_index, record_json, created_at
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        step.experiment_id,
                        step.step_index,
                        step.canonical_json(),
                        step.created_at.isoformat(),
                    ),
                )
        except (
            ExperimentNotFoundError,
            TrajectoryStateError,
            TrajectoryValidationError,
        ):
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to append trajectory step: {exc}") from exc
        steps = self.list_trajectory(experiment_id)
        return steps[-1]

    def list_trajectory(self, experiment_id: str) -> list[TrajectoryStep]:
        self.get_experiment(experiment_id)
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT record_json FROM trajectory_steps
                    WHERE experiment_id = ?
                    ORDER BY step_index ASC
                    """,
                    (experiment_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to list trajectory: {exc}") from exc
        return [self._decode_step(row["record_json"]) for row in rows]

    def persist_metrics(
        self, experiment_id: str, metrics: dict[str, float]
    ) -> Experiment:
        try:
            with self._transaction() as connection:
                current = self._get_locked(connection, experiment_id)
                assert_metrics_writable(current)
                updated = self._validated(
                    current.model_copy(
                        update={"metrics": metrics, "updated_at": utc_now()}
                    )
                )
                self._write_row(connection, updated, insert=False)
        except (ExperimentNotFoundError, ExperimentValidationError):
            raise
        except sqlite3.Error as exc:
            raise StoreError(f"Failed to persist metrics: {exc}") from exc
        return self.get_experiment(experiment_id)

    def _get_locked(
        self, connection: sqlite3.Connection, experiment_id: str
    ) -> Experiment:
        row = connection.execute(
            "SELECT record_json FROM experiments WHERE experiment_id = ?",
            (experiment_id,),
        ).fetchone()
        if row is None:
            raise ExperimentNotFoundError(experiment_id)
        return self._decode(row["record_json"])

    def _validated(self, experiment: Experiment) -> Experiment:
        try:
            return Experiment.model_validate(experiment.model_dump())
        except ValidationError as exc:
            raise ExperimentValidationError(str(exc)) from exc

    def _decode(self, record_json: str) -> Experiment:
        try:
            payload = json.loads(record_json)
            return Experiment.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise StoreError(f"Stored experiment record is corrupt: {exc}") from exc

    def _validated_dataset(self, dataset: DatasetVersion) -> DatasetVersion:
        try:
            return DatasetVersion.model_validate(dataset.model_dump())
        except ValidationError as exc:
            raise DatasetValidationError(str(exc)) from exc

    def _decode_dataset(self, record_json: str) -> DatasetVersion:
        try:
            payload = json.loads(record_json)
            return DatasetVersion.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise StoreError(f"Stored dataset record is corrupt: {exc}") from exc

    def _decode_step(self, record_json: str) -> TrajectoryStep:
        try:
            payload = json.loads(record_json)
            return TrajectoryStep.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise StoreError(f"Stored trajectory step is corrupt: {exc}") from exc

    def _write_row(
        self,
        connection: sqlite3.Connection,
        experiment: Experiment,
        insert: bool,
    ) -> None:
        values = self._row_values(experiment)
        if insert:
            connection.execute(
                """
                INSERT INTO experiments (
                    experiment_id, record_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                values,
            )
            return
        connection.execute(
            """
            UPDATE experiments
            SET record_json = ?, status = ?, created_at = ?, updated_at = ?
            WHERE experiment_id = ?
            """,
            (*values[1:], experiment.experiment_id),
        )

    def _row_values(self, experiment: Experiment) -> tuple[str, str, str, str, str]:
        return (
            experiment.experiment_id,
            experiment.canonical_json(),
            experiment.status.value,
            experiment.created_at.astimezone(timezone.utc).isoformat(),
            experiment.updated_at.astimezone(timezone.utc).isoformat(),
        )

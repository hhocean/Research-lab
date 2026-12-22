from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from tests.conftest import make_experiment

from researchos.experiment import Experiment, ExperimentStatus


def test_valid_experiment_defaults_to_created() -> None:
    experiment = make_experiment()
    assert experiment.status == ExperimentStatus.CREATED
    assert experiment.metrics == {}
    assert experiment.random_seed == 7
    assert experiment.code_revision == "abc1234"


def test_rejects_short_hypothesis() -> None:
    with pytest.raises(ValidationError):
        make_experiment(hypothesis="too short")


def test_rejects_unknown_fields() -> None:
    payload = make_experiment().model_dump()
    payload["notes"] = "not part of the contract"
    with pytest.raises(ValidationError):
        Experiment(**payload)


def test_rejects_blank_and_unstable_ids() -> None:
    with pytest.raises(ValidationError):
        make_experiment(experiment_id=" bad id")
    with pytest.raises(ValidationError):
        make_experiment(experiment_id="-starts-with-dash")


def test_rejects_naive_timestamps() -> None:
    with pytest.raises(ValidationError):
        make_experiment(created_at=datetime(2026, 12, 22, 8, 0))


def test_rejects_non_finite_metrics() -> None:
    with pytest.raises(ValidationError):
        make_experiment(metrics={"success_rate": float("nan")})
    with pytest.raises(ValidationError):
        make_experiment(
            status=ExperimentStatus.RUNNING,
            metrics={"success_rate": float("inf")},
        )


def test_created_cannot_carry_metrics() -> None:
    with pytest.raises(ValidationError):
        make_experiment(metrics={"success_rate": 0.5})


def test_completed_requires_metrics() -> None:
    with pytest.raises(ValidationError):
        make_experiment(status=ExperimentStatus.COMPLETED, metrics={})


def test_json_round_trip_preserves_canonical_record() -> None:
    experiment = make_experiment()
    restored = Experiment.model_validate(json.loads(experiment.canonical_json()))
    assert restored.canonical_json() == experiment.canonical_json()
    assert restored.created_at == datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc)


def test_parameters_must_be_json_serializable() -> None:
    with pytest.raises(ValidationError):
        make_experiment(parameters={"bad": {1, 2, 3}})

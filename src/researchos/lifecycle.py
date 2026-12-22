"""Explicit experiment lifecycle rules."""

from __future__ import annotations

from researchos.errors import IllegalTransitionError
from researchos.experiment import Experiment, ExperimentStatus

LEGAL_TRANSITIONS: dict[ExperimentStatus, frozenset[ExperimentStatus]] = {
    ExperimentStatus.CREATED: frozenset(
        {ExperimentStatus.RUNNING, ExperimentStatus.FAILED}
    ),
    ExperimentStatus.RUNNING: frozenset(
        {ExperimentStatus.COMPLETED, ExperimentStatus.FAILED}
    ),
    ExperimentStatus.COMPLETED: frozenset(),
    ExperimentStatus.FAILED: frozenset(),
}

METRICS_WRITABLE_STATES = frozenset(
    {ExperimentStatus.RUNNING, ExperimentStatus.COMPLETED}
)


def allowed_targets(status: ExperimentStatus) -> frozenset[ExperimentStatus]:
    return LEGAL_TRANSITIONS[status]


def assert_transition(
    experiment_id: str,
    current: ExperimentStatus,
    target: ExperimentStatus,
) -> None:
    if target not in LEGAL_TRANSITIONS[current]:
        raise IllegalTransitionError(experiment_id, current.value, target.value)


def assert_metrics_writable(experiment: Experiment) -> None:
    from researchos.errors import MetricsStateError

    if experiment.status not in METRICS_WRITABLE_STATES:
        raise MetricsStateError(
            "Metrics can only be persisted when status is RUNNING or COMPLETED; "
            f"{experiment.experiment_id} is {experiment.status.value}"
        )

"""Deterministic ResearchOS errors."""

from __future__ import annotations


class ResearchOSError(Exception):
    """Base error with a stable machine-readable code."""

    code = "RESEARCHOS_ERROR"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class ExperimentValidationError(ResearchOSError):
    code = "EXPERIMENT_VALIDATION_ERROR"


class IllegalTransitionError(ResearchOSError):
    code = "ILLEGAL_TRANSITION"

    def __init__(self, experiment_id: str, current: str, target: str) -> None:
        message = (
            f"Illegal lifecycle transition for {experiment_id}: "
            f"{current} -> {target}"
        )
        super().__init__(message)
        self.experiment_id = experiment_id
        self.current = current
        self.target = target


class DuplicateExperimentError(ResearchOSError):
    code = "DUPLICATE_EXPERIMENT_ID"

    def __init__(self, experiment_id: str) -> None:
        super().__init__(f"Experiment ID already exists: {experiment_id}")
        self.experiment_id = experiment_id


class ExperimentNotFoundError(ResearchOSError):
    code = "EXPERIMENT_NOT_FOUND"

    def __init__(self, experiment_id: str) -> None:
        super().__init__(f"Experiment not found: {experiment_id}")
        self.experiment_id = experiment_id


class StoreError(ResearchOSError):
    code = "STORE_ERROR"


class MetricsStateError(ResearchOSError):
    code = "METRICS_STATE_ERROR"

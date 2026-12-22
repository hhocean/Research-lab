"""Validated experiment records."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

EXPERIMENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class ExperimentStatus(str, Enum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def _require_json_object(value: dict[str, Any], field_name: str) -> dict[str, Any]:
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be JSON-serializable") from exc
    return value


class Experiment(BaseModel):
    """A validated, serializable record of one research experiment."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    experiment_id: str = Field(min_length=1, max_length=128)
    hypothesis: str = Field(min_length=10)
    task_name: str = Field(min_length=2)
    dataset_version: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    parameters: dict[str, Any] = Field(default_factory=dict)
    random_seed: int = Field(default=0, ge=0)
    code_revision: str = Field(default="unknown", min_length=1)
    status: ExperimentStatus = ExperimentStatus.CREATED
    metrics: dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("experiment_id")
    @classmethod
    def experiment_id_must_be_stable(cls, value: str) -> str:
        if not EXPERIMENT_ID_PATTERN.fullmatch(value):
            raise ValueError(
                "experiment_id must start with an alphanumeric character and "
                "contain only letters, digits, '.', '_' or '-'"
            )
        return value

    @field_validator(
        "hypothesis", "task_name", "dataset_version", "model_name", "code_revision"
    )
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value cannot be blank")
        return stripped

    @field_validator("parameters")
    @classmethod
    def parameters_must_be_json(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _require_json_object(value, "parameters")

    @field_validator("metrics")
    @classmethod
    def metrics_must_be_finite(cls, metrics: dict[str, float]) -> dict[str, float]:
        cleaned: dict[str, float] = {}
        for name, value in metrics.items():
            if not str(name).strip():
                raise ValueError("metric names cannot be empty")
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"metric '{name}' must be finite")
            cleaned[str(name)] = number
        return cleaned

    @field_validator("created_at", "updated_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        return _ensure_aware_utc(value)

    @model_validator(mode="after")
    def enforce_status_invariants(self) -> Experiment:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")
        if self.status == ExperimentStatus.CREATED and self.metrics:
            raise ValueError("CREATED experiments cannot carry metrics")
        if self.status == ExperimentStatus.COMPLETED and not self.metrics:
            raise ValueError("COMPLETED experiments must include metrics")
        return self

    def canonical_dict(self) -> dict[str, Any]:
        payload = self.model_dump(mode="json")
        payload["created_at"] = self.created_at.astimezone(timezone.utc).isoformat()
        payload["updated_at"] = self.updated_at.astimezone(timezone.utc).isoformat()
        return payload

    def canonical_json(self) -> str:
        return json.dumps(
            self.canonical_dict(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

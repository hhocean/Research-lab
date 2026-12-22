"""Agent trajectory steps recorded during a running experiment."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from researchos.dataset import canonical_dumps
from researchos.experiment import utc_now


class TrajectoryStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experiment_id: str = Field(min_length=1, max_length=128)
    step_index: int = Field(ge=0)
    action: str = Field(min_length=1)
    observation: str = Field(min_length=1)
    source_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("action", "observation")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value cannot be blank")
        return stripped

    @field_validator("source_ids")
    @classmethod
    def source_ids_must_be_clean(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for source_id in value:
            item = source_id.strip()
            if not item:
                raise ValueError("source_ids cannot contain blank values")
            cleaned.append(item)
        return cleaned

    @field_validator("created_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamps must be timezone-aware")
        return value.astimezone(timezone.utc)

    def canonical_dict(self) -> dict[str, Any]:
        payload = self.model_dump(mode="json")
        payload["created_at"] = self.created_at.astimezone(timezone.utc).isoformat()
        return payload

    def canonical_json(self) -> str:
        return canonical_dumps(self.canonical_dict())


def summarize_trajectory(steps: list[TrajectoryStep]) -> dict[str, Any]:
    cited: list[str] = []
    seen_actions: dict[str, int] = {}
    for step in steps:
        seen_actions[step.action] = seen_actions.get(step.action, 0) + 1
        for source_id in step.source_ids:
            if source_id not in cited:
                cited.append(source_id)
    repeated_actions = sum(count - 1 for count in seen_actions.values() if count > 1)
    return {
        "step_count": len(steps),
        "cited_source_ids": cited,
        "unique_source_count": len(cited),
        "repeated_action_count": repeated_actions,
        "actions": [step.action for step in steps],
    }


def parse_source_ids(raw: str | None) -> list[str]:
    if raw is None or raw.strip() == "":
        return []
    text = raw.strip()
    if text.startswith("["):
        payload = json.loads(text)
        if not isinstance(payload, list) or not all(
            isinstance(item, str) for item in payload
        ):
            raise ValueError("source_ids JSON must be a list of strings")
        return payload
    return [item.strip() for item in text.split(",") if item.strip()]

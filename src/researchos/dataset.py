"""Versioned research datasets and tasks."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from researchos.experiment import utc_now

DATASET_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
TASK_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def canonical_dumps(payload: Any) -> str:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def content_hash_for_tasks(tasks: list[dict[str, Any]]) -> str:
    encoded = canonical_dumps(tasks).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)

    @field_validator("source_id")
    @classmethod
    def source_id_must_be_stable(cls, value: str) -> str:
        if not TASK_ID_PATTERN.fullmatch(value):
            raise ValueError("source_id contains illegal characters")
        return value


class ResearchTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=2, max_length=128)
    prompt: str = Field(min_length=10)
    sources: list[Source] = Field(min_length=1)
    required_source_ids: list[str] = Field(min_length=1)
    max_steps: int = Field(default=8, ge=1, le=100)

    @field_validator("task_id")
    @classmethod
    def task_id_must_be_stable(cls, value: str) -> str:
        if not TASK_ID_PATTERN.fullmatch(value):
            raise ValueError("task_id contains illegal characters")
        return value

    @model_validator(mode="after")
    def required_sources_must_exist(self) -> ResearchTask:
        known = {source.source_id for source in self.sources}
        if len(known) != len(self.sources):
            raise ValueError("source_id values must be unique within a task")
        missing = [
            source_id
            for source_id in self.required_source_ids
            if source_id not in known
        ]
        if missing:
            raise ValueError(f"required sources are missing: {', '.join(missing)}")
        return self


class DatasetVersion(BaseModel):
    """An immutable, content-addressed snapshot of research tasks."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(min_length=2, max_length=128)
    version: str = Field(min_length=1, max_length=128)
    tasks: list[ResearchTask] = Field(min_length=1)
    content_hash: str = Field(min_length=64, max_length=64)
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("dataset_id", "version")
    @classmethod
    def ids_must_be_stable(cls, value: str) -> str:
        if not DATASET_VERSION_PATTERN.fullmatch(value):
            raise ValueError("dataset identifiers contain illegal characters")
        return value

    @model_validator(mode="after")
    def hash_must_match_tasks(self) -> DatasetVersion:
        task_ids = [task.task_id for task in self.tasks]
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("task_id values must be unique within a dataset")
        expected = content_hash_for_tasks(
            [task.model_dump(mode="json") for task in self.tasks]
        )
        if self.content_hash != expected:
            raise ValueError("content_hash does not match dataset tasks")
        return self

    def get_task(self, task_id: str) -> ResearchTask:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        from researchos.errors import TaskNotFoundError

        raise TaskNotFoundError(self.version, task_id)

    def canonical_dict(self) -> dict[str, Any]:
        payload = self.model_dump(mode="json")
        payload["created_at"] = self.created_at.astimezone(timezone.utc).isoformat()
        return payload

    def canonical_json(self) -> str:
        return canonical_dumps(self.canonical_dict())


def build_dataset(
    dataset_id: str,
    version: str,
    tasks: list[ResearchTask] | list[dict[str, Any]],
) -> DatasetVersion:
    parsed = [
        task if isinstance(task, ResearchTask) else ResearchTask.model_validate(task)
        for task in tasks
    ]
    digest = content_hash_for_tasks([task.model_dump(mode="json") for task in parsed])
    return DatasetVersion(
        dataset_id=dataset_id,
        version=version,
        tasks=parsed,
        content_hash=digest,
    )

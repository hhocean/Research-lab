from __future__ import annotations

import pytest
from pydantic import ValidationError

from researchos.builtin import BUILTIN_TASK_ID, builtin_tasks_v1
from researchos.dataset import ResearchTask, Source, build_dataset
from researchos.errors import DatasetVersionConflictError
from researchos.store import SQLiteStore


def test_builtin_dataset_hash_is_stable() -> None:
    first = builtin_tasks_v1()
    second = builtin_tasks_v1()
    assert first.content_hash == second.content_hash
    assert first.version == "tasks-v1"
    assert first.get_task(BUILTIN_TASK_ID).required_source_ids == [
        "src-notes",
        "src-limits",
    ]


def test_dataset_rejects_missing_required_source() -> None:
    with pytest.raises(ValidationError):
        ResearchTask(
            task_id="bad-task",
            prompt="This prompt is long enough to pass.",
            sources=[
                Source(source_id="src-a", title="A", content="Evidence A"),
            ],
            required_source_ids=["src-missing"],
        )


def test_register_get_and_list_dataset(store: SQLiteStore) -> None:
    registered = store.register_dataset(builtin_tasks_v1())
    loaded = store.get_dataset("tasks-v1")
    listed = store.list_datasets()
    assert loaded.content_hash == registered.content_hash
    assert [item.version for item in listed] == ["tasks-v1"]


def test_same_dataset_version_is_idempotent(store: SQLiteStore) -> None:
    first = store.register_dataset(builtin_tasks_v1())
    second = store.register_dataset(builtin_tasks_v1())
    assert first.content_hash == second.content_hash
    assert len(store.list_datasets()) == 1


def test_dataset_version_conflict_is_rejected(store: SQLiteStore) -> None:
    store.register_dataset(builtin_tasks_v1())
    changed = build_dataset(
        "research-tasks",
        "tasks-v1",
        [
            {
                "task_id": "cite-sources-001",
                "prompt": "A different prompt that is long enough.",
                "sources": [
                    {
                        "source_id": "src-notes",
                        "title": "Changed",
                        "content": "Different evidence.",
                    }
                ],
                "required_source_ids": ["src-notes"],
                "max_steps": 8,
            }
        ],
    )
    with pytest.raises(DatasetVersionConflictError) as exc_info:
        store.register_dataset(changed)
    assert exc_info.value.code == "DATASET_VERSION_CONFLICT"
    assert store.get_dataset("tasks-v1").content_hash == builtin_tasks_v1().content_hash

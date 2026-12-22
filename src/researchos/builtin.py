"""Built-in minimal research dataset for the first measurable task."""

from __future__ import annotations

from researchos.dataset import DatasetVersion, ResearchTask, Source, build_dataset

BUILTIN_DATASET_ID = "research-tasks"
BUILTIN_DATASET_VERSION = "tasks-v1"
BUILTIN_TASK_ID = "cite-sources-001"


def builtin_tasks_v1() -> DatasetVersion:
    task = ResearchTask(
        task_id=BUILTIN_TASK_ID,
        prompt=(
            "Using only the provided sources, decide whether structured notes "
            "help an agent finish a multi-step research task. State a conclusion "
            "and support every claim with source IDs."
        ),
        sources=[
            Source(
                source_id="src-notes",
                title="Lab note on structured notes",
                content=(
                    "In a 12-run pilot, agents with structured notes reused prior "
                    "evidence in 9 runs. Agents without notes reused prior evidence "
                    "in 3 runs."
                ),
            ),
            Source(
                source_id="src-limits",
                title="Lab note on limits",
                content=(
                    "The same pilot used one short task and one model. The result "
                    "does not establish a general effect across research domains."
                ),
            ),
        ],
        required_source_ids=["src-notes", "src-limits"],
        max_steps=8,
    )
    return build_dataset(BUILTIN_DATASET_ID, BUILTIN_DATASET_VERSION, [task])

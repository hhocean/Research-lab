"""Deterministic scoring for the minimal research task."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from researchos.dataset import DatasetVersion, ResearchTask
from researchos.errors import EvaluationError
from researchos.experiment import Experiment
from researchos.store import SQLiteStore


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    source_ids: list[str] = Field(default_factory=list)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=2)
    conclusion: str = ""
    claims: list[Claim] = Field(default_factory=list)
    steps_used: int = Field(ge=0)

    @field_validator("conclusion")
    @classmethod
    def strip_conclusion(cls, value: str) -> str:
        return value.strip()


class ScoreReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version: str
    task_id: str
    metrics: dict[str, float]
    passed: bool
    reasons: list[str]


def score_submission(
    dataset: DatasetVersion,
    submission: Submission,
) -> ScoreReport:
    task = dataset.get_task(submission.task_id)
    return score_task(dataset.version, task, submission)


def score_task(
    dataset_version: str,
    task: ResearchTask,
    submission: Submission,
) -> ScoreReport:
    if submission.task_id != task.task_id:
        raise EvaluationError(
            f"submission task_id {submission.task_id} does not match {task.task_id}"
        )

    known_sources = {source.source_id for source in task.sources}
    cited_sources = {
        source_id for claim in submission.claims for source_id in claim.source_ids
    }
    reasons: list[str] = []

    has_conclusion = 1.0 if len(submission.conclusion) >= 10 else 0.0
    if has_conclusion == 0.0:
        reasons.append("conclusion is missing or shorter than 10 characters")

    cites_required = (
        1.0
        if set(task.required_source_ids).issubset(cited_sources)
        else 0.0
    )
    if cites_required == 0.0:
        missing = sorted(set(task.required_source_ids) - cited_sources)
        reasons.append("required sources not cited: " + ", ".join(missing))

    claims_sourced = 1.0
    if not submission.claims:
        claims_sourced = 0.0
        reasons.append("submission contains no claims")
    else:
        for index, claim in enumerate(submission.claims, start=1):
            if not claim.source_ids:
                claims_sourced = 0.0
                reasons.append(f"claim {index} has no source_ids")
                continue
            unknown = [
                source_id
                for source_id in claim.source_ids
                if source_id not in known_sources
            ]
            if unknown:
                claims_sourced = 0.0
                reasons.append(
                    f"claim {index} cites unknown sources: {', '.join(unknown)}"
                )

    within_budget = 1.0 if submission.steps_used <= task.max_steps else 0.0
    if within_budget == 0.0:
        reasons.append(
            f"steps_used {submission.steps_used} exceeds max_steps {task.max_steps}"
        )

    metrics = {
        "has_conclusion": has_conclusion,
        "cites_required_sources": cites_required,
        "claims_are_sourced": claims_sourced,
        "within_step_budget": within_budget,
    }
    metrics["score"] = sum(metrics.values()) / 4.0
    passed = all(value == 1.0 for key, value in metrics.items() if key != "score")
    return ScoreReport(
        dataset_version=dataset_version,
        task_id=task.task_id,
        metrics=metrics,
        passed=passed,
        reasons=reasons,
    )


def evaluate_experiment(
    store: SQLiteStore,
    experiment_id: str,
    submission: Submission,
) -> tuple[Experiment, ScoreReport]:
    experiment = store.get_experiment(experiment_id)
    if submission.task_id != experiment.task_name:
        raise EvaluationError(
            "submission task_id must match the experiment task_name "
            f"({experiment.task_name})"
        )
    dataset = store.get_dataset(experiment.dataset_version)
    report = score_submission(dataset, submission)
    updated = store.persist_metrics(experiment_id, report.metrics)
    return updated, report

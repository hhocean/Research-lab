from __future__ import annotations

import pytest
from tests.conftest import make_experiment

from researchos.builtin import BUILTIN_TASK_ID, builtin_tasks_v1
from researchos.errors import EvaluationError
from researchos.evaluate import Claim, Submission, evaluate_experiment, score_submission
from researchos.experiment import ExperimentStatus
from researchos.store import SQLiteStore


def passing_submission() -> Submission:
    return Submission(
        task_id=BUILTIN_TASK_ID,
        conclusion="Structured notes helped reuse prior evidence in this pilot.",
        claims=[
            Claim(
                text="Notes increased evidence reuse from 3 to 9 runs.",
                source_ids=["src-notes"],
            ),
            Claim(
                text="The pilot is too small to claim a general effect.",
                source_ids=["src-limits"],
            ),
        ],
        steps_used=4,
    )


def test_passing_submission_scores_one() -> None:
    report = score_submission(builtin_tasks_v1(), passing_submission())
    assert report.passed is True
    assert report.metrics["score"] == pytest.approx(1.0)
    assert report.reasons == []


def test_missing_required_citation_fails() -> None:
    submission = passing_submission()
    submission = submission.model_copy(
        update={
            "claims": [
                Claim(text="Notes helped.", source_ids=["src-notes"]),
            ]
        }
    )
    report = score_submission(builtin_tasks_v1(), submission)
    assert report.passed is False
    assert report.metrics["cites_required_sources"] == 0.0
    assert any("src-limits" in reason for reason in report.reasons)


def test_unsourced_claim_fails() -> None:
    submission = passing_submission().model_copy(
        update={
            "claims": [
                Claim(text="Notes helped.", source_ids=["src-notes"]),
                Claim(text="This claim has no source.", source_ids=[]),
                Claim(text="Limits exist.", source_ids=["src-limits"]),
            ]
        }
    )
    report = score_submission(builtin_tasks_v1(), submission)
    assert report.metrics["claims_are_sourced"] == 0.0
    assert report.passed is False


def test_step_budget_is_enforced() -> None:
    submission = passing_submission().model_copy(update={"steps_used": 9})
    report = score_submission(builtin_tasks_v1(), submission)
    assert report.metrics["within_step_budget"] == 0.0
    assert report.passed is False


def test_evaluate_experiment_persists_metrics(store: SQLiteStore) -> None:
    store.register_dataset(builtin_tasks_v1())
    store.create_experiment(
        make_experiment(task_name=BUILTIN_TASK_ID, dataset_version="tasks-v1")
    )
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    experiment, report = evaluate_experiment(
        store, "agent-eval-001", passing_submission()
    )
    assert report.passed is True
    assert experiment.metrics["score"] == pytest.approx(1.0)
    loaded = store.get_experiment("agent-eval-001")
    assert loaded.metrics == experiment.metrics


def test_evaluate_rejects_task_mismatch(store: SQLiteStore) -> None:
    store.register_dataset(builtin_tasks_v1())
    store.create_experiment(make_experiment(dataset_version="tasks-v1"))
    store.update_lifecycle_state("agent-eval-001", ExperimentStatus.RUNNING)
    with pytest.raises(EvaluationError):
        evaluate_experiment(store, "agent-eval-001", passing_submission())

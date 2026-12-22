"""Command-line interface for ResearchOS."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from researchos.builtin import builtin_tasks_v1
from researchos.compare import compare_experiments
from researchos.config import resolve_db_path
from researchos.dataset import DatasetVersion, build_dataset
from researchos.doctor import collect_doctor_report
from researchos.errors import ResearchOSError
from researchos.evaluate import Submission, evaluate_experiment, score_submission
from researchos.experiment import Experiment, ExperimentStatus
from researchos.store import SQLiteStore
from researchos.trajectory import parse_source_ids, summarize_trajectory
from researchos.verify import run_verification


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = dispatch(args)
    except ResearchOSError as exc:
        return emit_error(args, exc.code, exc.message, exit_code=1)
    except ValidationError as exc:
        return emit_error(args, "VALIDATION_ERROR", str(exc), exit_code=1)
    except json.JSONDecodeError as exc:
        return emit_error(args, "INVALID_JSON", str(exc), exit_code=1)
    except BrokenPipeError:
        return 1
    if payload is None:
        parser.print_help()
        return 2
    emit_success(args, payload)
    if args.command == "verify" and not payload.get("ok", False):
        return 1
    if args.command == "doctor" and not payload.get("ok", False):
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="researchos",
        description="ResearchOS experiment management and reproducibility CLI.",
    )
    parser.add_argument(
        "--db",
        help="SQLite database path. Defaults to $RESEARCHOS_DB or ./researchos.db.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON.",
    )

    subparsers = parser.add_subparsers(dest="command")

    doctor = subparsers.add_parser("doctor", help="Validate the local environment.")
    doctor.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )

    verify = subparsers.add_parser(
        "verify", help="Run the ResearchOS verification workflow."
    )
    verify.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )

    experiment = subparsers.add_parser(
        "experiment", help="Create, retrieve, list, and update experiments."
    )
    experiment_sub = experiment.add_subparsers(dest="experiment_command")

    create = experiment_sub.add_parser("create", help="Create an experiment.")
    create.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    create.add_argument("--experiment-id", help="Stable unique experiment ID.")
    create.add_argument("--hypothesis", required=True)
    create.add_argument("--task-name", required=True)
    create.add_argument("--dataset-version", required=True)
    create.add_argument("--model-name", required=True)
    create.add_argument("--parameters", default="{}", help="JSON object.")
    create.add_argument("--random-seed", type=int, default=0)
    create.add_argument("--code-revision", default="unknown")

    get_parser = experiment_sub.add_parser("get", help="Retrieve one experiment.")
    get_parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    get_parser.add_argument("experiment_id")

    list_parser = experiment_sub.add_parser("list", help="List stored experiments.")
    list_parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )

    status_parser = experiment_sub.add_parser(
        "set-status", help="Update an experiment lifecycle state."
    )
    status_parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    status_parser.add_argument("experiment_id")
    status_parser.add_argument(
        "status", choices=[item.value for item in ExperimentStatus]
    )
    status_parser.add_argument(
        "--metrics", help="Optional JSON object of metrics for COMPLETED."
    )

    metrics_parser = experiment_sub.add_parser(
        "set-metrics", help="Persist metrics for a stored experiment."
    )
    metrics_parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    metrics_parser.add_argument("experiment_id")
    metrics_parser.add_argument("--metrics", required=True, help="JSON object.")

    evaluate_parser = experiment_sub.add_parser(
        "evaluate", help="Score a submission and persist metrics."
    )
    evaluate_parser.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    evaluate_parser.add_argument("experiment_id")
    evaluate_parser.add_argument(
        "--submission", required=True, help="Path to a submission JSON file."
    )

    dataset = subparsers.add_parser(
        "dataset", help="Register and inspect versioned research datasets."
    )
    dataset_sub = dataset.add_subparsers(dest="dataset_command")

    load_builtin = dataset_sub.add_parser(
        "load-builtin", help="Register the built-in tasks-v1 dataset."
    )
    load_builtin.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )

    dataset_get = dataset_sub.add_parser("get", help="Retrieve one dataset version.")
    dataset_get.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    dataset_get.add_argument("version")

    dataset_list = dataset_sub.add_parser("list", help="List registered datasets.")
    dataset_list.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )

    dataset_register = dataset_sub.add_parser(
        "register", help="Register a dataset from a JSON file."
    )
    dataset_register.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    dataset_register.add_argument("--file", required=True)

    task = subparsers.add_parser("task", help="Inspect tasks inside a dataset.")
    task_sub = task.add_subparsers(dest="task_command")
    task_get = task_sub.add_parser("get", help="Retrieve one task.")
    task_get.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    task_get.add_argument("--dataset", required=True)
    task_get.add_argument("task_id")

    evaluate = subparsers.add_parser(
        "evaluate", help="Score a submission against a registered dataset."
    )
    evaluate.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    evaluate.add_argument("--dataset", required=True)
    evaluate.add_argument("--submission", required=True)

    trajectory = subparsers.add_parser(
        "trajectory", help="Append and list experiment trajectory steps."
    )
    trajectory_sub = trajectory.add_subparsers(dest="trajectory_command")
    append_step = trajectory_sub.add_parser(
        "append", help="Append one step to a RUNNING experiment."
    )
    append_step.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    append_step.add_argument("experiment_id")
    append_step.add_argument("--action", required=True)
    append_step.add_argument("--observation", required=True)
    append_step.add_argument(
        "--source-ids",
        default="",
        help="Comma-separated source IDs or a JSON list.",
    )

    list_steps = trajectory_sub.add_parser(
        "list", help="List trajectory steps for an experiment."
    )
    list_steps.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    list_steps.add_argument("experiment_id")

    compare = subparsers.add_parser(
        "compare", help="Compare two scored experiments on the same task."
    )
    compare.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    compare.add_argument("left_id")
    compare.add_argument("right_id")

    return parser


def dispatch(args: argparse.Namespace) -> dict[str, Any] | None:
    json_flag = bool(getattr(args, "json", False))
    args.json = json_flag

    if args.command is None:
        return None
    if args.command == "doctor":
        return collect_doctor_report(args.db)
    if args.command == "verify":
        return run_verification(args.db)
    if args.command == "experiment":
        if not args.experiment_command:
            raise ResearchOSError("Missing experiment subcommand")
        store = SQLiteStore(resolve_db_path(args.db))
        if args.experiment_command == "create":
            return {"ok": True, "experiment": create_from_args(store, args)}
        if args.experiment_command == "get":
            experiment = store.get_experiment(args.experiment_id)
            return {"ok": True, "experiment": experiment.canonical_dict()}
        if args.experiment_command == "list":
            experiments = [item.canonical_dict() for item in store.list_experiments()]
            return {"ok": True, "experiments": experiments, "count": len(experiments)}
        if args.experiment_command == "set-status":
            metrics = json.loads(args.metrics) if args.metrics else None
            experiment = store.update_lifecycle_state(
                args.experiment_id, args.status, metrics=metrics
            )
            return {"ok": True, "experiment": experiment.canonical_dict()}
        if args.experiment_command == "set-metrics":
            metrics = json.loads(args.metrics)
            experiment = store.persist_metrics(args.experiment_id, metrics)
            return {"ok": True, "experiment": experiment.canonical_dict()}
        if args.experiment_command == "evaluate":
            submission = load_submission(args.submission)
            experiment, report = evaluate_experiment(
                store, args.experiment_id, submission
            )
            return {
                "ok": True,
                "experiment": experiment.canonical_dict(),
                "report": report.model_dump(mode="json"),
            }
        raise ResearchOSError(
            f"Unknown experiment subcommand: {args.experiment_command}"
        )
    if args.command == "dataset":
        if not args.dataset_command:
            raise ResearchOSError("Missing dataset subcommand")
        store = SQLiteStore(resolve_db_path(args.db))
        if args.dataset_command == "load-builtin":
            dataset = store.register_dataset(builtin_tasks_v1())
            return {"ok": True, "dataset": dataset.canonical_dict()}
        if args.dataset_command == "get":
            dataset = store.get_dataset(args.version)
            return {"ok": True, "dataset": dataset.canonical_dict()}
        if args.dataset_command == "list":
            datasets = [item.canonical_dict() for item in store.list_datasets()]
            return {"ok": True, "datasets": datasets, "count": len(datasets)}
        if args.dataset_command == "register":
            dataset = store.register_dataset(load_dataset_file(args.file))
            return {"ok": True, "dataset": dataset.canonical_dict()}
        raise ResearchOSError(f"Unknown dataset subcommand: {args.dataset_command}")
    if args.command == "task":
        if args.task_command != "get":
            raise ResearchOSError("Missing task subcommand")
        store = SQLiteStore(resolve_db_path(args.db))
        dataset = store.get_dataset(args.dataset)
        task = dataset.get_task(args.task_id)
        return {"ok": True, "task": task.model_dump(mode="json")}
    if args.command == "evaluate":
        store = SQLiteStore(resolve_db_path(args.db))
        dataset = store.get_dataset(args.dataset)
        report = score_submission(dataset, load_submission(args.submission))
        return {"ok": True, "report": report.model_dump(mode="json")}
    if args.command == "trajectory":
        if not args.trajectory_command:
            raise ResearchOSError("Missing trajectory subcommand")
        store = SQLiteStore(resolve_db_path(args.db))
        if args.trajectory_command == "append":
            try:
                source_ids = parse_source_ids(args.source_ids)
            except ValueError as exc:
                raise ResearchOSError(str(exc)) from exc
            step = store.append_trajectory_step(
                args.experiment_id,
                action=args.action,
                observation=args.observation,
                source_ids=source_ids,
            )
            return {"ok": True, "step": step.canonical_dict()}
        if args.trajectory_command == "list":
            steps = store.list_trajectory(args.experiment_id)
            return {
                "ok": True,
                "experiment_id": args.experiment_id,
                "steps": [step.canonical_dict() for step in steps],
                "summary": summarize_trajectory(steps),
            }
        raise ResearchOSError(
            f"Unknown trajectory subcommand: {args.trajectory_command}"
        )
    if args.command == "compare":
        store = SQLiteStore(resolve_db_path(args.db))
        comparison = compare_experiments(store, args.left_id, args.right_id)
        return {"ok": True, "comparison": comparison}
    raise ResearchOSError(f"Unknown command: {args.command}")


def load_submission(path: str) -> Submission:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return Submission.model_validate(payload)


def load_dataset_file(path: str) -> DatasetVersion:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if "content_hash" in payload:
        return DatasetVersion.model_validate(payload)
    return build_dataset(payload["dataset_id"], payload["version"], payload["tasks"])


def create_from_args(store: SQLiteStore, args: argparse.Namespace) -> dict[str, Any]:
    experiment_id = args.experiment_id or f"exp-{uuid.uuid4().hex[:12]}"
    parameters = json.loads(args.parameters)
    if not isinstance(parameters, dict):
        raise ResearchOSError("parameters must be a JSON object")
    experiment = Experiment(
        experiment_id=experiment_id,
        hypothesis=args.hypothesis,
        task_name=args.task_name,
        dataset_version=args.dataset_version,
        model_name=args.model_name,
        parameters=parameters,
        random_seed=args.random_seed,
        code_revision=args.code_revision,
    )
    stored = store.create_experiment(experiment)
    return stored.canonical_dict()


def emit_success(args: argparse.Namespace, payload: dict[str, Any]) -> None:
    if args.json:
        json.dump(payload, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return
    command = args.command
    if command == "doctor":
        status = "ok" if payload["ok"] else "failed"
        print(f"doctor: {status}")
        print(f"db_path: {payload['db_path']}")
        for check in payload["checks"]:
            mark = "ok" if check["ok"] else "fail"
            print(f"- {check['name']}: {mark} ({check['detail']})")
        return
    if command == "verify":
        status = "ok" if payload["ok"] else "failed"
        print(f"verify: {status}")
        for check in payload["checks"]:
            mark = "ok" if check["ok"] else "fail"
            print(f"- {check['name']}: {mark}")
            if check.get("detail"):
                print(f"  {check['detail']}")
        return
    if command == "trajectory" and args.trajectory_command == "list":
        summary = payload["summary"]
        print(
            f"{summary['step_count']} step(s), "
            f"{summary['unique_source_count']} source(s)"
        )
        for step in payload["steps"]:
            print(f"{step['step_index']}\t{step['action']}\t{step['observation']}")
        return
    if command == "dataset" and args.dataset_command == "list":
        print(f"{payload['count']} dataset(s)")
        for dataset in payload["datasets"]:
            print(f"{dataset['version']}\t{dataset['content_hash'][:12]}")
        return
    if command == "experiment" and args.experiment_command == "list":
        print(f"{payload['count']} experiment(s)")
        for experiment in payload["experiments"]:
            print(
                f"{experiment['experiment_id']}\t{experiment['status']}\t"
                f"{experiment['task_name']}"
            )
        return
    experiment = payload.get("experiment")
    if experiment:
        print(json.dumps(experiment, indent=2, sort_keys=True))
        return
    print(json.dumps(payload, indent=2, sort_keys=True))


def emit_error(
    args: argparse.Namespace, code: str, message: str, exit_code: int
) -> int:
    payload = {"ok": False, "error": {"code": code, "message": message}}
    if getattr(args, "json", False):
        json.dump(payload, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
    else:
        print(f"error [{code}]: {message}", file=sys.stderr)
    return exit_code


def cli_entry() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    raise SystemExit(main())

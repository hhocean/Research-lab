"""Command-line interface for ResearchOS."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from typing import Any

from pydantic import ValidationError

from researchos.config import resolve_db_path
from researchos.doctor import collect_doctor_report
from researchos.errors import ResearchOSError
from researchos.experiment import Experiment, ExperimentStatus
from researchos.store import SQLiteStore
from researchos.verify import run_verification


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = dispatch(args)
    except ResearchOSError as exc:
        return emit_error(args, exc.code, exc.message, exit_code=1)
    except ValidationError as exc:
        return emit_error(args, "EXPERIMENT_VALIDATION_ERROR", str(exc), exit_code=1)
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
        raise ResearchOSError(
            f"Unknown experiment subcommand: {args.experiment_command}"
        )
    raise ResearchOSError(f"Unknown command: {args.command}")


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

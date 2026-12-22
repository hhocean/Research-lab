from __future__ import annotations

from researchos.doctor import collect_doctor_report
from researchos.verify import run_verification


def test_doctor_report_contains_required_checks(tmp_path) -> None:
    report = collect_doctor_report(tmp_path / "researchos.db")
    assert report["ok"] is True
    names = [check["name"] for check in report["checks"]]
    assert names == [
        "python_version",
        "pydantic",
        "sqlite3",
        "db_parent_writable",
        "researchos_import",
    ]


def test_verify_help_is_available() -> None:
    from researchos.cli import build_parser

    parser = build_parser()
    args = parser.parse_args(["verify", "--json"])
    assert args.command == "verify"
    assert args.json is True


def test_run_verification_skips_nested_pytest(monkeypatch) -> None:
    calls: list[str] = []

    def fake_run(name: str, command: list[str], cwd) -> dict[str, object]:
        calls.append(name)
        return {"name": name, "ok": True, "detail": "stub"}

    monkeypatch.setattr("researchos.verify._run_command", fake_run)
    report = run_verification()
    assert report["ok"] is True
    assert calls == ["lint", "typecheck", "unit_and_integration_tests"]

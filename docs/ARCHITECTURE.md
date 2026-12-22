# ResearchOS architecture

ResearchOS is a local experiment registry. v0.3 records agent trajectories and compares two scored experiments on the same task and dataset.

## Modules

| Module | Responsibility |
|---|---|
| `researchos.experiment` | Pydantic record, defaults, and schema validation |
| `researchos.lifecycle` | Legal state transitions and metrics-write rules |
| `researchos.store` | SQLite transactions, uniqueness, canonical JSON |
| `researchos.cli` | `doctor`, `experiment`, and `verify` commands |
| `researchos.doctor` | Environment checks |
| `researchos.verify` | Lint, type check, and test orchestration |
| `researchos.dataset` | Versioned tasks, sources, and content hashes |
| `researchos.evaluate` | Deterministic submission scoring |
| `researchos.builtin` | Built-in `tasks-v1` dataset |
| `researchos.trajectory` | Step records and trajectory summaries |
| `researchos.compare` | Pairwise metric and trajectory comparison |

`ai-infrastructure-research/` is a separate nested research project. It is not part of the ResearchOS runtime.

## Data contract

An experiment record contains:

- `experiment_id`
- `hypothesis`
- `task_name`
- `dataset_version`
- `model_name`
- `parameters`
- `random_seed`
- `code_revision`
- `status`
- `metrics`
- `created_at`
- `updated_at`

Unknown fields are rejected. Metrics must be finite. Timestamps must be timezone-aware and are stored in UTC.

## Lifecycle

```text
CREATED -> RUNNING -> COMPLETED
   |          |
   +------> FAILED
```

`COMPLETED` and `FAILED` are terminal. Illegal transitions raise `ILLEGAL_TRANSITION` and leave the stored record unchanged.

Metrics may be written only in `RUNNING` or `COMPLETED`. A `COMPLETED` record must contain metrics.

## Persistence

SQLite stores one canonical JSON document per experiment. `experiment_id` is the primary key. Writes use `BEGIN IMMEDIATE` and roll back on failure. Reads return records ordered by `created_at`, then `experiment_id`.

## Datasets and scoring

A dataset version is immutable. Re-registering the same `version` with the same `content_hash` is idempotent. The same version with different content raises `DATASET_VERSION_CONFLICT`.

The built-in task `cite-sources-001` asks for a sourced conclusion. Scoring is deterministic:

- `has_conclusion`
- `cites_required_sources`
- `claims_are_sourced`
- `within_step_budget`
- `score`: mean of the four criteria

## Trajectories and comparison

Trajectory steps can be appended only while an experiment is `RUNNING`. Step indexes start at 0 and increase by 1. After `COMPLETED` or `FAILED`, the trajectory is frozen and remains readable.

Comparison requires the same `task_name` and `dataset_version`, and both experiments must already have metrics. The report includes metric deltas and trajectory summaries. It does not claim statistical significance.

## Configuration

Database path resolution order:

1. `--db`
2. `RESEARCHOS_DB`
3. `./researchos.db`

## Verification

```bash
bash scripts/verify.sh
researchos verify --json
```

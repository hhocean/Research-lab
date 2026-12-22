# ResearchOS architecture

ResearchOS v0.1 is a local experiment registry. It stores validated experiment records and enforces lifecycle rules.

## Modules

| Module | Responsibility |
|---|---|
| `researchos.experiment` | Pydantic record, defaults, and schema validation |
| `researchos.lifecycle` | Legal state transitions and metrics-write rules |
| `researchos.store` | SQLite transactions, uniqueness, canonical JSON |
| `researchos.cli` | `doctor`, `experiment`, and `verify` commands |
| `researchos.doctor` | Environment checks |
| `researchos.verify` | Lint, type check, and test orchestration |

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

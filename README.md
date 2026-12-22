# ResearchOS

**Open-source infrastructure for reproducible AI-agent research.**

ResearchOS is an experiment-first toolkit for defining research tasks, recording controlled experiments, and preserving reproducible research records.

The core research question is whether structured research memory can improve AI agents on multi-step, open-ended research tasks. v0.3 records trajectories and compares two scored runs.

## Current status

**v0.3 trajectory and comparison slice.** This release provides:

- A typed experiment schema with validation
- Explicit lifecycle states
- SQLite-backed persistence
- Versioned research datasets
- A built-in sourced-conclusion task
- Deterministic evaluation scores
- Trajectory collection for running experiments
- Pairwise experiment comparison
- A CLI with JSON output
- A reproducible verification workflow

`ai-infrastructure-research/` is a separate nested research project and is not part of the ResearchOS runtime.

## Quickstart

Requires Python 3.10 or later.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
bash scripts/verify.sh
```

## CLI

```bash
researchos --help
researchos doctor --json
researchos experiment create --json \
  --experiment-id agent-eval-001 \
  --hypothesis "Structured memory improves task completion on multi-step tasks" \
  --task-name cite-sources-001 \
  --dataset-version tasks-v1 \
  --model-name baseline-agent \
  --parameters '{"temperature": 0, "max_steps": 10}' \
  --random-seed 7 \
  --code-revision abc1234
researchos experiment get --json agent-eval-001
researchos experiment list --json
researchos experiment set-status --json agent-eval-001 RUNNING
researchos experiment set-metrics --json agent-eval-001 --metrics '{"success_rate": 0.81}'
researchos experiment set-status --json agent-eval-001 COMPLETED
researchos dataset load-builtin --json
researchos task get --json --dataset tasks-v1 cite-sources-001
researchos evaluate --json --dataset tasks-v1 --submission submission.json
researchos trajectory append --json agent-eval-001 \
  --action read_source --observation "Opened src-notes." --source-ids src-notes
researchos trajectory list --json agent-eval-001
researchos compare --json with-memory without-memory
researchos verify --json
```

The database path defaults to `./researchos.db`. Override it with `--db` or `RESEARCHOS_DB`.

## Python API

```python
from researchos import Experiment, SQLiteStore

experiment = Experiment(
    experiment_id="agent-eval-001",
    hypothesis="Structured memory improves task completion on multi-step tasks",
    task_name="research_task_completion",
    dataset_version="tasks-v1",
    model_name="baseline-agent",
    parameters={"temperature": 0, "max_steps": 10},
    random_seed=7,
    code_revision="abc1234",
)

store = SQLiteStore("researchos.db")
store.create_experiment(experiment)
saved = store.get_experiment("agent-eval-001")
print(saved.canonical_json())
```

## Design principles

1. **Reproducibility:** record the hypothesis, dataset version, model, parameters, seed, code revision, and measured metrics.
2. **Evidence over claims:** distinguish measured results from notes and assumptions.
3. **Small composable modules:** keep experiment records, storage, and evaluation separate.
4. **Traceability:** preserve experiment identity rather than silently overwriting records.
5. **Research first:** infrastructure should support meaningful experiments, not become an end in itself.

## Project structure

```text
src/researchos/
tests/
scripts/verify.sh
docs/ARCHITECTURE.md
docs/ROADMAP.md
ai-infrastructure-research/
```

## License

MIT. See [LICENSE](LICENSE).

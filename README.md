# ResearchOS

**Open-source infrastructure for reproducible AI-agent research.**

ResearchOS is an experiment-first toolkit for defining research tasks, running controlled experiments, evaluating agent behavior, and preserving reproducible research records.

The project starts with a deliberately small core: validated experiment records and SQLite persistence. It will grow toward dataset management, evaluation, trajectory collection, and research memory.

## Current status

**Early prototype — not production-ready.** The initial milestone provides:

- A typed experiment schema with validation.
- Explicit experiment lifecycle states.
- SQLite-backed persistence.
- Tests for schema validation and storage behavior.

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
```

## Example

```python
from researchos import Experiment, SQLiteStore

experiment = Experiment(
    experiment_id="agent-eval-001",
    hypothesis="Structured memory improves task completion on multi-step tasks",
    task_name="research_task_completion",
    dataset_version="tasks-v1",
    model_name="baseline-agent",
    parameters={"temperature": 0, "max_steps": 10},
)

store = SQLiteStore("researchos.db")
store.create_experiment(experiment)

saved = store.get_experiment("agent-eval-001")
print(saved.model_dump_json(indent=2))
```

## Design principles

1. **Reproducibility:** record the hypothesis, dataset version, model, parameters, seed, code revision, and measured metrics.
2. **Evidence over claims:** distinguish measured results from notes and assumptions.
3. **Small composable modules:** keep experiment records, storage, environments, and evaluation separate.
4. **Traceability:** preserve experiment history rather than silently overwriting results.
5. **Research first:** infrastructure should support meaningful experiments, not become an end in itself.

## Roadmap

- [x] Experiment schema
- [x] SQLite persistence
- [ ] Dataset versioning and validation
- [ ] Evaluation rubrics and scoring
- [ ] Agent trajectory collection
- [ ] Experiment comparison and statistical analysis
- [ ] Research memory and next-experiment suggestions
- [ ] MCP interface for agent clients

## Project structure

```text
src/researchos/
  experiment.py
  sqlite_store.py
tests/
  test_experiment.py
  test_storage.py
docs/
  ROADMAP.md
```

## Contributing

Issues and focused pull requests are welcome. Start with the roadmap and open an issue before proposing a large architectural change.

## License

MIT. See [LICENSE](LICENSE).

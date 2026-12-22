# ResearchOS roadmap

## v0.1 — experiment registry

- [x] Experiment schema
- [x] Lifecycle states
- [x] SQLite persistence
- [x] CLI create / get / list / status / metrics
- [x] Verification workflow

## v0.2 — measurable research task

- [x] Dataset versioning and validation
- [x] Built-in `tasks-v1` research task
- [x] Evaluation rubrics and scoring

## Later

- [ ] Agent trajectory collection
- [ ] Experiment comparison and statistical analysis
- [ ] Research memory and next-experiment suggestions
- [ ] MCP interface for agent clients

## Feature map

| Feature | Verification |
|---|---|
| Schema validation | `pytest tests/test_experiment.py` |
| Lifecycle invariants | `pytest tests/test_lifecycle.py` |
| SQLite persistence | `pytest tests/test_store.py` |
| CLI workflows | `pytest tests/test_cli.py` |
| Dataset versioning | `pytest tests/test_dataset.py` |
| Task scoring | `pytest tests/test_evaluate.py` |
| Dataset and evaluate CLI | `pytest tests/test_cli_eval.py` |
| Full suite | `bash scripts/verify.sh` |

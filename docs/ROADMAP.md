# ResearchOS roadmap

## v0.1 — experiment registry

- [x] Experiment schema
- [x] Lifecycle states
- [x] SQLite persistence
- [x] CLI create / get / list / status / metrics
- [x] Verification workflow

## Later

- [ ] Dataset versioning and validation
- [ ] Evaluation rubrics and scoring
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
| Full suite | `bash scripts/verify.sh` |

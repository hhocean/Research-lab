# ResearchOS agent rules

- Root package is ResearchOS. Do not create a second implementation.
- Leave `ai-infrastructure-research/` unchanged unless a task names that project.
- Work on a feature branch. Do not commit unreviewed changes to `main`.
- Change one vertical slice at a time. Run `bash scripts/verify.sh` before claiming success.
- Enforce lifecycle, schema, and uniqueness in code. Do not rely on Markdown instructions.
- Keep runtime dependencies limited to Pydantic unless a later slice requires more.
- CLI output must support `--help` and `--json`. Illegal states fail with a stable error code.
- Do not mark README features complete unless the corresponding source and verification command exist.

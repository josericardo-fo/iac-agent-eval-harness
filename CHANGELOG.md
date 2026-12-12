# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/). Recorded results are valid for tag
`v1.0.0`. No change after it alters values recorded in runs (condition names, task ids,
`prompt_version`, event fields).

The package version follows these tags (`pyproject.toml`). The `iac-cloud` plugin under
`toolkit/` has its own version (`toolkit/build.py`) and is not covered by this file.

## [Unreleased]

### Added

- `CITATION.cff` and this changelog.
- DuckDB index of runs (`scripts/analysis/index_runs.py`).
- `collateral` pytest marker, separating the collateral-damage matrix (~7 min) from the fast
  integration tests (~2 min).
- `AGENTS.md`, the `./scripts/check` gate (ruff check, ruff format --check, pytest) and CI.

### Changed

- Package version aligned with the tags: `0.1.0` becomes `1.1.0.dev0`.
- `cli.py` becomes the `cli/` package (`common`, `provenance`, `tables`, `agent`, `modality`,
  `demo`).
- The `agent-run` and `modality-run` loops move out of the CLI into
  `agentic.runner.run_agent_plan` and `modalities.runner.run_all`.
- Registries replace `if/elif` chains: agents (tools and environment variables per agent),
  toolkits (`toolkit/toolkits.toml`; `Condition` becomes `Toolkit`) and task sources
  (`TaskSource`).
- `Backend` is the executor contract; each cloud provides the agent target and the provenance.
- Judge and simulated user no longer have a hidden default provider (`provider` is required).
- `aws_sweep` becomes a package (one module per service group).
- `execute.py` split by role (`checks.py`, `replay.py`); `agentic/state_ops.py` extracted from
  `stream.py`.
- Selection and one-off scripts move to `scripts/experiments/`.
- Experiment ids removed from docstrings, comments and CLI help.

### Removed

- LocalStack backend.
- In-loop feedback pipeline and the legacy pipeline configs (with the `metrics` golden case).
  Still available at tag `v1.0.0`.
- Unused `verified_state()`.

### Fixed

- Runs recorded without `provider` can be read again by `agent-judge`, `judge-questions` and
  `resume`.

### Documentation

- Audit of the methodological record against the run index (2026-11-27), with corrections to
  the record and related documents.

## [1.0.0] - 2026-11-18

Reference for the residency results: experiments E1 to E19 and the methodological record up to
2026-11-18. Commands and configs cited in the record are valid for this tag.

- Real agent (Claude Code, headless, in a container) operating the Floci emulator or a real AWS
  account, with backend reset and initial-state planting.
- Deterministic verifier of the final state (one `check.py` per task), LLM judges and a
  simulated user for ambiguous requests.
- Single-shot pipeline (`modality-*`) and the `iac-cloud` toolkit (conditions `own-rules*`,
  `own-tools`).
- Golden snapshot (`scripts/golden.sh`).

[Unreleased]: https://github.com/josericardo-fo/iac-agent-eval-harness/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/josericardo-fo/iac-agent-eval-harness/releases/tag/v1.0.0

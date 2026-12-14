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
- DuckDB index of runs (`analysis/index_runs.py`).
- `collateral` pytest marker, separating the collateral-damage matrix (~7 min) from the fast
  integration tests (~2 min).
- `AGENTS.md`, the `./scripts/check` gate (ruff check, ruff format --check, pytest) and CI.
- AWS Emulator backend (`[sandbox] kind = "aws-emulator"`): image built from the signed official
  RPM (`docker/aws-emulator.Dockerfile`, version 1.0.1213), a fresh container per reset on
  `iac-sandbox` with telemetry off and no published port, TLS verified against the emulator CA,
  credentials passed as secrets, provenance in `run_config.json`, and
  `configs/quickstart-aws-emulator.toml`.
- CloudOpsBench task source (`[modality] dataset = "cloudopsbench"`): tasks read in place from a
  clone pinned by commit and run unmodified; per-trajectory lifecycle (setup with a private
  `TASK_STATE_DIR` hidden from the agent, `check.py` through a `checkkit` shim); a no-agent gate
  in `task-prevalidate`; a raw backend inventory diff as collateral; real AWS refused; and
  `configs/cloudopsbench-smoke.toml`.

### Changed

- CLI grouped into `run`, `judge`, `metrics`, `task` and `demo` (e.g. `agent-run` becomes
  `run start`, `agent-metrics` becomes `metrics show`). The old flat names stay as hidden aliases
  that print a deprecation warning; they will be removed in the next version.
- Package version aligned with the tags: `0.1.0` becomes `1.1.0.dev0`.
- `cli.py` becomes the `cli/` package (`common`, `provenance`, `tables`, `agent`, `agent_build`,
  `agent_run`, `agent_judge`, `task`, `demo`).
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
- `modality-prevalidate` is renamed `task-prevalidate`; the old name stays as an alias and the
  run directory keeps the `<id>-modality-prevalidate` prefix. `cli/modality.py` becomes
  `cli/task.py`.
- `_block`, `_per_task`, `_task_majority` and `_first_attempt` move from `modalities/metrics.py`
  to `iac_harness.metrics`, unchanged.
- Repository layout: own tasks move from `src/iac_harness/modalities/tasks/` to `tasks/` (the
  default `tasks_dir`, resolved from the repository root); the `modalities` package becomes
  `iac_harness.task`; `selection*.json` move to `configs/`; `scripts/analysis/` becomes
  `analysis/`.

### Removed

- Dead records of the feedback-in-the-loop pipeline in `types.py` (`AttemptRecord`,
  `FinalRecord`, `FinalStatus`, `FirstFailure`) and the single-shot `_block` aggregation; old runs
  stay readable (readers treat events as dictionaries).
- LocalStack backend.
- In-loop feedback pipeline and the legacy pipeline configs (with the `metrics` golden case).
  Still available at tag `v1.0.0`.
- Unused `verified_state()`.
- Single-shot modality pipeline: `modality-run`, `modality-replay` and `modality-metrics`,
  `modalities/runner.py`, `modalities/prompts.py`, `modalities/metrics.py`, the Anthropic
  single-shot backend (`agents/`), `interfaces.py`, the IaC-Eval v2 adapter
  (`datasets/iac_eval_v2.py`), the `modality-*`, `e2-*` and `e4-*` configs, their tests and the
  five `modality-metrics` golden cases. Still available at tag `v1.0.0`.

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

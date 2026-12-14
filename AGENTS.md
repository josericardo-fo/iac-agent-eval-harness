# iac-agent-eval-harness

Framework that evaluates a coding agent (Claude Code, headless, in a container) operating an AWS emulator (Floci) or a real AWS account, grading the final cloud state with deterministic verifiers plus LLM judges. Python, managed with uv.

## Commands

- Setup: `uv sync`
- Gate (ruff check, ruff format --check, pytest): `./scripts/check`
- Unit tests only (no Docker): `uv run pytest`
- Quickstart trial on Floci (needs Docker and `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` exported; the CLI does not read `.env`):
  1. `docker build -f docker/toolchain.Dockerfile -t iac-harness-toolchain:latest .`
  2. `docker build -f docker/agent.Dockerfile -t iac-harness-agent:latest .`
  3. `docker compose -f docker/compose.yaml --profile agent up -d --wait`
  4. `uv run iac-harness agent-run --config configs/quickstart-floci.toml` (prints `runs/<id>`)
  5. `uv run iac-harness agent-judge runs/<id>` then `uv run iac-harness agent-metrics runs/<id> --format table`
  6. `docker compose -f docker/compose.yaml --profile agent down`
- AWS Emulator variant: build `docker build -f docker/aws-emulator.Dockerfile -t iac-harness-aws-emulator:1.0.1213 .`, then use `configs/quickstart-aws-emulator.toml` (details: `docs/design/componentes.md`).

## Where things live

- `src/iac_harness/`: the framework package (`agentic/`, `executors/`, `task/`, `verifiers/`, `cli/`, `llm/`); it never names an experiment (`tests/test_framework_boundary.py`).
- `tasks/`: own task catalog, one folder per task (third-party datasets are read from `data/`).
- `experiments/`: one folder per new experiment (pre-registration + config); create with the `/new-experiment` skill.
- `configs/`: reusable templates and the configs of past experiments (E1 to E19); `configs/README.md` maps config to run.
- `docker/`: agent and toolchain Dockerfiles, compose file, egress proxy.
- `docs/`: `design/` (living), `registro/` (dated record, not rewritten), `arquivo/` (closed plans); index in `docs/README.md` (Portuguese).
- `analysis/`: run index (`index_runs.py`) and experiment table.
- `scripts/`: helpers; `scripts/experiments/` holds experiment drivers and task selectors.
- `toolkit/`: toolkits given to the agent (skill, rules, plugins) and `toolkits.toml` registry.
- `third_party/`: vendored code with its own LICENSE and NOTICE; do not edit.
- `tests/`: pytest suite.

## Go to

- Running an experiment: `scripts/experiments/README.md`
- Architecture and CLI map: `docs/design/framework.md`
- Methodology and pre-registered decisions: `docs/registro/protocolo.md`, `docs/registro/registro-metodologico.md`
- Task format and creating a task: `docs/design/tarefas.md`
- Judges, simulated user, real AWS backend: `docs/design/componentes.md`
- Which config produced which run: `configs/README.md`
- Everything else (install plugin, limitations, reproducibility): `README.md`

## Rules

- `data/`, `demo/` and `runs/` are gitignored outputs; never commit them.
- The real AWS backend deletes everything outside its baseline in the scoped regions and costs money; read `docs/design/componentes.md` before using it.
- Recorded results are valid for tag `v1.0.0`, not `HEAD`; to reproduce a registered run, check out that tag.
- A test requires the distributed plugin to carry the same text as the measured condition `own-rules-v2`; keep them in sync when editing `toolkit/`.
- Docs are written in Brazilian Portuguese; this file is English.

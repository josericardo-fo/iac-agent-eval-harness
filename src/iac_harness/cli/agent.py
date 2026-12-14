"""Comandos agent-*: o agente real (Claude Code headless, em container), juízes e métricas.

Fachada: run/resume em `agent_run`, juízes em `agent_judge`, montagem em `agent_build`; aqui
ficam as métricas e a reexportação dos nomes usados pela CLI e pelos testes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from iac_harness.agentic.judge import JUDGE_FILENAME
from iac_harness.agentic.metrics import (
    DEFAULT_BASELINE,
    compare_runs,
    compute_agent_metrics,
    merge_judgments,
)
from iac_harness.cli.agent_build import (  # noqa: F401  (reexportados)
    AGENT_PLUGIN_ROOT,
    UserSimSetup,
    _agent_context,
    _agent_plan,
    _agent_run_config,
    _agent_workers,
    _agentic_cfg,
    _build_agent,
    _build_judge,
    _build_target,
    _build_targets,
    _build_user_sim,
    _judge_section,
    _recorded_run_config,
    _text_model,
    _worker_cfg,
)
from iac_harness.cli.agent_judge import (  # noqa: F401  (reexportados)
    JUDGE_SAMPLE_FILENAME,
    cmd_agent_judge,
    cmd_agent_judge_questions,
    cmd_agent_questions_report,
)
from iac_harness.cli.agent_run import (  # noqa: F401  (reexportados)
    _move_to_discarded,
    cmd_agent_resume,
    cmd_agent_run,
)
from iac_harness.cli.common import (
    load_config,
)
from iac_harness.cli.tables import _agent_metrics_table
from iac_harness.metrics import load_events


def _metrics_section(run_dir: Path, metrics_config: Path | None) -> dict[str, Any]:
    """`[metrics]` do `--metrics-config` ou, sem ele, do config gravado no run (pode não haver)."""
    if metrics_config is not None:
        return load_config(metrics_config).get("metrics", {})
    saved = run_dir / "run_config.json"
    if not saved.is_file():
        return {}
    return json.loads(saved.read_text(encoding="utf-8")).get("config", {}).get("metrics", {})


def cmd_agent_metrics(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    events = load_events(run_dir / "events.jsonl")
    judge_path = run_dir / args.judge_file
    judgments = load_events(judge_path) if judge_path.exists() else []
    section = _metrics_section(run_dir, args.metrics_config)
    pairs = section.get("pairs")
    metrics = compute_agent_metrics(
        merge_judgments(events, judgments),
        baseline=section.get("baseline", DEFAULT_BASELINE),
        pairs=[tuple(p) for p in pairs] if pairs is not None else None,
    )
    if args.compare is not None:
        other = Path(args.compare)
        other_judge = other / JUDGE_FILENAME
        other_rows = merge_judgments(
            load_events(other / "events.jsonl"),
            load_events(other_judge) if other_judge.exists() else [],
        )
        metrics["compare"] = {
            "run_dir": str(args.compare),
            **compare_runs(merge_judgments(events, judgments), other_rows),
        }
    if args.format == "table":
        print(_agent_metrics_table(metrics))
    else:
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
    return 0

"""Validação de tarefas sem LLM: task-prevalidate e ambig-prevalidate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from iac_harness.cli.common import (
    _load_cfg_tasks,
    _select_modality_run,
    _task_source,
    build_executor,
    build_toolchain,
    load_config,
    new_run_id,
)
from iac_harness.cli.provenance import _git_provenance, _sandbox_provenance
from iac_harness.cli.tables import _modality_table
from iac_harness.datasets import ambig_iac
from iac_harness.executors import final_cleanup
from iac_harness.executors.floci import UNSUPPORTED_PATTERNS_VERSION
from iac_harness.feedback import DEFAULT_MAX_CHARS
from iac_harness.modalities.replay import prevalidate_pair
from iac_harness.modalities.spec import MODALITIES
from iac_harness.recorder.jsonl import JsonlRecorder

# ---------- task-prevalidate ----------


def cmd_task_prevalidate(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    toolchain = build_toolchain(cfg)
    executor = build_executor(cfg, toolchain, allow_real_aws=True)
    tasks, modalities = _select_modality_run(cfg, args.tasks)
    max_chars = cfg.get("feedback", {}).get("max_chars", DEFAULT_MAX_CHARS)
    runs_dir = Path(cfg["run"].get("runs_dir", "runs"))
    # Prefixo gravado nos runs: fica "modality-prevalidate" mesmo com o comando renomeado.
    run_id = new_run_id("modality-prevalidate")
    run_dir = runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "prevalidation_config.json").write_text(
        json.dumps(
            {
                "config": cfg,
                "tasks": [t.task_id for t in tasks],
                "modalities": modalities,
                **_git_provenance(),
                "versions": {
                    **toolchain.versions(run_dir),
                    "toolchain_image": toolchain.image,
                    "unsupported_patterns": UNSUPPORTED_PATTERNS_VERSION,
                    **_sandbox_provenance(executor),
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    recorder = JsonlRecorder(run_dir / "prevalidation.jsonl")
    rows = []
    try:
        for task in tasks:
            if task.lifecycle is not None:
                # CloudOpsBench: setup → check reprova → solve.sh → check passa (sem modalidades).
                executor.reset()
                row = task.lifecycle.gate(task, toolchain)
                recorder.record(row)
                rows.append(row)
                print(f"{task.task_id}: valid={row['valid']} ({row['outcome']})", file=sys.stderr)
                continue
            for name in modalities:
                executor.reset()
                row = prevalidate_pair(
                    task, MODALITIES[name], toolchain, executor, runs_dir, run_id, max_chars
                )
                recorder.record(row)
                rows.append(row)
                print(f"{task.task_id} × {name}: valid={row['valid']}", file=sys.stderr)
    finally:
        recorder.close()
        final_cleanup(executor)
    table_modalities = list(dict.fromkeys(r["modality"] for r in rows)) or modalities
    print(_modality_table(rows, table_modalities), file=sys.stderr)
    no_ref = sum(1 for r in rows if r.get("ref_missing"))
    print(
        f"válidas: {sum(1 for r in rows if r['valid'])}, "
        f"inválidas: {sum(1 for r in rows if r['valid'] is False)}, sem referência: {no_ref}",
        file=sys.stderr,
    )
    print(run_dir / "prevalidation.jsonl")
    return 0


# ---------- ambig-prevalidate ----------


def cmd_ambig_prevalidate(args: argparse.Namespace) -> int:
    """Gate do Ambig-IaC na ordem do sorteio até `--target-pass` aprovadas (ou `--tasks`)."""
    cfg = load_config(args.config)
    if cfg.get("modality", {}).get("dataset") != ambig_iac.DATASET:
        raise SystemExit(f"erro: a config precisa de [modality] dataset = {ambig_iac.DATASET!r}")
    toolchain = build_toolchain(cfg)
    executor = build_executor(cfg, toolchain)
    tasks = {t.task_id: t for t in _load_cfg_tasks(cfg)}
    if args.tasks:
        order = args.tasks
    elif args.order:
        order = json.loads(args.order.read_text())["order"]
    else:
        raise SystemExit("erro: informe --order <selection.json> ou --tasks")
    missing = set(order) - set(tasks)
    if missing:
        raise SystemExit(f"tarefas não encontradas: {sorted(missing)}")
    runs_dir = Path(cfg["run"].get("runs_dir", "runs"))
    run_dir = runs_dir / new_run_id("ambig-prevalidate")
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "prevalidation_config.json").write_text(
        json.dumps(
            {
                "config": cfg, "order": order, "target_pass": args.target_pass,
                "dataset": _task_source(cfg).provenance(), **_git_provenance(),
                "versions": {**toolchain.versions(run_dir), "toolchain_image": toolchain.image,
                             **_sandbox_provenance(executor)},
            },
            indent=2, ensure_ascii=False,
        )
    )  # fmt: skip
    recorder = JsonlRecorder(run_dir / "prevalidation.jsonl")
    passed = 0
    try:
        executor.reset()  # o plan só lê o Floci (data sources): uma conta limpa basta
        for task_id in order:
            if args.target_pass and passed >= args.target_pass:
                break
            row = ambig_iac.gate_task(toolchain, tasks[task_id], run_dir / task_id)
            recorder.record(row)
            passed += row["gate_pass"]
            print(f"{task_id}: {'ok' if row['gate_pass'] else row['reason']}", file=sys.stderr)
    finally:
        recorder.close()
        final_cleanup(executor)
    print(f"aprovadas: {passed}", file=sys.stderr)
    print(run_dir / "prevalidation.jsonl")
    return 0

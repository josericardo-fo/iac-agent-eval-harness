"""Comandos agent-run e agent-resume."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from iac_harness.agentic.runner import (
    AGENT_UNIT,
    run_agent_plan,
)
from iac_harness.agentic.runner import unit_dir as agent_unit_dir
from iac_harness.cli.agent_build import (
    _agent_context,
    _agent_plan,
    _agent_run_config,
    _agentic_cfg,
    _build_agent,
    _build_targets,
    _build_user_sim,
    _recorded_run_config,
)
from iac_harness.cli.common import (
    _load_run_config,
    _record_resume,
    _select_modality_run,
    discard_incomplete,
    load_config,
    new_run_id,
)
from iac_harness.cli.tables import _agent_summary
from iac_harness.metrics import load_events


def cmd_agent_run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    _agentic_cfg(cfg)
    tasks, _ = _select_modality_run(cfg, args.tasks, ["terraform"])
    reps = args.reps or cfg["run"].get("reps", 1)
    runs_dir = Path(cfg["run"].get("runs_dir", "runs"))
    run_id = new_run_id(cfg["run"]["name"])
    run_dir = runs_dir / run_id
    agent, targets, user_sim = _build_agent(cfg), _build_targets(cfg), _build_user_sim(cfg)
    run_dir.mkdir(parents=True, exist_ok=False)
    run_config = _agent_run_config(cfg, tasks, reps, run_dir, agent, targets, user_sim)
    (run_dir / "run_config.json").write_text(json.dumps(run_config, indent=2, ensure_ascii=False))
    ctx = _agent_context(cfg, runs_dir, run_id, agent, user_sim)
    run_agent_plan(_agent_plan(cfg, tasks, reps), targets, ctx)
    print(_agent_summary(load_events(run_dir / "events.jsonl")), file=sys.stderr)
    print(run_dir)
    return 0


def _move_to_discarded(run_dir: Path, path: Path) -> bool:
    """Move `path` (se existir) para `<run>/discarded/<caminho relativo>`; True se moveu.

    Rename só exige escrita nos diretórios pai, então arquivos de outro dono (container) não
    atrapalham. Evita sobrescrever um descarte anterior acrescentando `.1`, `.2`, ...
    """
    if not path.exists():
        return False
    dest = run_dir / "discarded" / path.relative_to(run_dir)
    dest.parent.mkdir(parents=True, exist_ok=True)
    final, n = dest, 0
    while final.exists():
        n += 1
        final = dest.with_name(f"{dest.name}.{n}")
    path.rename(final)
    return True


def cmd_agent_resume(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    config_path, saved = _load_run_config(run_dir)
    cfg, reps = _recorded_run_config(saved["config"]), saved["reps"]
    tasks, _ = _select_modality_run(cfg, saved["tasks"], ["terraform"])
    runs_dir, run_id = run_dir.parent, run_dir.name

    def udir(key: tuple) -> Path:
        task_id, cond, model, rep = key
        return agent_unit_dir(runs_dir, run_id, task_id, cond, model, rep)

    complete, discarded = discard_incomplete(runs_dir, run_id, None, AGENT_UNIT, udir)
    plan = _agent_plan(cfg, tasks, reps)
    pending = [u for u in plan if (u[0].task_id, u[1], u[2], u[3]) not in complete]
    # Diretório sem `final` (queda antes do 1º evento, ou resto que o rmtree não apagou por causa
    # do dono dos arquivos): vai para discarded/ em vez de apagar, e libera o caminho do worker.
    orphans = sum(
        _move_to_discarded(run_dir, udir((task.task_id, cond, model, rep)))
        for task, cond, model, rep in pending
    )
    _record_resume(
        config_path, saved, run_id, len(plan) - len(pending), len(discarded) + orphans,
        len(pending), "units",
    )  # fmt: skip
    agent, targets, user_sim = _build_agent(cfg), _build_targets(cfg), _build_user_sim(cfg)
    run_agent_plan(pending, targets, _agent_context(cfg, runs_dir, run_id, agent, user_sim))
    print(_agent_summary(load_events(run_dir / "events.jsonl")), file=sys.stderr)
    print(run_dir)
    return 0

"""Índice DuckDB de todos os runs em `runs/` (`runs/index.duckdb`), refeito do zero a cada execução.

Rode da raiz do repo, dentro do ambiente do projeto (o duckdb não é dependência do harness):

    uv run --with duckdb python scripts/analysis/index_runs.py

Só lê `runs/` e escreve `runs/index.duckdb`. As definições de sucesso, `success_final`, `asked` e
1ª tentativa vêm do próprio harness (`iac_harness.*.metrics`), para os números baterem com a CLI.
Esquema e consultas de exemplo em `scripts/analysis/README.md`.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

from iac_harness.agentic.metrics import merge_judgments
from iac_harness.agentic.runner import HARNESS_FAILURES
from iac_harness.metrics import _success, _tokens, load_events
from iac_harness.modalities.metrics import _first_attempt

ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = ROOT / "runs"
CONFIGS_DIR = ROOT / "configs"
DB_PATH = RUNS_DIR / "index.duckdb"
EXPERIMENTS_CSV = Path(__file__).with_name("experiments.csv")
TIMESTAMPED = re.compile(r"^(\d{8}T\d{6})-(.+)$")
PRIMARY_JUDGE = "judge.jsonl"
# Pipeline legado (condições A/B/C, tag v1.0.0): sucesso = final_status PASS.
LEGACY_PASS = "PASS"

SCHEMA = """
CREATE TABLE runs (
    run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP, name VARCHAR, kind VARCHAR,
    has_run_config BOOLEAN, reps INTEGER, agent VARCHAR, image VARCHAR, models VARCHAR[],
    conditions VARCHAR[], n_tasks INTEGER, backend VARCHAR, prompt_version VARCHAR,
    git_commit VARCHAR, git_dirty BOOLEAN, src_run VARCHAR, judge_model VARCHAR,
    user_sim_model VARCHAR, user_sim_prompt_version VARCHAR, user_sim_max_replies INTEGER,
    n_events INTEGER, n_finals INTEGER, n_attempts INTEGER, n_discarded INTEGER,
    has_prevalidation BOOLEAN, judge_files VARCHAR[], path VARCHAR, judge_config JSON,
    user_sim_config JSON, run_config JSON
);
CREATE TABLE trajectories (
    run_id VARCHAR, run_kind VARCHAR, trajectory_key VARCHAR, task_id VARCHAR, arm VARCHAR,
    condition VARCHAR, modality VARCHAR, model VARCHAR, rep INTEGER, category VARCHAR,
    expect VARCHAR, target VARCHAR, termination VARCHAR, harness_failure BOOLEAN,
    success BOOLEAN, success_final BOOLEAN, first_attempt_success BOOLEAN, check_pass BOOLEAN,
    check_pass_final BOOLEAN, asked BOOLEAN, event_asked BOOLEAN, judge_kind VARCHAR,
    judge_asked BOOLEAN, user_turns INTEGER, attempts INTEGER, input_tokens BIGINT,
    output_tokens BIGINT, cache_creation_input_tokens BIGINT, cache_read_input_tokens BIGINT,
    total_tokens BIGINT, total_tokens_all BIGINT, cost_usd DOUBLE, duration_s DOUBLE,
    agent_duration_s DOUBLE, raw JSON
);
CREATE TABLE attempts (
    run_id VARCHAR, run_kind VARCHAR, task_id VARCHAR, arm VARCHAR, model VARCHAR,
    rep INTEGER, attempt INTEGER, category VARCHAR, exec_ok BOOLEAN, format_ok BOOLEAN,
    termination VARCHAR, input_tokens BIGINT, output_tokens BIGINT, duration_s DOUBLE, raw JSON
);
CREATE TABLE replays (
    run_id VARCHAR, src_run VARCHAR, task_id VARCHAR, modality VARCHAR, rep INTEGER,
    category VARCHAR, skipped_reason VARCHAR, check_pass BOOLEAN, check_pass_original BOOLEAN,
    collateral_ok BOOLEAN, raw JSON
);
CREATE TABLE judgments (
    run_id VARCHAR, judge_file VARCHAR, line_no INTEGER, trajectory_id VARCHAR,
    task_id VARCHAR, condition VARCHAR, model VARCHAR, rep INTEGER, kind VARCHAR,
    asked BOOLEAN, total DOUBLE, error VARCHAR, tiebreak JSON, judge_model VARCHAR,
    judge_provider VARCHAR, judge_prompt_version VARCHAR, judged_at VARCHAR, raw JSON
);
CREATE TABLE experiments (
    experiment VARCHAR, question_short VARCHAR, config VARCHAR, run_prefix VARCHAR,
    reported_result VARCHAR, role VARCHAR, source VARCHAR, notes VARCHAR, run_id VARCHAR,
    run_exists BOOLEAN, config_exists BOOLEAN
);
CREATE VIEW v_rates AS
SELECT run_id, run_kind, arm, model,
    count(*) AS n,
    count(*) FILTER (WHERE success) AS success_k, count(success) AS success_n,
    count(*) FILTER (WHERE success_final) AS success_final_k,
    count(success_final) AS success_final_n,
    count(*) FILTER (WHERE asked) AS asked_k, count(asked) AS asked_n,
    count(*) FILTER (WHERE first_attempt_success) AS first_attempt_k,
    count(first_attempt_success) AS first_attempt_n
FROM trajectories
WHERE NOT harness_failure
GROUP BY run_id, run_kind, arm, model;
"""


def _json(value: Any) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False)


def _bool(value: Any) -> bool | None:
    return None if value is None else bool(value)


def _classify(cfg: dict[str, Any] | None, events: list[dict[str, Any]], has_preval: bool) -> str:
    """agentic | modality | prevalidation | legacy | other (replay do E1 cai em `other`)."""
    finals = [e for e in events if e.get("event") == "final"]
    config = (cfg or {}).get("config", {})
    if "agentic" in config or any("trajectory_id" in e for e in finals):
        return "agentic"
    if any(e.get("event") == "replay" for e in events):
        return "other"
    if "modality" in config or any("modality" in e for e in events):
        return "modality"
    if cfg is not None:  # run_config sem agentic/modality: pipeline A/B/C removido
        return "legacy"
    if has_preval:
        return "prevalidation"
    return "other"


def _backend(cfg: dict[str, Any]) -> str | None:
    sandbox_kind = cfg.get("versions", {}).get("sandbox_kind")
    if sandbox_kind:
        return sandbox_kind
    sandbox = cfg.get("config", {}).get("sandbox", {})
    if sandbox.get("kind"):
        return sandbox["kind"]
    return "floci" if "floci" in str(sandbox.get("endpoint", "")) else None


def _run_row(run_dir: Path, cfg: dict[str, Any] | None, kind: str, stats: dict[str, Any]) -> tuple:
    match = TIMESTAMPED.match(run_dir.name)
    started = datetime.strptime(match.group(1), "%Y%m%dT%H%M%S") if match else None
    c = cfg or {}
    config = c.get("config", {})
    agentic = config.get("agentic", {})
    models = c.get("models") or agentic.get("models")
    if models is None and config.get("agent", {}).get("model"):
        models = [config["agent"]["model"]]
    conditions = (
        c.get("conditions") or config.get("run", {}).get("conditions") or c.get("modalities")
    )
    user_sim = c.get("user_sim") or config.get("user_sim")
    judge = c.get("user_sim_judge") or config.get("judge")
    return (
        run_dir.name, started, match.group(2) if match else run_dir.name, kind, cfg is not None,
        c.get("reps") or config.get("run", {}).get("reps"), agentic.get("agent"),
        agentic.get("image"), models, conditions,
        len(c["tasks"]) if isinstance(c.get("tasks"), list) else None,
        _backend(c) if cfg else None, c.get("prompt_version"), c.get("git_commit"),
        c.get("git_dirty"), c.get("src_run"),
        (judge or {}).get("judge_model") or (judge or {}).get("model"),
        (user_sim or {}).get("user_sim_model") or (user_sim or {}).get("model"),
        (user_sim or {}).get("user_sim_prompt_version") or (user_sim or {}).get("prompt_version"),
        (user_sim or {}).get("user_sim_max_replies") or (user_sim or {}).get("max_replies"),
        stats["n_events"], stats["n_finals"], stats["n_attempts"], stats["n_discarded"],
        stats["has_prevalidation"], stats["judge_files"], str(run_dir.relative_to(ROOT)),
        _json(judge), _json(user_sim), _json(cfg),
    )  # fmt: skip


def _agentic_rows(run_id: str, events: list[dict[str, Any]], judgments: list[dict]) -> list:
    """Finais do agente com o juiz principal aplicado pelo `merge_judgments` do harness."""
    finals = [e for e in events if e.get("event") == "final"]
    merged = merge_judgments(events, judgments)
    rows = []
    for e, m in zip(finals, merged, strict=True):
        rows.append(
            (
                run_id, "agentic", e["trajectory_id"], e["task_id"], e["condition"],
                e["condition"], None, e["model"], e["rep"], e.get("category"), e.get("expect"),
                e.get("target"), e.get("termination"),
                e.get("termination") in HARNESS_FAILURES, m["success"], m.get("success_final"),
                None, _bool(e.get("check_pass")), _bool(e.get("check_pass_final")),
                m["asked"], _bool(e.get("asked")), m["judge_kind"], m["asked"],
                e.get("user_turns"), None, e.get("input_tokens"), e.get("output_tokens"),
                e.get("cache_creation_input_tokens"), e.get("cache_read_input_tokens"),
                e.get("total_tokens"), e.get("total_tokens_all"), e.get("cost_usd"),
                e.get("duration_s"), e.get("agent_duration_s"), _json(e),
            )
        )  # fmt: skip
    return rows


def _modality_rows(run_id: str, events: list[dict[str, Any]]) -> list:
    """Finais das modalidades: `success` e 1ª tentativa como em compute_modality_metrics."""
    rows = []
    for e in events:
        if e.get("event") != "final":
            continue
        key = f"{e['task_id']}|{e['modality']}|{e['model_id']}|{e['rep']}"
        rows.append(
            (
                run_id, "modality", key, e["task_id"], e["modality"], None, e["modality"],
                e["model_id"], e["rep"], e.get("category"), e.get("expect"), None,
                e.get("termination"), False, _success(e), None, _first_attempt(e),
                _bool(e.get("check_pass")), None, _bool(e.get("asked")),
                _bool(e.get("asked")), None, None, None, e.get("attempts"),
                e.get("input_tokens"), e.get("output_tokens"), None, None,
                e.get("total_tokens"), None, None, None, None, _json(e),
            )
        )  # fmt: skip
    return rows


def _legacy_rows(run_id: str, events: list[dict[str, Any]]) -> list:
    """Finais do pipeline A/B/C: sucesso = final_status PASS (métricas da tag v1.0.0)."""
    rows = []
    for e in events:
        if e.get("event") != "final":
            continue
        ok = e["final_status"] == LEGACY_PASS
        t_in, t_out = _tokens(e)
        key = f"{e['task_id']}|{e['condition']}|{e['model_id']}|{e['rep']}"
        rows.append(
            (
                run_id, "legacy", key, e["task_id"], e["condition"], e["condition"], None,
                e["model_id"], e["rep"], None, None, None, e.get("termination_reason"), False,
                ok, None, _first_attempt({**e, "success": ok}), None, None, None, None, None,
                None, None, e.get("attempts"), t_in, t_out, None, None, t_in + t_out, None,
                None, None, None, _json(e),
            )
        )  # fmt: skip
    return rows


def _attempt_rows(run_id: str, kind: str, events: list[dict[str, Any]]) -> list:
    rows = []
    for e in events:
        if e.get("event") != "attempt":
            continue
        rows.append(
            (
                run_id, kind, e["task_id"], e.get("modality") or e.get("condition"),
                e.get("model_id"), e["rep"], e.get("attempt") or e.get("attempt_index"),
                e.get("category"), _bool(e.get("exec_ok")), _bool(e.get("format_ok")),
                e.get("termination") or e.get("termination_reason"), e.get("input_tokens"),
                e.get("output_tokens"), e.get("duration_s"), _json(e),
            )
        )  # fmt: skip
    return rows


def _replay_rows(run_id: str, events: list[dict[str, Any]]) -> list:
    return [
        (
            run_id,
            e.get("src_run"),
            e["task_id"],
            e.get("modality"),
            e.get("rep"),
            e.get("category"),
            e.get("skipped_reason"),
            _bool(e.get("check_pass")),
            _bool(e.get("check_pass_original")),
            _bool(e.get("collateral_ok")),
            _json(e),
        )
        for e in events
        if e.get("event") == "replay"
    ]


def _judgment_rows(run_id: str, path: Path) -> list:
    rows = []
    for i, j in enumerate(load_events(path), start=1):
        parts = (j.get("trajectory_id") or "").split("|")
        task, cond, model, rep = parts if len(parts) == 4 else (None, None, None, None)
        rows.append(
            (
                run_id, path.name, i, j.get("trajectory_id"), task, cond, model,
                int(rep) if rep and rep.isdigit() else None, j.get("kind"), _bool(j.get("asked")),
                j.get("total"), j.get("error"), _json(j.get("tiebreak")), j.get("judge_model"),
                j.get("judge_provider"), j.get("judge_prompt_version"), j.get("timestamp"),
                _json(j),
            )
        )  # fmt: skip
    return rows


def _count_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())


def _experiment_rows(run_ids: list[str]) -> list:
    """Uma linha por (experimento, run). Nome exato tem prioridade sobre o prefixo."""
    rows = []
    with EXPERIMENTS_CSV.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            prefix = r["run_prefix"]
            matches = (
                [prefix] if prefix in run_ids else [x for x in run_ids if x.startswith(prefix)]
            )
            config = r["config"] or None
            exists = (CONFIGS_DIR / config).exists() if config else None
            base = tuple(r[k] or None for k in (
                "experiment", "question_short", "config", "run_prefix", "reported_result",
                "role", "source", "notes",
            ))  # fmt: skip
            for run_id in matches or [None]:
                rows.append((*base, run_id, run_id is not None, exists))
    return rows


def _insert(con: duckdb.DuckDBPyConnection, table: str, rows: list) -> None:
    if rows:
        marks = ", ".join("?" * len(rows[0]))
        con.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)


def build() -> dict[str, Any]:
    tables: dict[str, list] = {
        t: [] for t in ("runs", "trajectories", "attempts", "replays", "judgments")
    }
    kinds: Counter[str] = Counter()
    notes: list[str] = []
    run_dirs = sorted(p for p in RUNS_DIR.iterdir() if p.is_dir())
    skipped_files = sorted(p.name for p in RUNS_DIR.iterdir() if p.is_file() and p != DB_PATH)
    for run_dir in run_dirs:
        run_id = run_dir.name
        cfg_path, ev_path = run_dir / "run_config.json", run_dir / "events.jsonl"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else None
        events = load_events(ev_path) if ev_path.exists() else []
        discarded = run_dir / "events.discarded.jsonl"
        judge_paths = sorted(run_dir.glob("judge*.jsonl"))
        has_preval = (run_dir / "prevalidation.jsonl").exists()
        kind = _classify(cfg, events, has_preval)
        kinds[kind] += 1
        stats = {
            "n_events": len(events),
            "n_finals": sum(1 for e in events if e.get("event") == "final"),
            "n_attempts": sum(1 for e in events if e.get("event") == "attempt"),
            "n_discarded": _count_lines(discarded) if discarded.exists() else 0,
            "has_prevalidation": has_preval,
            "judge_files": [p.name for p in judge_paths],
        }
        tables["runs"].append(_run_row(run_dir, cfg, kind, stats))
        if kind == "agentic":
            primary = run_dir / PRIMARY_JUDGE
            judgments = load_events(primary) if primary.exists() else []
            tables["trajectories"] += _agentic_rows(run_id, events, judgments)
        elif kind == "modality":
            tables["trajectories"] += _modality_rows(run_id, events)
        elif kind == "legacy":
            tables["trajectories"] += _legacy_rows(run_id, events)
        tables["attempts"] += _attempt_rows(run_id, kind, events)
        tables["replays"] += _replay_rows(run_id, events)
        for p in judge_paths:
            tables["judgments"] += _judgment_rows(run_id, p)
        if not events and not has_preval and not judge_paths:
            notes.append(f"{run_id}: sem events/prevalidation/judge (só metadados ou artefatos)")
    tables["experiments"] = _experiment_rows([p.name for p in run_dirs])

    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(SCHEMA)
        for table, rows in tables.items():
            _insert(con, table, rows)
        counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    finally:
        con.close()
    return {"kinds": kinds, "counts": counts, "notes": notes, "skipped_files": skipped_files}


def main() -> None:
    result = build()
    print(f"índice: {DB_PATH.relative_to(ROOT)}")
    print("runs por tipo: " + ", ".join(f"{k}={v}" for k, v in sorted(result["kinds"].items())))
    print("linhas: " + ", ".join(f"{t}={n}" for t, n in result["counts"].items()))
    print(f"arquivos soltos em runs/ fora do índice ({len(result['skipped_files'])}):")
    for name in result["skipped_files"]:
        print(f"  - {name}")
    print(f"diretórios sem dados de run ({len(result['notes'])}):")
    for note in result["notes"]:
        print(f"  - {note}")


if __name__ == "__main__":
    main()

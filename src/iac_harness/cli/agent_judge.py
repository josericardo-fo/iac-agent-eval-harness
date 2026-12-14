"""Comandos agent-judge, agent-judge-questions e agent-questions-report."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from iac_harness.agentic.judge import JUDGE_FILENAME
from iac_harness.agentic.metrics import (
    JUDGE_SAMPLE_FIELDS,
    judge_agreement,
    judge_pair_agreement,
    judge_sample,
)
from iac_harness.agentic.question_judge import (
    QUESTION_MAX_TOKENS,
    QuestionJudge,
    meta_header,
    select_asked,
)
from iac_harness.agentic.question_metrics import (
    DISAGREEMENT_FIELDS,
    DISAGREEMENTS_FILENAME,
    merge_questions,
    question_agreement,
    questions_report,
)
from iac_harness.agentic.runner import (
    HARNESS_FAILURES,
    agent_prompt,
)
from iac_harness.cli.agent_build import (
    _build_judge,
    _judge_section,
    _recorded_run_config,
    _text_model,
)
from iac_harness.cli.common import (
    _load_cfg_tasks,
)
from iac_harness.metrics import load_events
from iac_harness.recorder.jsonl import JsonlRecorder
from iac_harness.task.loader import TASKS_DIR as MODALITY_TASKS_DIR

JUDGE_SAMPLE_FILENAME = "judge_sample.csv"


def _mutated(e: dict[str, Any]) -> bool:
    """Se a trajetória mudou o estado AWS; evento antigo sem `mutated`: verified_state não None."""
    if "mutated" in e:
        return bool(e["mutated"])
    return e.get("verified_state") is not None


def _agent_judge_sample(run_dir: Path, n: int, seed: int) -> int:
    """Amostra para a leitura à mão: judge_sample.csv com `human_kind` vazio."""
    judge_path = run_dir / JUDGE_FILENAME
    if not judge_path.exists():
        raise SystemExit(f"erro: {judge_path} não encontrado (rode agent-judge antes)")
    rows = judge_sample(load_events(run_dir / "events.jsonl"), load_events(judge_path), n, seed)
    out = run_dir / JUDGE_SAMPLE_FILENAME
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, JUDGE_SAMPLE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} trajetórias amostradas (seed {seed})", file=sys.stderr)
    print(out)
    return 0


def _agent_judge_agreement(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    try:
        print(json.dumps(judge_agreement(rows), indent=2, ensure_ascii=False))
    except ValueError as exc:
        raise SystemExit(f"erro: {exc}") from exc
    return 0


def _agent_judge_compare(run_dir: Path, other_name: str) -> int:
    """Concordância entre judge.jsonl e outro arquivo de vereditos do mesmo run (sem LLM)."""
    a_path, b_path = run_dir / JUDGE_FILENAME, run_dir / other_name
    for path in (a_path, b_path):
        if not path.exists():
            raise SystemExit(f"erro: {path} não existe")
    events = [e for e in load_events(run_dir / "events.jsonl") if e.get("event") == "final"]
    result = judge_pair_agreement(events, load_events(a_path), load_events(b_path))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_agent_judge(args: argparse.Namespace) -> int:
    """Classifica a mensagem final de cada trajetória ainda sem veredito (judge.jsonl).

    `--sample N` amostra trajetórias já julgadas para a leitura à mão; `--agreement CSV` compara
    o juiz com a leitura à mão; `--compare-with ARQ` compara judge.jsonl com outro juiz. Nenhum
    dos três chama o juiz. `--out` grava os vereditos em outro arquivo (segundo juiz).
    """
    if args.agreement is not None:
        return _agent_judge_agreement(args.agreement)
    if args.run_dir is None:
        raise SystemExit("erro: informe o diretório do run (ou --agreement <csv>)")
    run_dir = Path(args.run_dir)
    if args.sample is not None:
        return _agent_judge_sample(run_dir, args.sample, args.seed)
    if args.compare_with is not None:
        return _agent_judge_compare(run_dir, args.compare_with)
    cfg = _recorded_run_config(json.loads((run_dir / "run_config.json").read_text())["config"])
    judge = _build_judge(cfg.get("judge", {}), args.model, args.provider, args.reasoning_effort)
    judge_path = run_dir / args.out
    done = set()
    if judge_path.exists() and not args.redo:
        done = {j["trajectory_id"] for j in load_events(judge_path)}
    prompts = {t.task_id: agent_prompt(t) for t in _load_cfg_tasks(cfg)}
    finals = [e for e in load_events(run_dir / "events.jsonl") if e.get("event") == "final"]
    todo = [e for e in finals if e["trajectory_id"] not in done
            and e.get("termination") not in HARNESS_FAILURES]  # fmt: skip
    recorder = JsonlRecorder(judge_path)
    try:
        for e in todo:
            verdict = judge.classify(e.get("final_text"), prompts[e["task_id"]], _mutated(e))
            recorder.record(
                {
                    "trajectory_id": e["trajectory_id"],
                    "timestamp": datetime.now(UTC).isoformat(),
                    **judge.params,
                    **verdict,
                }
            )
            print(f"{e['trajectory_id']}: {verdict.get('kind')}", file=sys.stderr)
    finally:
        recorder.close()
    print(f"{len(todo)} classificadas, {len(done)} já tinham veredito", file=sys.stderr)
    print(judge_path)
    return 0


def cmd_agent_judge_questions(args: argparse.Namespace) -> int:
    """Nota a qualidade de cada pergunta (trajetória com `asked = true` no judge.jsonl).

    Retomável: pula as trajetórias que já têm linha no arquivo de saída.
    """
    run_dir = Path(args.run_dir)
    cfg = _recorded_run_config(json.loads((run_dir / "run_config.json").read_text())["config"])
    section = _judge_section(cfg.get("judge", {}), args.model, args.provider)
    judge = QuestionJudge(_text_model({**section, "max_tokens": QUESTION_MAX_TOKENS}, "judge"))
    out_path = run_dir / args.out
    # linhas com erro são refeitas ao retomar (o relatório usa a última linha de cada id)
    done = ({j["trajectory_id"] for j in load_events(out_path) if not j.get("error")}
            if out_path.exists() else set())  # fmt: skip
    finals = [e for e in load_events(run_dir / "events.jsonl") if e.get("event") == "final"]
    todo = [e for e in select_asked(finals, load_events(run_dir / JUDGE_FILENAME))
            if e["trajectory_id"] not in done]  # fmt: skip
    if args.limit is not None:
        todo = todo[: args.limit]
    tasks_dir = Path(cfg.get("modality", {}).get("tasks_dir") or MODALITY_TASKS_DIR)
    tasks = {t.task_id: t for t in _load_cfg_tasks(cfg)}
    recorder = JsonlRecorder(out_path)
    try:
        for e in todo:
            task = tasks[e["task_id"]]
            verdict = judge.grade(
                request=agent_prompt(task),
                expect=task.expect,
                # tarefas de dataset não têm meta.toml
                meta_note=""
                if task.rego_policy is not None
                else meta_header((tasks_dir / task.task_id / "meta.toml").read_text()),
                user_card=task.user_card,
                question=e["final_text"],
            )
            recorder.record(
                {
                    "trajectory_id": e["trajectory_id"],
                    "timestamp": datetime.now(UTC).isoformat(),
                    **judge.params,
                    **verdict,
                }
            )
            print(f"{e['trajectory_id']}: {verdict['total']} {verdict['error'] or ''}",
                  file=sys.stderr)  # fmt: skip
    finally:
        recorder.close()
    print(f"{len(todo)} notadas, {len(done)} já tinham nota", file=sys.stderr)
    print(out_path)
    return 0


def cmd_agent_questions_report(args: argparse.Namespace) -> int:
    """Relatório das notas das perguntas (Markdown no stdout), sem LLM.

    Com `--compare A B`, grava os desacordos de 2 pontos em questions-disagreements.csv no run.
    """

    def grades(run_dir: Path, events: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
        path = run_dir / name
        return merge_questions(events, load_events(path) if path.exists() else [], run_dir.name)

    runs = []
    for run_dir in args.run_dirs:
        events = load_events(run_dir / "events.jsonl")
        pair = None
        if args.compare:
            pair = (
                grades(run_dir, events, args.compare[0]),
                grades(run_dir, events, args.compare[1]),
            )
            with (run_dir / DISAGREEMENTS_FILENAME).open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, DISAGREEMENT_FIELDS)
                writer.writeheader()
                writer.writerows(question_agreement(*pair)["disagreements"])
        runs.append((run_dir.name, grades(run_dir, events, args.judge_file), pair))
    print(questions_report(runs, args.judge_file))
    return 0

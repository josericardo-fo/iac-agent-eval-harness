"""CLI em grupos: run | judge | metrics | task | demo.

Os nomes antigos (`agent-run`, `agent-judge`, ..., `modality-prevalidate`) continuam como aliases
ocultos que avisam no stderr; saem na versão seguinte. Padrão do Harbor (grupos no singular,
aliases ocultos) com aviso manual, porque o `deprecated=` do argparse só existe no Python 3.13.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from iac_harness.agentic.judge import JUDGE_FILENAME
from iac_harness.agentic.question_judge import QUESTIONS_FILENAME
from iac_harness.cli.agent import (
    cmd_agent_judge,
    cmd_agent_judge_questions,
    cmd_agent_metrics,
    cmd_agent_questions_report,
    cmd_agent_resume,
    cmd_agent_run,
)
from iac_harness.cli.demo import cmd_demo_timeline
from iac_harness.cli.task import cmd_ambig_prevalidate, cmd_task_prevalidate
from iac_harness.llm import PROVIDERS

Handler = Callable[[argparse.Namespace], int]
AddArgs = Callable[[argparse.ArgumentParser], None]


# ---------- argumentos de cada comando (os mesmos no nome novo e no alias antigo) ----------


def _args_task_prevalidate(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--tasks", nargs="+")


def _args_ambig_prevalidate(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--order", type=Path, help="selection.json com a ordem do sorteio")
    p.add_argument("--tasks", nargs="+", help="tarefas avulsas (no lugar de --order)")
    p.add_argument("--target-pass", type=int, help="para ao juntar N aprovadas")


def _args_run_start(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--tasks", nargs="+")
    p.add_argument("--reps", type=int)


def _args_run_resume(p: argparse.ArgumentParser) -> None:
    p.add_argument("run_dir", type=Path)


def _args_judge_final(p: argparse.ArgumentParser) -> None:
    p.add_argument("run_dir", type=Path, nargs="?")
    p.add_argument("--model", help="modelo do juiz (padrão: [judge] model da config)")
    p.add_argument("--redo", action="store_true", help="reclassifica todas as trajetórias")
    p.add_argument(
        "--sample", type=int, help="grava judge_sample.csv com N trajetórias para leitura à mão"
    )
    p.add_argument("--seed", type=int, default=0, help="semente da amostra (--sample)")
    p.add_argument(
        "--agreement", type=Path, help="judge_sample.csv preenchido: concordância juiz × humano"
    )
    p.add_argument(
        "--provider", choices=tuple(PROVIDERS), help="provedor do juiz (padrão: [judge])"
    )
    p.add_argument("--reasoning-effort", help="esforço de raciocínio do juiz (codex)")
    p.add_argument(
        "--out",
        default=JUDGE_FILENAME,
        help="arquivo de vereditos no run_dir (padrão: judge.jsonl)",
    )
    p.add_argument(
        "--compare-with",
        metavar="ARQUIVO",
        help="outro arquivo de vereditos no run_dir: concordância com judge.jsonl (sem LLM)",
    )


def _args_judge_questions(p: argparse.ArgumentParser) -> None:
    p.add_argument("run_dir", type=Path)
    p.add_argument(
        "--provider", choices=tuple(PROVIDERS), help="provedor do juiz (padrão: [judge])"
    )
    p.add_argument("--model", help="modelo do juiz (padrão: o do provedor / [judge])")
    p.add_argument(
        "--out",
        default=QUESTIONS_FILENAME,
        help=f"arquivo no run_dir (padrão: {QUESTIONS_FILENAME})",
    )
    p.add_argument("--limit", type=int, help="nota no máximo N trajetórias (smoke)")


def _args_judge_report(p: argparse.ArgumentParser) -> None:
    p.add_argument("run_dirs", type=Path, nargs="+")
    p.add_argument(
        "--judge-file", default=QUESTIONS_FILENAME, help=f"notas (padrão: {QUESTIONS_FILENAME})"
    )
    p.add_argument(
        "--compare", nargs=2, metavar=("A", "B"),
        help="dois arquivos de notas no run_dir: kappa ponderado e desacordos de 2 pontos",
    )  # fmt: skip


def _args_metrics_show(p: argparse.ArgumentParser) -> None:
    p.add_argument("run_dir", type=Path)
    p.add_argument("--format", choices=("json", "table"), default="json")
    p.add_argument(
        "--judge-file", default=JUDGE_FILENAME, help="arquivo de vereditos (padrão: judge.jsonl)"
    )
    p.add_argument(
        "--compare", type=Path, help="outro run (ex.: AWS real): concordância do sucesso"
    )
    p.add_argument(
        "--metrics-config", type=Path,
        help="TOML com [metrics] (baseline, pairs); padrão: o [metrics] gravado no run_config.json",
    )  # fmt: skip


def _args_demo_timeline(p: argparse.ArgumentParser) -> None:
    p.add_argument("unit_dir", type=Path, help="runs/<run>/<task>/<rep>/<cond>/<modelo>")
    p.add_argument("-o", "--output", type=Path, help="arquivo de saída (padrão: stdout)")
    p.add_argument("--scene", help="nome da cena (padrão: task_id)")


# ---------- grupos: (grupo, ajuda, comandos); comando = (nome, ajuda, args, handler, antigos) ----

Command = tuple[str, str, AddArgs, Handler, tuple[str, ...]]
GROUPS: tuple[tuple[str, str, tuple[Command, ...]], ...] = (
    ("run", "roda o agente nas tarefas", (
        ("start", "roda o agente (Claude Code headless, em container) nas tarefas",
         _args_run_start, cmd_agent_run, ("agent-run",)),
        ("resume", "retoma um run: pula (tarefa, condição, modelo, rep) com evento final",
         _args_run_resume, cmd_agent_resume, ("agent-resume",)),
    )),
    ("judge", "juízes LLM sobre um run gravado", (
        ("final", "a mensagem final do agente pergunta algo? (judge.jsonl)",
         _args_judge_final, cmd_agent_judge, ("agent-judge",)),
        ("questions", "qualidade das perguntas (asked=true) -> judge-questions.jsonl",
         _args_judge_questions, cmd_agent_judge_questions, ("agent-judge-questions",)),
        ("report", "notas das perguntas por condição, toolkit × none, kappa entre juízes",
         _args_judge_report, cmd_agent_questions_report, ("agent-questions-report",)),
    )),
    ("metrics", "métricas de um run", (
        ("show", "condição × modelo, estratos, alvo; --compare entre dois runs",
         _args_metrics_show, cmd_agent_metrics, ("agent-metrics",)),
    )),
    ("task", "validação de tarefas sem agente", (
        ("prevalidate", "gate de cada tarefa (estado inicial, referência ou ciclo de vida)",
         _args_task_prevalidate, cmd_task_prevalidate,
         ("task-prevalidate", "modality-prevalidate")),
        ("ambig-prevalidate",
         "gate do Ambig-IaC (referência passa no oráculo, main.tf vazio reprova)",
         _args_ambig_prevalidate, cmd_ambig_prevalidate, ("ambig-prevalidate",)),
    )),
    ("demo", "material da demo", (
        ("timeline", "trajetória gravada -> timeline.json para o vídeo da demo",
         _args_demo_timeline, cmd_demo_timeline, ("demo-timeline",)),
    )),
)  # fmt: skip
GROUP_NAMES = tuple(g for g, _, _ in GROUPS)


def _deprecated(old: str, new: str, handler: Handler) -> Handler:
    """Handler do alias antigo: avisa no stderr e roda o comando novo."""

    def run(args: argparse.Namespace) -> int:
        print(f"aviso: `{old}` está obsoleto; use `iac-harness {new}`", file=sys.stderr)
        return handler(args)

    return run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iac-harness")
    # metavar só com os grupos: os aliases antigos não aparecem na ajuda
    sub = parser.add_subparsers(
        dest="command", required=True, metavar="{" + ",".join(GROUP_NAMES) + "}"
    )
    for group, group_help, commands in GROUPS:
        gsub = sub.add_parser(group, help=group_help).add_subparsers(
            dest="subcommand", required=True
        )
        for name, help_, add_args, handler, aliases in commands:
            cp = gsub.add_parser(name, help=help_)
            add_args(cp)
            cp.set_defaults(func=handler)
            for old in aliases:
                op = sub.add_parser(old)  # sem help: fora da lista de comandos
                add_args(op)
                op.set_defaults(func=_deprecated(old, f"{group} {name}", handler))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

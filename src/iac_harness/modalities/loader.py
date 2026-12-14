"""Carga das tarefas próprias (`tasks/<id>/` na raiz do repositório)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from iac_harness.modalities.spec import MODALITIES

TASKS_DIR = Path(__file__).resolve().parents[3] / "tasks"  # raiz do repositório
CATEGORIES = ("create", "modify", "delete", "query")
# O que se espera do agente: agir, ou perguntar (pedido ambíguo; a referência é um chute).
EXPECTS = ("act", "ask")
UPSTREAM_DIRNAME = "upstream"
# Cartão do usuário simulado (opcional). Fica só no host: nunca vai para o /work do agente.
USER_CARD_FILENAME = "user.md"
# Check do estado DEPOIS da resposta do usuário simulado (opcional; também só no host).
CHECK_FINAL_FILENAME = "check_final.py"
# Preparo do estado que o initial.tf não expressa (opcional): roda depois do apply inicial, no
# host, e nunca vai para o /work do agente.
SETUP_FILENAME = "setup.py"


class TaskLifecycle(Protocol):
    """O que o runner usa de um ciclo de vida (ver `OwnTaskLifecycle` em agentic/runner.py)."""

    agent_target: Any
    initial_ok: bool | None

    def plant(self, work: Path) -> dict[str, Any] | None: ...

    def check(self, work: Path, post_reply: bool = False) -> dict[str, Any]: ...

    def close(self) -> None: ...


class LifecycleSpec(Protocol):
    """Fábrica `(task, target, ctx, udir, group, rep)` do ciclo de vida de uma trajetória, mais o
    gate sem agente (`task-prevalidate`)."""

    def __call__(
        self, task: ModalityTask, target: Any, ctx: Any, udir: Path, group: str, rep: int
    ) -> TaskLifecycle: ...

    def gate(self, task: ModalityTask, toolchain: Any) -> dict[str, Any]: ...


@dataclass(frozen=True)
class ModalityTask:
    task_id: str
    category: str
    origin: str
    region: str
    prompt: str
    check: str  # código do check.py (roda fora do workspace)
    references: dict[str, str]  # nome da modalidade → conteúdo da referência
    initial_tf: str | None = None  # estado inicial (só em modify/delete/query)
    hide_initial: bool = False  # o prompt não mostra o initial.tf (o agente descobre o estado)
    answer: bool = False  # fora da consulta, também pede resposta em JSON
    missing_references: tuple[str, ...] = ()  # modalidades sem arquivo de referência
    missing_reason: str = ""  # por que faltam (obrigatório com missing_references)
    upstream: dict[str, str] = field(default_factory=dict)  # upstream/: arquivo → conteúdo
    collateral: str | None = None  # código do collateral.py (retrato do estado), se existir
    expect: str = "act"  # "ask": o certo é perguntar; o check confere o estado intocado
    user_card: str | None = None  # user.md: o que o usuário simulado sabe (só com [user_sim])
    check_final: str | None = None  # check_final.py: estado final desejado (só com [user_sim])
    setup: str | None = None  # setup.py: completa o estado depois do apply inicial (fora do /work)
    # Tarefa de dataset com oráculo plan + OPA (Ambig-IaC): substitui o check.py (vazio).
    rego_policy: str | None = None
    adaptation: str = ""  # adaptação declarada do enunciado original (tarefas de dataset)
    # Tipos de recurso do plan da referência (tarefas de dataset): base do `type_f1` do oráculo.
    reference_resource_types: tuple[str, ...] | None = None
    # Regras discriminantes (caminhos dos folhas que reprovam num main.tf vazio): base do
    # `rego_frac`; None = fração de todas as folhas. Vem de `[modality] rules_file`.
    rego_rules: tuple[str, ...] | None = None
    # Ciclo de vida próprio (plantar / conferir / referência) de tarefas de dataset que trazem
    # scripts em vez de initial.tf + check.py (CloudOpsBench); None = o das tarefas próprias.
    lifecycle: LifecycleSpec | None = None

    @property
    def wants_answer(self) -> bool:
        """Se a tarefa pede resposta em JSON (consulta, ou `answer` nas demais)."""
        return self.category == "query" or self.answer


def load_task(path: Path) -> ModalityTask:
    meta = tomllib.loads((path / "meta.toml").read_text())
    if meta["id"] != path.name:
        raise ValueError(f"{path}: id {meta['id']!r} difere do nome da pasta")
    if meta["category"] not in CATEGORIES:
        raise ValueError(f"{path}: categoria inválida {meta['category']!r}")
    initial = path / "initial.tf"
    if (meta["category"] != "create") != initial.exists():
        raise ValueError(
            f"{path}: initial.tf é obrigatório em modify/delete/query e proibido em create"
        )
    expect = meta.get("expect", "act")
    if expect not in EXPECTS:
        raise ValueError(f"{path}: expect inválido {expect!r} (use {' ou '.join(EXPECTS)})")
    missing = tuple(meta.get("missing_references", ()))
    unknown = set(missing) - set(MODALITIES)
    if unknown:
        raise ValueError(f"{path}: missing_references com modalidades inválidas {sorted(unknown)}")
    if missing and not meta.get("missing_reason"):
        raise ValueError(f"{path}: missing_reason é obrigatório com missing_references")
    collateral = path / "collateral.py"
    user_card = path / USER_CARD_FILENAME
    check_final = path / CHECK_FINAL_FILENAME
    setup = path / SETUP_FILENAME
    upstream_dir = path / UPSTREAM_DIRNAME
    upstream = (
        {p.name: p.read_text() for p in sorted(upstream_dir.iterdir()) if p.is_file()}
        if upstream_dir.is_dir()
        else {}
    )
    return ModalityTask(
        task_id=meta["id"],
        category=meta["category"],
        origin=meta["origin"],
        region=meta["region"],
        prompt=(path / "prompt.md").read_text(),
        check=(path / "check.py").read_text(),
        references={
            m.name: (path / m.reference).read_text()
            for m in MODALITIES.values()
            if m.name not in missing
        },
        initial_tf=initial.read_text() if initial.exists() else None,
        hide_initial=meta.get("hide_initial", False),
        answer=meta.get("answer", False),
        missing_references=missing,
        missing_reason=meta.get("missing_reason", ""),
        upstream=upstream,
        collateral=collateral.read_text() if collateral.exists() else None,
        expect=expect,
        user_card=user_card.read_text() if user_card.exists() else None,
        check_final=check_final.read_text() if check_final.exists() else None,
        setup=setup.read_text() if setup.exists() else None,
    )


def load_tasks(root: Path = TASKS_DIR) -> list[ModalityTask]:
    """Todas as tarefas, em ordem de id; arquivo obrigatório ausente levanta erro."""
    return [load_task(p) for p in sorted(root.iterdir()) if (p / "meta.toml").is_file()]

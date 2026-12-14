"""Montagem do agent-run a partir da config: agente, alvos, juiz, usuário simulado, plano e
procedência (raiz de composição dos comandos agent-*)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, NamedTuple

from iac_harness.agentic.agents import AGENTS, DEFAULT_AGENT_IMAGE, ClaudeCodeAgent, CodingAgent
from iac_harness.agentic.conditions import DEFAULT_ROOT, load_toolkits, resolve_toolkit
from iac_harness.agentic.judge import Judge, LlmJudge
from iac_harness.agentic.runner import (
    AGENT_PROMPT_VERSION,
    AgentRunContext,
)
from iac_harness.agentic.strata import DEFAULT_STRATA_FILE, load_strata
from iac_harness.agentic.targets import FLOCI_WORKERS, Target
from iac_harness.agentic.user_sim import DEFAULT_MAX_REPLIES, USER_SIM_PROMPT_VERSION, UserSimulator
from iac_harness.cli.common import (
    _task_source,
    build_executor,
    build_toolchain,
)
from iac_harness.cli.provenance import _git_provenance, _sandbox_provenance
from iac_harness.executors.aws import RealAwsExecutor
from iac_harness.executors.aws_emulator import AwsEmulatorExecutor
from iac_harness.executors.floci import UNSUPPORTED_PATTERNS_VERSION
from iac_harness.feedback import DEFAULT_MAX_CHARS
from iac_harness.llm import TextModel, build_text_model, default_model

# Raiz do registro e dos plugins dos toolkits (toolkit/, third_party/).
AGENT_PLUGIN_ROOT = DEFAULT_ROOT


# Provedores que valiam antes de `provider` ser obrigatório (só para runs já gravados).
_LEGACY_PROVIDERS = {"judge": "anthropic", "user_sim": "codex"}


def _recorded_run_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Cópia da config de um run gravado, com os provedores históricos onde faltam.

    Vale só para runs gravados antes de `provider`/`model` serem obrigatórios em `[judge]` e
    `[user_sim]` (então o juiz era Anthropic e o usuário simulado, Codex, com o modelo padrão do
    provedor). Configs novas (`--config`) não passam aqui e seguem exigindo as duas chaves.
    """
    out = dict(cfg)
    for name, provider in _LEGACY_PROVIDERS.items():
        if name == "user_sim" and name not in cfg:
            continue  # sem [user_sim] não há usuário simulado a preencher
        section = dict(cfg.get(name, {}))
        section.setdefault("provider", provider)
        section.setdefault("model", default_model(section["provider"]))
        out[name] = section
    return out


def _agentic_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    ag = cfg.get("agentic")
    if not ag:
        raise SystemExit("erro: config sem a seção [agentic]")
    unknown = set(ag.get("conditions", [])) - set(load_toolkits(AGENT_PLUGIN_ROOT))
    if unknown:
        raise SystemExit(f"condições desconhecidas: {sorted(unknown)}")
    return ag


def _agent_workers(cfg: dict[str, Any]) -> int:
    """W workers, um por Floci; os alvos aws (o sweep é da conta inteira) e aws-emulator (um
    container só, por enquanto) rodam em série."""
    workers = int(cfg["agentic"].get("workers", 1))
    kind = cfg.get("sandbox", {}).get("kind")
    if kind in (RealAwsExecutor.KIND, AwsEmulatorExecutor.KIND):
        if workers != 1:
            print(f"aviso: alvo {kind} força workers = 1 (config pedia {workers})",
                  file=sys.stderr)  # fmt: skip
        return 1
    if not 1 <= workers <= len(FLOCI_WORKERS):
        raise SystemExit(f"erro: workers deve estar entre 1 e {len(FLOCI_WORKERS)}")
    return workers


def _worker_cfg(cfg: dict[str, Any], worker: int) -> dict[str, Any]:
    """Config do worker `worker` (0 = o Floci da config; 1.. = floci2.., compose agent-workers)."""
    if worker == 0:
        return cfg
    floci = FLOCI_WORKERS[worker]
    sandbox = {
        **cfg.get("sandbox", {}),
        "endpoint": floci.endpoint,
        "host_endpoint": floci.host_endpoint,
        "container": floci.container,
    }
    return {**cfg, "sandbox": sandbox}


def _build_target(cfg: dict[str, Any]) -> Target:
    return build_executor(cfg, build_toolchain(cfg), allow_real_aws=True).agent_target()


def _build_targets(cfg: dict[str, Any]) -> list[Target]:
    """Um alvo por worker, montados uma vez por comando."""
    return [_build_target(_worker_cfg(cfg, i)) for i in range(_agent_workers(cfg))]


def _build_agent(cfg: dict[str, Any]) -> CodingAgent:
    ag = cfg["agentic"]
    name = ag.get("agent", ClaudeCodeAgent.name)
    if name not in AGENTS:
        raise SystemExit(f"erro: agente desconhecido {name!r} (use um de {sorted(AGENTS)})")
    return AGENTS[name](
        image=ag.get("image", DEFAULT_AGENT_IMAGE),
        max_turns=ag.get("max_turns", 60),
        timeout_s=ag.get("timeout_s", 1200),
    )


def _build_judge(
    section: dict[str, Any],
    model: str | None = None,
    provider: str | None = None,
    reasoning_effort: str | None = None,
) -> Judge:
    """Juiz da seção `[judge]` (`provider` e `model` obrigatórios, sem padrão escondido).

    `provider` sobrescreve o da config; se difere dele, o `model` da config não é herdado
    (vale o padrão do provedor escolhido na CLI, a menos que `model` seja dado).
    """
    section = _judge_section(section, model, provider, reasoning_effort)
    return LlmJudge(llm=_text_model(section, "judge"))


def _text_model(section: dict[str, Any], name: str) -> TextModel:
    """Modelo de texto da seção `[name]`; chave ausente ou provedor desconhecido encerra."""
    try:
        return build_text_model(section)
    except ValueError as exc:
        raise SystemExit(f"erro: [{name}] {exc}") from exc


def _judge_section(
    section: dict[str, Any],
    model: str | None = None,
    provider: str | None = None,
    reasoning_effort: str | None = None,
) -> dict[str, Any]:
    """Seção `[judge]` com as opções da CLI por cima (regras em `_build_judge`)."""
    if provider and provider != section.get("provider"):
        section = {k: v for k, v in section.items() if k != "model"}
        model = model or default_model(provider)
    return {
        **section,
        **({"provider": provider} if provider else {}),
        **({"model": model} if model else {}),
        **({"reasoning_effort": reasoning_effort} if reasoning_effort else {}),
    }


class UserSimSetup(NamedTuple):
    """Usuário simulado e o juiz inline que classifica a mensagem do agente."""

    simulator: UserSimulator
    judge: Judge


def _build_user_sim(cfg: dict[str, Any]) -> UserSimSetup | None:
    """Usuário simulado e o juiz inline que decide se o agente perguntou; None sem `[user_sim]`."""
    section = cfg.get("user_sim")
    if section is None:
        return None
    if section.get("max_replies", DEFAULT_MAX_REPLIES) < 1:
        raise SystemExit("erro: [user_sim] max_replies deve ser >= 1")
    llm = _text_model(section, "user_sim")
    sim = UserSimulator(
        llm,
        section.get("max_replies", DEFAULT_MAX_REPLIES),
        section.get("prompt_version", USER_SIM_PROMPT_VERSION),
    )
    return UserSimSetup(sim, _build_judge(cfg.get("judge", {})))


def _agent_plan(cfg: dict[str, Any], tasks: list[Any], reps: int) -> list[tuple]:
    """Unidades (tarefa, condição, modelo, rep); rep externo, como no modality-run."""
    ag = cfg["agentic"]
    return [
        (t, c, m, r)
        for r in range(1, reps + 1)
        for t in tasks
        for m in ag["models"]
        for c in ag["conditions"]
    ]


def _agent_context(
    cfg: dict[str, Any], runs_dir: Path, run_id: str, agent: CodingAgent,
    user_sim: UserSimSetup | None = None,
) -> AgentRunContext:  # fmt: skip
    """Contexto do runner a partir de `[agentic]` e `[feedback]`; falha cedo se faltar plugin."""
    ag = cfg["agentic"]
    strata = load_strata(Path(ag.get("strata_file", DEFAULT_STRATA_FILE)))
    for cond in ag["conditions"]:  # falha cedo: plugin ausente
        resolve_toolkit(cond, AGENT_PLUGIN_ROOT)
    return AgentRunContext(
        run_id=run_id, runs_dir=runs_dir, agent=agent,
        plugin_root=AGENT_PLUGIN_ROOT, strata=strata,
        max_chars=cfg.get("feedback", {}).get("max_chars", DEFAULT_MAX_CHARS),
        user_sim=user_sim.simulator if user_sim else None,
        sim_judge=user_sim.judge if user_sim else None,
    )  # fmt: skip


def _agent_run_config(
    cfg: dict[str, Any], tasks: list[Any], reps: int, run_dir: Path, agent: CodingAgent,
    targets: list[Target], user_sim: UserSimSetup | None = None,
) -> dict[str, Any]:  # fmt: skip
    toolchain, executor = targets[0].toolchain, targets[0].executor
    sim_provenance = (
        {"user_sim": user_sim.simulator.params, "user_sim_judge": user_sim.judge.params}
        if user_sim
        else {}
    )
    source_provenance = _task_source(cfg).provenance()
    dataset = {"dataset": source_provenance} if source_provenance else {}
    return {
        **sim_provenance,
        **dataset,
        "config": cfg,
        "reps": reps,
        "tasks": [t.task_id for t in tasks],
        "conditions": cfg["agentic"]["conditions"],
        "models": cfg["agentic"]["models"],
        "workers": len(targets),
        "prompt_version": AGENT_PROMPT_VERSION,
        **_git_provenance(),
        "versions": {
            **toolchain.versions(run_dir),
            "toolchain_image": toolchain.image,
            "unsupported_patterns": UNSUPPORTED_PATTERNS_VERSION,
            **agent.version(),
            **_sandbox_provenance(executor),
        },
    }

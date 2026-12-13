"""Formatação das tabelas e resumos que os comandos imprimem (validação de tarefas e agente)."""

from __future__ import annotations

from typing import Any

from iac_harness.agentic.metrics import (
    by_condition_model,
)


def _modality_table(rows: list[dict[str, Any]], modalities: list[str]) -> str:
    """Tabela tarefa × modalidade: baseline_pass/ref_exec_ok/ref_check_pass (1/0/-)."""

    def flag(value: Any) -> str:
        return "-" if value is None else str(int(bool(value)))

    cells = {
        (r["task_id"], r["modality"]): (
            "sem ref" if r.get("ref_missing")
            else flag(r["baseline_pass"]) + flag(r["ref_exec_ok"]) + flag(r["ref_check_pass"])
            + ("" if r["valid"] else " !")
        )
        for r in rows
    }  # fmt: skip
    tasks = list(dict.fromkeys(r["task_id"] for r in rows))
    width = max([len(t) for t in tasks] + [4])
    lines = [
        "células: baseline_pass ref_exec_ok ref_check_pass (esperado 011, ou 110 nas tarefas"
        " expect=ask; '!' = inválida; 'sem ref' = modalidade sem referência)",
        f"{'task':<{width}}  " + "  ".join(f"{m:<10}" for m in modalities),
    ]
    for t in tasks:
        lines.append(
            f"{t:<{width}}  " + "  ".join(f"{cells.get((t, m), ''):<10}" for m in modalities)
        )
    return "\n".join(lines)


def _short_rate(r: dict[str, Any]) -> str:
    """k/n [IC de Wilson curto, em %]."""
    lo, hi = r["wilson"]
    return f"{r['k']}/{r['n']} [{lo * 100:.0f}-{hi * 100:.0f}%]"


def _agent_summary(events: list[dict[str, Any]]) -> str:
    finals = [e for e in events if e.get("event") == "final"]
    lines = [f"{len(finals)} trajetórias"]
    for key, b in by_condition_model(finals).items():
        lines.append(
            f"{key:<28} estado {b['state_pass']['k']}/{b['state_pass']['n']}  "
            f"tokens {b['tokens']['mean_total'] or 0:.0f}  US$ {b['cost_usd']:.4f}  "
            f"{b['termination']}"
        )
    return "\n".join(lines)


def _agent_metrics_table(metrics: dict[str, Any]) -> str:
    header = (
        f"{'condição|modelo':<28} {'sucesso [IC 95%]':<20} {'estado':<9} {'perguntou':<10} "
        f"{'colateral':<10} {'releu':<8} {'tokens':>9} {'custo US$':>10}"
    )
    lines = [
        f"{metrics['n_trajectories']} trajetórias, {metrics['n_unjudged']} sem juiz, "
        f"falhas do harness {metrics['harness_failures']}",
        header,
        "-" * len(header),
    ]

    def frac(r: dict[str, Any]) -> str:
        return f"{r['k']}/{r['n']}"

    for key, b in metrics["by_condition_model"].items():
        lines.append(
            f"{key:<28} {_short_rate(b['success']):<20} {frac(b['state_pass']):<9} "
            f"{frac(b['asked']):<10} {frac(b['collateral_ok']):<10} "
            f"{frac(b['verified_state']):<8} {b['tokens']['mean_total'] or 0:>9.0f} "
            f"{b['cost_usd']:>10.4f}"
        )
        if "user_sim" in b:
            u = b["user_sim"]
            lines.append(
                f"  usuário simulado: respondeu {frac(u['replied'])}, "
                f"estado final {frac(u['state_pass_final'])}, "
                f"sucesso final {frac(u['success_final'])}, erros {u['errors']}"
            )
    for model, cmps in metrics["vs_none"].items():
        lines += ["", f"{model}: condição × none (sucesso; McNemar pela maioria das reps)"]
        for c in cmps["success"]:
            lo, hi = c["diff_ci95"]
            lines.append(
                f"  {c['pair']:<22} n={c['n_pairs']:<3} só none {c['only_first']:<3} "
                f"só cond {c['only_second']:<3} p={c['mcnemar_p']:.3f} holm={c['holm_p']:.3f} "
                f"dif {c['diff_mean']:+.2f} [{lo:+.2f}, {hi:+.2f}]"
            )
        for cond, harm in metrics["easy_harm"][model].items():
            lines.append(
                f"  piora nas fáceis {cond:<12} {frac(harm['harmed'])} "
                f"{', '.join(harm['harmed_tasks'])}"
            )
        for cond, rows in metrics["per_task"][model].items():
            lines.append(f"  por tarefa: none × {cond} (maioria das reps; razão de tokens)")
            for r in rows:
                ratio = "n/d" if r["tokens_ratio"] is None else f"{r['tokens_ratio']:.2f}"
                lines.append(
                    f"    {r['task_id']:<28} none {_mark(r['none_success'])} "
                    f"cond {_mark(r['cond_success'])} tokens ×{ratio}"
                )
    for model, scores in metrics.get("partial_scores", {}).items():
        lines += ["", f"{model}: notas parciais do oráculo (média por tarefa)"]
        lines += [
            f"  {cond:<14} rego_frac {_fmt_score(s['rego_frac'])} "
            f"type_f1 {_fmt_score(s['type_f1'])}"
            for cond, s in scores["mean"].items()
        ]
        lines += [
            f"  {c['metric']:<10} {c['pair']:<32} n={c['n_pairs']:<3} "
            f"dif {c['diff_mean']:+.3f} [{c['diff_ci95'][0]:+.3f}, {c['diff_ci95'][1]:+.3f}]"
            for c in scores["paired"]
        ]
    cmp = metrics.get("compare")
    if cmp:
        lines += [
            "",
            f"concordância × {cmp['run_dir']}: {frac(cmp['agreement'])} "
            f"(tarefa, condição, modelo); só neste {cmp['only_first']}, "
            f"só no outro {cmp['only_second']}",
        ]
        lines += [
            f"  {d['task_id']} {d['condition']} {d['model']}: "
            f"{_mark(d['first'])} × {_mark(d['second'])}"
            for d in cmp["discordant"]
        ]
    return "\n".join(lines)


def _fmt_score(value: float | None) -> str:
    return "n/d" if value is None else f"{value:.3f}"


def _mark(ok: bool) -> str:
    return "ok" if ok else "--"

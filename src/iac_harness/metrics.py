"""Métricas recalculadas a partir do JSONL (sem ler logs textuais). Estatística só com stdlib."""

from __future__ import annotations

import json
import math
import random
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

# Preço em US$ por milhão de tokens: {model_id: (entrada, saída)}.
PriceTable = dict[str, tuple[float, float]]
Row = dict[str, Any]

BOOTSTRAP_SEED = 0
BOOTSTRAP_ITERATIONS = 2000


# ---------- estatística ----------


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de Wilson para uma proporção."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def mcnemar_exact(b: int, c: int) -> float:
    """p-valor bicaudal do McNemar exato (binomial sobre os pares discordantes)."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * tail)


def paired_bootstrap(
    a: dict[str, float],
    b: dict[str, float],
    n_boot: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float, float, float]:
    """Diferença média (b - a) e IC 95%, reamostrando tarefas com seed fixo."""
    tasks = sorted(set(a) & set(b))
    if not tasks:
        return (0.0, 0.0, 0.0)
    diffs = [b[t] - a[t] for t in tasks]
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n_boot))
    lo = means[int(0.025 * (n_boot - 1))]
    hi = means[int(math.ceil(0.975 * (n_boot - 1)))]
    return (sum(diffs) / len(diffs), lo, hi)


def holm(pvalues: list[float]) -> list[float]:
    """Ajuste de Holm-Bonferroni, na ordem original."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


# ---------- leitura ----------


def load_events(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _rate(k: int, n: int) -> dict[str, Any]:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": k / n if n else None, "wilson": [lo, hi]}


def _success(e: dict[str, Any]) -> bool:
    return bool(e["success"])


def _repair_tokens(e: dict[str, Any], *, shared: bool = True) -> tuple[int, int]:
    """Tokens (entrada, saída) de um FinalRecord do pipeline legado (A/B/C, tag `v1.0.0`): os do
    repair da condição, mais os da tentativa 1 compartilhada se `shared`."""
    t_in, t_out = e["repair_input_tokens"], e["repair_output_tokens"]
    if shared:
        t_in += e["shared_input_tokens"]
        t_out += e["shared_output_tokens"]
    return t_in, t_out


def _cost(rows: list[dict[str, Any]], prices: PriceTable, *, shared: bool = True) -> float:
    total = 0.0
    for e in rows:
        price = prices.get(e["model_id"])
        if price:
            t_in, t_out = _repair_tokens(e, shared=shared)
            total += (t_in * price[0] + t_out * price[1]) / 1_000_000
    return total


# ---------- blocos por tarefa e por conjunto de trajetórias ----------


def _first_attempt(e: Row) -> bool:
    # Equivalente ao pass@1 sem repair: sucesso já na primeira tentativa.
    return bool(e["success"]) and e["attempts"] == 1


def _per_task(rows: list[Row], value: Callable[[Row], float]) -> dict[str, float]:
    by_task: dict[str, list[float]] = defaultdict(list)
    for e in rows:
        by_task[e["task_id"]].append(value(e))
    return {t: statistics.fmean(v) for t, v in by_task.items()}


def _task_majority(rows: list[Row], ok: Callable[[Row], bool]) -> dict[str, bool]:
    """task_id → maioria das reps com sucesso (empate, só possível com N par, conta como falha)."""
    by_task: dict[str, list[bool]] = defaultdict(list)
    for e in rows:
        by_task[e["task_id"]].append(ok(e))
    return {t: sum(v) * 2 > len(v) for t, v in by_task.items()}


def _block(
    rows: list[Row],
    failed_exec: set[tuple[str, str, int]],
    unsupported: Counter[tuple[str, str, int]],
    local_exec: Counter[tuple[str, str, int]],
    difficulty: dict[str, int] | None,
    prices: PriceTable,
) -> dict[str, Any]:
    """Métricas de um conjunto de trajetórias (uma modalidade, global ou de uma categoria)."""
    n = len(rows)
    by_task: dict[str, list[bool]] = defaultdict(list)
    by_rep: dict[int, list[bool]] = defaultdict(list)
    by_difficulty: dict[int, list[bool]] = defaultdict(list)
    for e in rows:
        by_task[e["task_id"]].append(_success(e))
        by_rep[e["rep"]].append(_success(e))
        if difficulty and e["task_id"] in difficulty:
            by_difficulty[difficulty[e["task_id"]]].append(_success(e))
    task_rates = [sum(v) / len(v) for v in by_task.values()]
    rep_rates = [sum(v) / len(v) for v in by_rep.values()]
    unstable = sum(1 for v in by_task.values() if 0 < sum(v) < len(v))
    wins = [e["attempts"] for e in rows if _success(e)]
    keys = [(e["task_id"], e["modality"], e["rep"]) for e in rows]
    # repair: trajetórias com alguma tentativa que falhou a execução e que terminaram em sucesso
    repaired = [e for e, k in zip(rows, keys, strict=True) if k in failed_exec]
    tok = {f: sum(e[f"{f}_tokens"] for e in rows) for f in ("input", "output", "total")}
    return {
        "success": _rate(sum(map(_success, rows)), n),
        "state_pass": _rate(sum(bool(e["check_pass"]) for e in rows), n),
        "first_attempt_success": _rate(sum(map(_first_attempt, rows)), n),
        "success_per_rep": {str(r): _rate(sum(v), len(v)) for r, v in sorted(by_rep.items())},
        "mean_task_pass_rate": statistics.fmean(task_rates) if task_rates else None,
        "rep_stdev": statistics.stdev(rep_rates) if len(rep_rates) > 1 else None,
        "unstable_task_fraction": unstable / len(by_task) if by_task else None,
        "attempts_to_success": statistics.fmean(wins) if wins else None,
        "mean_attempts": statistics.fmean(e["attempts"] for e in rows) if rows else None,
        "by_difficulty": {str(d): _rate(sum(v), len(v)) for d, v in sorted(by_difficulty.items())},
        "repair_rate": _rate(sum(map(_success, repaired)), len(repaired)),
        "unsupported_attempts": sum(unsupported[k] for k in keys),
        # Terraform com provisioner local-exec (tentativas e trajetórias com alguma tentativa)
        "local_exec_attempts": sum(local_exec[k] for k in keys),
        "local_exec_trajectories": sum(1 for k in keys if local_exec[k]),
        "tokens": {
            **tok,
            **{f"mean_{f}": (v / n if n else None) for f, v in tok.items()},
        },
        # Mesma fórmula do A/B/C: os tokens da trajetória entram como os "de repair", sem parcela
        # compartilhada (cada modalidade gera do zero).
        "cost_usd": _cost(
            [
                {
                    "model_id": e["model_id"],
                    "repair_input_tokens": e["input_tokens"],
                    "repair_output_tokens": e["output_tokens"],
                }
                for e in rows
            ],
            prices,
            shared=False,
        ),
        "termination": dict(sorted(Counter(e["termination"] for e in rows).items())),
    }

"""Estatística pura (só stdlib): estimadores sem conhecimento de trajetória, tarefa ou juiz."""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Hashable, Sequence

BOOTSTRAP_SEED = 0
BOOTSTRAP_ITERATIONS = 2000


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
    """Diferença média (b - a) e IC 95%, reamostrando as chaves comuns com seed fixo."""
    keys = sorted(set(a) & set(b))
    if not keys:
        return (0.0, 0.0, 0.0)
    diffs = [b[k] - a[k] for k in keys]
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


def cohen_kappa(pairs: Sequence[tuple[Hashable, Hashable]]) -> float | None:
    """Kappa de Cohen entre dois rotuladores; None sem pares ou com pe == 1."""
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(first[k] * second[k] for k in first) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)


def weighted_kappa(pairs: Sequence[tuple[int, int]], categories: Sequence[int]) -> float | None:
    """Kappa de Cohen ponderado (pesos quadráticos) numa escala ordinal; None sem pares ou com
    esperado = 0."""
    n = len(pairs)
    if not n:
        return None
    span = (categories[-1] - categories[0]) ** 2
    pa = {k: sum(a == k for a, _ in pairs) / n for k in categories}
    pb = {k: sum(b == k for _, b in pairs) / n for k in categories}
    observed = sum((a - b) ** 2 / span for a, b in pairs) / n
    expected = sum((i - j) ** 2 / span * pa[i] * pb[j] for i in categories for j in categories)
    return None if expected == 0 else 1 - observed / expected

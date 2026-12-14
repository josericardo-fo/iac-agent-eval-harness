"""Estimadores de `iac_harness.stats` (wilson, mcnemar e holm já em test_recorder_metrics)."""

from __future__ import annotations

import pytest

from iac_harness import metrics, stats


def test_cohen_kappa_hand_computed():
    # 10 pares: concordância 0,7; marginais (6, 4) × (5, 5) → pe = 0,5; kappa = 0,4
    pairs = [("y", "y")] * 4 + [("n", "n")] * 3 + [("y", "n")] * 2 + [("n", "y")]
    assert stats.cohen_kappa(pairs) == pytest.approx(0.4)


def test_cohen_kappa_undefined_cases():
    assert stats.cohen_kappa([]) is None
    assert stats.cohen_kappa([("a", "a"), ("a", "a")]) is None  # pe == 1


def test_weighted_kappa_takes_the_scale_explicitly():
    assert stats.weighted_kappa([(0, 0), (1, 1), (2, 2), (2, 0)], (0, 1, 2)) == pytest.approx(
        5 / 13
    )


def test_paired_bootstrap_uses_common_keys_only():
    diff, lo, hi = stats.paired_bootstrap({"a": 0.0, "b": 1.0, "x": 9.0}, {"a": 1.0, "b": 1.0})
    assert diff == pytest.approx(0.5) and 0.0 <= lo <= diff <= hi <= 1.0


def test_metrics_reexports_the_same_estimators():
    for name in ("wilson", "mcnemar_exact", "paired_bootstrap", "holm", "BOOTSTRAP_SEED"):
        assert getattr(metrics, name) is getattr(stats, name)

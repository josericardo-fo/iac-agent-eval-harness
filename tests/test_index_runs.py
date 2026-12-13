"""Classificação de backend no índice de runs (scripts/analysis/index_runs.py)."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def index_runs():
    # duckdb não é dependência do projeto; `_backend` é puro, então um stub basta para importar.
    stub = {} if "duckdb" in sys.modules else {"duckdb": types.ModuleType("duckdb")}
    with pytest.MonkeyPatch.context() as mp:
        for name, mod in stub.items():
            mp.setitem(sys.modules, name, mod)
        path = ROOT / "scripts" / "analysis" / "index_runs.py"
        spec = importlib.util.spec_from_file_location("index_runs", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("cfg", "backend"),
    [
        # runs novos: a procedência grava o kind e ela vence o resto
        ({"versions": {"sandbox_kind": "aws-emulator"}, "config": {}}, "aws-emulator"),
        (
            {
                "versions": {"sandbox_kind": "aws-emulator"},
                "config": {"sandbox": {"endpoint": "http://floci:4566"}},
            },
            "aws-emulator",
        ),
        ({"versions": {"sandbox_kind": "floci"}}, "floci"),
        # runs antigos continuam classificados como antes
        ({"config": {"sandbox": {"kind": "aws"}}}, "aws"),
        ({"config": {"sandbox": {"endpoint": "http://floci:4566"}}}, "floci"),
        ({"config": {"sandbox": {}}}, None),
        ({}, None),
    ],
)
def test_backend_prefers_recorded_sandbox_kind(index_runs, cfg, backend):
    assert index_runs._backend(cfg) == backend

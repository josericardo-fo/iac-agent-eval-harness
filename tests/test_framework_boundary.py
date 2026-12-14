"""O framework não conhece experimentos: nenhum id de experimento (E1 a E19) em src/iac_harness.

Exceções: valores gravados nos runs (prompt_version e o comentário que o cita), que não podem
mudar (docs/plano-refatoracao.md, seção 2).
"""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "iac_harness"
EXPERIMENT_ID = re.compile(r"\b[eE](1[0-9]|[1-9])\b")
RECORDED_VALUES = (
    '"e3-agent-v1"',
    '"e3-judge-v2"',
    '"e15-question-v1"',
    "padrão do e3-judge-v2",
)


def test_no_experiment_ids_in_framework():
    hits = []
    for path in sorted(SRC.rglob("*.py")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if EXPERIMENT_ID.search(line) and not any(v in line for v in RECORDED_VALUES):
                hits.append(f"{path.relative_to(SRC)}:{n}: {line.strip()}")
    assert hits == []

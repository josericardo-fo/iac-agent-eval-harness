"""Tipos de dados compartilhados. Sem dependência de I/O nem de SDKs.

Os registros do pipeline de feedback no loop (`AttemptRecord`, `FinalRecord`, `FinalStatus`,
`FirstFailure`) saíram em 12/2026; estão na tag `v1.0.0`. Os runs gravados por eles continuam
legíveis: os leitores tratam os eventos como dicionários.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Stage(StrEnum):
    # A ordem de declaração é a ordem da cadeia de avaliação comum.
    VALIDATE = "VALIDATE"
    PLAN = "PLAN"
    OPA = "OPA"
    SANDBOX = "SANDBOX"


class CheckStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNSUPPORTED = "UNSUPPORTED"
    SKIPPED = "SKIPPED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class TaskOracle:
    """Oráculo da tarefa: nunca é entregue ao agente."""

    reference_files: dict[str, str]
    rego_policy: str


@dataclass(frozen=True)
class Artifact:
    files: dict[str, str]

    @property
    def sha256(self) -> str:
        # Determinístico: independe da ordem de inserção dos arquivos.
        h = hashlib.sha256()
        for name in sorted(self.files):
            for part in (name, self.files[name]):
                data = part.encode()
                h.update(len(data).to_bytes(8, "big"))
                h.update(data)
        return h.hexdigest()


@dataclass(frozen=True)
class CheckResult:
    stage: Stage
    status: CheckStatus
    message: str = ""
    raw: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    duration_s: float = 0.0

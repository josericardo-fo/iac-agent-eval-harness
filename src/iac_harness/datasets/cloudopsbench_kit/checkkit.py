"""Shim do `checkkit` do CloudOpsBench (o real não é publicado), sobre boto3.

Mesma semântica do `scripts/fake_checkkit.py` deles: `check` registra e segue; `fail` e um
`require` reprovado param o check; `ok` levanta se algum check reprovou. A falha levanta
`VerificationFailure` com todas as mensagens, separadas por "; ".

Roda DENTRO da toolchain (boto3 da imagem): honra `AWS_ENDPOINT_URL` e a CA (`AWS_CA_BUNDLE`)
do ambiente, como qualquer client boto3. O boto3 só é importado quando usado, para o shim ser
testável no host. `results` guarda cada `check`/`require`/`fail` (equivalente ao
`/logs/verifier/checks.json` do runner deles).
"""

from __future__ import annotations

import json
import os
from typing import Any

SEED_FILENAME = "seed_state.json"


class VerificationFailure(AssertionError):
    pass


failures: list[str] = []
results: list[dict[str, Any]] = []
ok_message: str | None = None


def _stop() -> None:
    raise VerificationFailure("; ".join(failures))


def region() -> str:
    return os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"


def client(name: str, **kwargs: Any) -> Any:
    import boto3

    kwargs.setdefault("region_name", region())
    return boto3.client(name, **kwargs)


def resource(name: str, **kwargs: Any) -> Any:
    import boto3

    kwargs.setdefault("region_name", region())
    return boto3.resource(name, **kwargs)


def account_id() -> str:
    return client("sts").get_caller_identity()["Account"]


def seed() -> Any:
    """`seed_state.json` que o setup gravou no diretório de estado (cwd do check)."""
    path = os.path.join(os.environ.get("TASK_STATE_DIR", "."), SEED_FILENAME)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, list | tuple | set) else [value]


def check(condition: Any, message: Any) -> bool:
    passed = bool(condition)
    results.append({"kind": "check", "passed": passed, "message": str(message)})
    if not passed:
        failures.append(str(message))
    return passed


def fail(message: Any) -> None:
    results.append({"kind": "fail", "passed": False, "message": str(message)})
    failures.append(str(message))
    _stop()


def require(condition: Any, message: Any) -> None:
    if condition:
        results.append({"kind": "require", "passed": True, "message": str(message)})
    else:
        fail(message)


def ok(message: str = "") -> None:
    global ok_message
    if failures:
        _stop()
    ok_message = message

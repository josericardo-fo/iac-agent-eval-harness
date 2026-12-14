"""Survey de viabilidade do CloudOpsBench (Floci ou AWS Emulator), sem agente.

Para cada tarefa: reset do backend, setup.sh, check.py (espera FAIL), solution/solve.sh,
check.py (espera PASS). Resultados brutos em JSONL sob data/cloudopsbench-survey/.

Uso (a partir da raiz do repo):
    uv run python scripts/experiments/cloudopsbench_survey.py [--backend floci|aws-emulator]
        [--only NOME ...] [--timeout 300]

Backend aws-emulator: usa a imagem local `iac-harness-aws-emulator:1.0.1213` (Dockerfile e RPM
oficial em data/cloudopsbench-survey/aws-emulator-build, não há imagem publicada), um container
novo por tarefa (o emulador não tem reset), telemetria desligada, porta só em 127.0.0.1.

Pré-requisitos (floci): Floci no ar (`docker compose -f docker/compose.yaml up -d --wait floci`),
clone do CloudOpsBench em data/cloudopsbench/repo e venv com boto3 em
data/cloudopsbench-survey/venv (`uv venv data/cloudopsbench-survey/venv` +
`uv pip install --python data/cloudopsbench-survey/venv/bin/python boto3`).
O `checkkit` real não é publicado: o shim é o do harness (datasets/cloudopsbench_kit/), que
segue a semântica de scripts/fake_checkkit.py do CloudOpsBench, com boto3 no backend.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SURVEY = ROOT / "data" / "cloudopsbench-survey"
TASKS = ROOT / "data" / "cloudopsbench" / "repo" / "tasks" / "aws"
VENV_BIN = SURVEY / "venv" / "bin"
ENDPOINT = "http://127.0.0.1:4566"
CONTAINER = "iac-harness-floci-1"

# Backend AWS Emulator: container descartável por tarefa, HTTPS com CA própria.
EMU_IMAGE = "iac-harness-aws-emulator:1.0.1213"
EMU_CONTAINER = "iac-survey-aws-emulator"
EMU_PORT = 9297
EMU_ENDPOINT = f"https://127.0.0.1:{EMU_PORT}"
EMU_STATE = SURVEY / "aws-emulator-state"  # montado em ~/.aws/emulator do container
EMU_FILES = EMU_STATE / str(EMU_PORT)

# Shim do checkkit e executor do check: os mesmos arquivos do harness (uma só fonte da verdade);
# exit 0 = PASS, 1 = FAIL (VerificationFailure), 2 = erro.
KIT_DIR = ROOT / "src" / "iac_harness" / "datasets" / "cloudopsbench_kit"
KIT_FILES = ("checkkit.py", "run_check.py")

UNSUPPORTED = re.compile(
    r"not implemented|notimplemented|unknownoperation|invalidaction|unsupported operation|"
    r"unsupportedoperation|status\s?code:?\s*501|could not connect to the endpoint|"
    r"is not supported|not supported|UnrecognizedClient|InvalidRequest.*service",
    re.IGNORECASE,
)


def env_for(state_dir: Path, backend: str = "floci") -> dict[str, str]:
    """Ambiente isolado: só o backend local, credenciais dummy/do emulador, nada de AWS real."""
    keep = {k: os.environ[k] for k in ("HOME", "LANG", "TMPDIR") if k in os.environ}
    env = {
        **keep,
        # SURVEY_EXTRA_PATH: ferramentas fora do sistema (ex.: terraform baixado em data/tools/).
        "PATH": ":".join(
            p
            for p in (
                os.environ.get("SURVEY_EXTRA_PATH", ""),
                str(VENV_BIN),
                "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
            )
            if p
        ),
        "AWS_DEFAULT_REGION": "us-east-1",
        "AWS_REGION": "us-east-1",
        "AWS_PAGER": "",
        "TASK_STATE_DIR": str(state_dir),
        # Workspace Terraform que o runner real fornece a algumas tarefas.
        "AGENT_WORKSPACE": str(state_dir / "workspace"),
    }
    if backend == "floci":
        env |= {
            "AWS_ENDPOINT_URL": ENDPOINT,
            "AWS_ACCESS_KEY_ID": "test",
            "AWS_SECRET_ACCESS_KEY": "test",
        }
    else:
        # Chaves da execução vêm do arquivo de credenciais que o emulador grava.
        env |= {
            "AWS_ENDPOINT_URL": EMU_ENDPOINT,
            "AWS_SHARED_CREDENTIALS_FILE": str(EMU_FILES / "emulator_credentials"),
            "AWS_CONFIG_FILE": str(EMU_FILES / "config"),
            "AWS_CA_BUNDLE": str(EMU_FILES / "ca.pem"),
            "AWS_EC2_METADATA_DISABLED": "true",
            "AWS_DISABLE_HOST_PREFIX_INJECTION": "true",
        }
    return env


def stop_emulator() -> None:
    subprocess.run(["docker", "rm", "-f", EMU_CONTAINER], capture_output=True, timeout=60)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:  # espera a remoção (--rm é assíncrono) para liberar a porta
        ps = subprocess.run(
            ["docker", "ps", "-aq", "--filter", f"name=^{EMU_CONTAINER}$"],
            capture_output=True, text=True, timeout=30,
        )  # fmt: skip
        if not ps.stdout.strip():
            return
        time.sleep(0.5)


def _start_emulator() -> None:
    stop_emulator()
    shutil.rmtree(EMU_STATE, ignore_errors=True)
    EMU_STATE.mkdir(parents=True)
    subprocess.run(
        [
            "docker", "run", "-d", "--name", EMU_CONTAINER, "--rm",
            "--memory=2g", "--memory-swap=2g", "-p", f"127.0.0.1:{EMU_PORT}:{EMU_PORT}",
            "-v", f"{EMU_STATE}:/home/emulator/.aws/emulator",
            "-e", "EMULATOR_TELEMETRY=off",
            EMU_IMAGE, "-p", str(EMU_PORT), "--telemetry", "off",
        ],
        check=True, capture_output=True, timeout=120,
    )  # fmt: skip
    deadline = time.monotonic() + 60
    ca = EMU_FILES / "ca.pem"
    while time.monotonic() < deadline:
        try:
            if ca.exists():
                ctx = ssl.create_default_context(cafile=str(ca))
                url = f"{EMU_ENDPOINT}/__admin/health"
                with urllib.request.urlopen(url, timeout=5, context=ctx) as r:
                    if r.status == 200:
                        return
        except (OSError, ssl.SSLError):
            pass
        time.sleep(1)
    logs = subprocess.run(
        ["docker", "logs", "--tail", "5", EMU_CONTAINER], capture_output=True, text=True
    )
    raise RuntimeError(f"AWS Emulator não ficou saudável: {(logs.stdout + logs.stderr)[-600:]}")


def reset_emulator() -> None:
    """Container novo (o emulador mantém estado em memória e não tem rota de reset)."""
    for attempt in range(3):
        try:
            return _start_emulator()
        except (RuntimeError, subprocess.SubprocessError):
            if attempt == 2:
                raise


def reset_floci() -> None:
    """Restart do container (como FlociExecutor.reset) e semeia as VPCs default."""
    from iac_harness.executors.floci import DEFAULT_VPC_REGIONS

    subprocess.run(["docker", "restart", CONTAINER], check=True, capture_output=True, timeout=120)
    deadline = time.monotonic() + 90
    while True:
        try:
            with urllib.request.urlopen(f"{ENDPOINT}/_floci/health", timeout=5) as r:
                if r.status == 200:
                    break
        except OSError:
            pass
        if time.monotonic() > deadline:
            raise RuntimeError("Floci não ficou saudável após o restart")
        time.sleep(1)
    day = time.strftime("%Y%m%d", time.gmtime())
    for region in DEFAULT_VPC_REGIONS:
        auth = (
            f"AWS4-HMAC-SHA256 Credential=test/{day}/{region}/ec2/aws4_request, "
            "SignedHeaders=host, Signature=x"
        )
        req = urllib.request.Request(
            f"{ENDPOINT}/",
            data=b"Action=DescribeVpcs&Version=2016-11-15",
            headers={"Authorization": auth},
        )
        urllib.request.urlopen(req, timeout=30).read()


def run_step(cmd: list[str], cwd: Path, env: dict[str, str], timeout: int) -> dict:
    start = time.monotonic()
    try:
        p = subprocess.run(
            cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
        rc, out, timed_out = p.returncode, p.stdout + p.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, timed_out = -1, True
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else ""
        out += (e.stderr or b"").decode(errors="replace") if isinstance(e.stderr, bytes) else ""
    return {
        "rc": rc,
        "timeout": timed_out,
        "seconds": round(time.monotonic() - start, 1),
        "tail": out[-2500:],
        "unsupported_hint": bool(UNSUPPORTED.search(out)),
    }


def services_used(task: Path) -> list[str]:
    """Serviços citados em `aws <svc>` (setup/solve) e `client("<svc>")` (check)."""
    found: set[str] = set()
    for rel, pat in (
        ("environment/lifecycle/setup.sh", r"\baws\s+(?:--[\w-]+\s+\S+\s+)*([a-z0-9-]+)\s"),
        ("solution/solve.sh", r"\baws\s+(?:--[\w-]+\s+\S+\s+)*([a-z0-9-]+)\s"),
        ("tests/check.py", r"client\(\s*[\"']([a-z0-9-]+)[\"']"),
        ("environment/lifecycle/setup.sh", r"client\(\s*[\"']([a-z0-9-]+)[\"']"),
        ("solution/solve.sh", r"client\(\s*[\"']([a-z0-9-]+)[\"']"),
    ):
        f = task / rel
        if f.is_file():
            found.update(re.findall(pat, f.read_text(errors="replace")))
    return sorted(found - {"help", "configure"})


def survey_task(name: str, timeout: int, backend: str = "floci") -> dict:
    task = TASKS / name
    state = Path(tempfile.mkdtemp(prefix=f"cobr-{name[:20]}-", dir=SURVEY))
    env = env_for(state, backend)
    rec: dict = {"task": name, "services": services_used(task), "stage": "reset"}
    try:
        reset_floci() if backend == "floci" else reset_emulator()
        steps = [
            ("setup", ["bash", str(task / "environment/lifecycle/setup.sh")], 0),
            ("check_before", None, 1),
            ("solve", ["bash", str(task / "solution/solve.sh")], 0),
            ("check_after", None, 0),
        ]
        for stage, cmd, expect in steps:
            if cmd is None:
                cmd = [
                    str(VENV_BIN / "python"), "-I", str(SURVEY / "shim" / "run_check.py"),
                    str(SURVEY / "shim"), str(task / "tests/check.py"),
                ]  # fmt: skip
            rec["stage"] = stage
            res = run_step(cmd, state, env, timeout)
            rec[stage] = res
            if res["rc"] != expect:
                rc = res["rc"]
                if stage == "setup":
                    rec["outcome"] = "setup_error"
                elif stage == "solve":
                    rec["outcome"] = "solution_error"
                elif stage == "check_before":
                    rec["outcome"] = (
                        "check_passes_on_seeded_state" if rc == 0 else "check_error_before"
                    )
                else:
                    rec["outcome"] = (
                        "check_fails_after_solution" if rc == 1 else "check_error_after"
                    )
                if res["timeout"]:
                    rec["outcome"] = f"{stage}_timeout"
                return rec
        rec["outcome"] = "full_chain_ok"
        return rec
    except Exception as e:  # noqa: BLE001
        rec["outcome"] = "harness_error"
        rec["error"] = repr(e)
        return rec
    finally:
        shutil.rmtree(state, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="rodar só estas tarefas")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--backend", choices=["floci", "aws-emulator"], default="floci")
    ap.add_argument("--out", default=None, help="padrão: results[-aws-emulator].jsonl")
    args = ap.parse_args()
    if args.out is None:
        name = "results.jsonl" if args.backend == "floci" else "results-aws-emulator.jsonl"
        args.out = str(SURVEY / name)
    (SURVEY / "shim").mkdir(parents=True, exist_ok=True)
    for name in KIT_FILES:
        shutil.copy(KIT_DIR / name, SURVEY / "shim" / name)
    names = args.only or sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    try:
        with open(args.out, "w") as out:
            for i, name in enumerate(names, 1):
                rec = survey_task(name, args.timeout, args.backend)
                out.write(json.dumps(rec) + "\n")
                out.flush()
                print(f"[{i}/{len(names)}] {name}: {rec['outcome']}", flush=True)
    finally:
        if args.backend == "aws-emulator":
            stop_emulator()
    print(f"resultados em {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()

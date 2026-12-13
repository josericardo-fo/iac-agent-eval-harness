"""Backend AWS Emulator sem Docker: override, ciclo de vida do container, alvo do agente."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from iac_harness.agentic.agents import ClaudeCodeAgent
from iac_harness.agentic.conditions import resolve_toolkit
from iac_harness.agentic.targets import AwsEmulatorTarget
from iac_harness.cli.agent import _agent_workers
from iac_harness.cli.common import build_executor, build_toolchain
from iac_harness.executors import aws_emulator
from iac_harness.executors.aws_emulator import AwsEmulatorExecutor
from iac_harness.toolchain import (
    EMULATOR_CA_MOUNT,
    EmulatorSession,
    EndpointNotAllowedError,
    Toolchain,
)

KEY_ID = "EMULATOR0123456789AB"
SECRET = "0123456789ABCDEF0123456789ABCDEF01234567"
IP = "192.168.107.3"
ENDPOINT = f"https://{IP}:9297"
CFG = {"sandbox": {"kind": "aws-emulator"}}
REAL_ROOT = Path(__file__).parent.parent


def _session(tmp_path: Path) -> EmulatorSession:
    ca = tmp_path / "ca.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\n")
    return EmulatorSession(ENDPOINT, ca, KEY_ID, SECRET)


@pytest.fixture
def started(tmp_path):
    """Toolchain e executor com uma execução ativa (como depois de um reset)."""
    tc = build_toolchain(CFG)
    ex = build_executor(CFG, tc)
    tc.emulator_session = _session(tmp_path)
    return tc, ex


class FakeDocker:
    """Responde aos `docker ...` do executor e grava cada chamada."""

    def __init__(self, ip: str = IP, health_fails: int = 0, network_ok: bool = True):
        self.calls: list[list[str]] = []
        self.ip = ip
        self.health_fails = health_fails
        self.network_ok = network_ok
        self.running = False

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        args = cmd[1:]
        out, code = "", 0
        if args[:2] == ["network", "inspect"]:
            code = 0 if self.network_ok else 1
        elif args[0] == "rm":
            self.running = False
        elif args[0] == "ps":
            out = "abc\n" if self.running else ""
        elif args[0] == "run":
            self.running = True
            out = "cid\n"
        elif args[0] == "inspect":
            out = self.ip + "\n"
        elif args[0] == "exec" and "curl" in args:
            if self.health_fails:
                self.health_fails -= 1
                code = 7
        elif args[0] == "exec" and args[-1].endswith("/config"):
            out = f"[default]\nregion = us-east-1\nendpoint_url = https://{self.ip}:9297\n"
        elif args[0] == "exec" and args[-1].endswith("/emulator_credentials"):
            out = f"[default]\naws_access_key_id = {KEY_ID}\naws_secret_access_key = {SECRET}\n"
        elif args[0] == "exec" and args[-1].endswith("/ca.pem"):
            out = "-----BEGIN CERTIFICATE-----\nX\n-----END CERTIFICATE-----\n"
        return subprocess.CompletedProcess(cmd, code, out, "")

    def find(self, sub: str) -> list[list[str]]:
        return [c for c in self.calls if c[1] == sub]


@pytest.fixture
def docker(monkeypatch):
    fake = FakeDocker()
    monkeypatch.setattr(aws_emulator.subprocess, "run", fake)
    monkeypatch.setattr(aws_emulator.time, "sleep", lambda s: None)
    return fake


# ---------- override ----------


def test_override_uses_https_session_endpoint_and_ca_without_credentials(started):
    _, ex = started
    text = ex.override_for({"main.tf": 'provider "aws" {\n  alias = "west"\n}\n'})
    assert text.startswith(
        "# Gerado pelo harness: aponta todos os endpoints AWS para o AWS Emulator."
    )
    assert text.count('provider "aws"') == 2 and 'alias                       = "west"' in text
    assert f'    sqs = "{ENDPOINT}"' in text and f'    s3 = "{ENDPOINT}"' in text
    assert "http://" not in text
    assert text.count(f'custom_ca_bundle            = "{EMULATOR_CA_MOUNT}"') == 2
    assert "access_key" not in text and "secret_key" not in text
    assert KEY_ID not in text and SECRET not in text
    assert (
        "skip_credentials_validation = true" in text
        and "s3_use_path_style           = true" in text
    )


def test_override_awscc_block_points_to_the_emulator(started):
    _, ex = started
    text = ex.override_for({"main.tf": 'resource "awscc_s3_bucket" "b" {}\n'})
    assert 'provider "awscc"' in text and f'cloudcontrolapi = "{ENDPOINT}"' in text
    assert "access_key" not in text


def test_rego_oracle_override_follows_the_active_backend(started):
    from iac_harness.verifiers.plan_rego import oracle_override

    tc, _ = started
    text = oracle_override(tc, {"main.tf": 'resource "aws_vpc" "v" {}\n'})
    assert f'    s3 = "{ENDPOINT}"' in text and "http://" not in text
    assert f'custom_ca_bundle            = "{EMULATOR_CA_MOUNT}"' in text
    assert "access_key" not in text and "secret_key" not in text and '"test"' not in text


def test_override_without_session_fails_loudly():
    tc = build_toolchain(CFG)
    with pytest.raises(RuntimeError, match="reset"):
        build_executor(CFG, tc).override_for({})


# ---------- reset / cleanup ----------


def test_reset_starts_fresh_container_and_publishes_session(docker):
    tc = build_toolchain(CFG)
    ex = build_executor(CFG, tc)
    ex.reset()
    (run,) = docker.find("run")
    assert run[run.index("--name") + 1] == "iac-harness-aws-emulator-1"
    assert run[run.index("--network") + 1] == "iac-sandbox"
    assert run[run.index("--network-alias") + 1] == "aws-emulator"
    assert "--memory=2g" in run and "--memory-swap=2g" in run
    assert "EMULATOR_TELEMETRY=off" in run
    script = run[-1]
    assert "--telemetry off" in script and '-b "$ip"' in script and "-p 9297" in script
    # Nenhuma porta publicada: o emulador fica só na rede interna.
    assert "-p" not in run and "--publish" not in run and "-P" not in run
    assert not any(a.startswith(("0.0.0.0", "127.0.0.1:")) for a in run)
    # Remove o anterior antes de subir; o health confere o certificado contra a CA.
    assert docker.calls.index(docker.find("rm")[0]) < docker.calls.index(run)
    (health,) = [c for c in docker.find("exec") if "curl" in c]
    assert "--cacert" in health and "-k" not in health and "--insecure" not in health
    assert health[-1] == f"{ENDPOINT}/__admin/health"
    session = tc.emulator_session
    assert session.endpoint == ENDPOINT
    assert session.access_key_id == KEY_ID and session.secret_access_key == SECRET
    assert session.ca_file.read_text().startswith("-----BEGIN CERTIFICATE-----")
    assert oct(session.ca_file.stat().st_mode & 0o777) == "0o644"
    assert SECRET not in repr(session) and KEY_ID not in repr(session)
    assert not any(SECRET in a for c in docker.calls for a in c)
    ex.cleanup()


def test_reset_waits_for_health(docker):
    docker.health_fails = 3
    ex = build_executor(CFG, build_toolchain(CFG))
    ex.reset()
    assert len([c for c in docker.find("exec") if "curl" in c]) == 4
    ex.cleanup()


def test_second_reset_replaces_container(docker):
    ex = build_executor(CFG, build_toolchain(CFG))
    ex.reset()
    ex.reset()
    assert len(docker.find("run")) == 2 and len(docker.find("rm")) >= 2
    ex.cleanup()


def test_reset_without_sandbox_network_is_a_clear_error(docker):
    docker.network_ok = False
    with pytest.raises(RuntimeError, match="iac-sandbox.*compose"):
        build_executor(CFG, build_toolchain(CFG)).reset()
    assert not docker.find("run")


@pytest.mark.parametrize("ip", ["", "127.0.0.1", "169.254.169.254", "8.8.8.8"])
def test_reset_refuses_unexpected_container_ip(docker, ip):
    docker.ip = ip
    tc = build_toolchain(CFG)
    with pytest.raises(RuntimeError):
        build_executor(CFG, tc).reset()
    assert tc.emulator_session is None
    assert not docker.running  # o container que falhou não fica rodando


def test_cleanup_removes_container_and_ca_copy(docker):
    tc = build_toolchain(CFG)
    ex = build_executor(CFG, tc)
    ex.reset()
    ca = tc.emulator_session.ca_file
    ex.cleanup()
    assert tc.emulator_session is None and not docker.running
    assert not ca.exists()
    assert docker.find("rm")[-1] == ["docker", "rm", "-f", "iac-harness-aws-emulator-1"]


def test_provenance_reads_image_and_version(monkeypatch):
    answers = {
        "{{.Id}}": "sha256:abc",
        "{{json .RepoDigests}}": "[]",
        "-v": "Version: 1.0.1213\nRelease date: 2026.12.12\nCommit: b314",
    }
    monkeypatch.setattr(
        aws_emulator, "query", lambda args: next(v for k, v in answers.items() if k in args)
    )
    prov = build_executor(CFG, build_toolchain(CFG)).provenance()
    assert prov == {
        "sandbox_kind": "aws-emulator",
        "sandbox_image": "iac-harness-aws-emulator:1.0.1213",
        "sandbox_image_id": "sha256:abc",
        "sandbox_repo_digests": "[]",
        "emulator_version": "1.0.1213",
        "emulator_commit": "b314",
    }


# ---------- configuração ----------


def test_config_keys_reach_the_executor():
    cfg = {"sandbox": {"kind": "aws-emulator", "image": "img:1", "container": "c", "memory": "3g"}}
    ex = build_executor(cfg, build_toolchain(cfg))
    assert (ex.image, ex.container, ex.memory) == ("img:1", "c", "3g")


@pytest.mark.parametrize(
    "endpoint",
    ["http://aws-emulator:9297", "https://s3.amazonaws.com", "https://aws-emulator.evil.com:9297"],
)
def test_endpoint_must_be_https_and_allowed(endpoint):
    tc = Toolchain(mode="docker", target="aws-emulator")
    with pytest.raises((ValueError, EndpointNotAllowedError)):
        AwsEmulatorExecutor(tc, endpoint=endpoint)


def test_toolchain_must_be_docker_and_target_must_match():
    with pytest.raises(ValueError, match="docker"):
        Toolchain(mode="local", target="aws-emulator")
    with pytest.raises(ValueError, match="aws-emulator"):
        AwsEmulatorExecutor(Toolchain(mode="docker"))


def test_workers_forced_to_one(capsys):
    cfg = {"agentic": {"workers": 3}, "sandbox": {"kind": "aws-emulator"}}
    assert _agent_workers(cfg) == 1
    assert "aws-emulator força workers = 1" in capsys.readouterr().err


# ---------- toolchain e agente ----------


def test_toolchain_passes_keys_by_name_and_mounts_ca(started, monkeypatch, tmp_path):
    tc, _ = started
    monkeypatch.setenv("IAC_AWS_ACCESS_KEY_ID", "AKIAREAL")
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, env=kw.get("env", {}))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    tc.run(["aws", "sts", "get-caller-identity"], tmp_path)
    cmd = seen["cmd"]
    joined = " ".join(cmd)
    assert KEY_ID not in joined and SECRET not in joined and "AKIAREAL" not in joined
    assert ["-e", "AWS_ACCESS_KEY_ID"] == cmd[
        cmd.index("AWS_ACCESS_KEY_ID") - 1 : cmd.index("AWS_ACCESS_KEY_ID") + 1
    ]
    assert seen["env"]["AWS_SECRET_ACCESS_KEY"] == SECRET
    assert f"AWS_ENDPOINT_URL={ENDPOINT}" in cmd
    for var in ("AWS_CA_BUNDLE", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        assert f"{var}={EMULATOR_CA_MOUNT}" in cmd
    assert f"{tc.emulator_session.ca_file}:{EMULATOR_CA_MOUNT}:ro" in cmd
    assert cmd[cmd.index("--network") + 1] == "iac-sandbox"


def test_agent_target_env_networks_and_mounts(started, monkeypatch, tmp_path):
    tc, ex = started
    target = ex.agent_target()
    assert type(target) is AwsEmulatorTarget and target.kind == "aws-emulator"
    env = target.agent_env()
    assert env.secret == {"AWS_ACCESS_KEY_ID": KEY_ID, "AWS_SECRET_ACCESS_KEY": SECRET}
    assert not any(k.startswith("IAC_AWS_") for k in {**env.plain, **env.secret})
    assert env.plain["AWS_ENDPOINT_URL"] == ENDPOINT
    assert env.plain["AWS_CA_BUNDLE"] == EMULATOR_CA_MOUNT
    assert env.plain["NO_PROXY"].startswith(f"{IP},")
    assert env.mounts == ((str(tc.emulator_session.ca_file), EMULATOR_CA_MOUNT),)
    assert target.agent_networks() == ["iac-sandbox", "iac-egress"]

    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gw.example")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "tok-0123456789")
    root = tmp_path / "root"
    (root / "toolkit").mkdir(parents=True)
    shutil.copy(REAL_ROOT / "toolkit" / "toolkits.toml", root / "toolkit" / "toolkits.toml")
    argv, client_env = ClaudeCodeAgent().docker_argv(
        "p", tmp_path, resolve_toolkit("none", root), "m", target, "n", env
    )
    joined = " ".join(argv)
    assert KEY_ID not in joined and SECRET not in joined
    assert f"{tc.emulator_session.ca_file}:{EMULATOR_CA_MOUNT}:ro" in argv
    assert client_env["AWS_SECRET_ACCESS_KEY"] == SECRET


def test_agent_target_requires_aws_emulator_toolchain():
    tc = build_toolchain(CFG)
    with pytest.raises(ValueError, match="aws-emulator"):
        AwsEmulatorTarget(Toolchain(mode="docker"), build_executor(CFG, tc))

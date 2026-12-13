import subprocess
from pathlib import Path

import pytest

from iac_harness.executors.aws_emulator import AwsEmulatorExecutor
from iac_harness.executors.floci import FlociExecutor
from iac_harness.toolchain import EndpointNotAllowedError, Toolchain


@pytest.mark.parametrize(
    "endpoint",
    ["https://s3.amazonaws.com", "http://169.254.169.254", "http://floci.evil.com:4566"],
)
def test_disallowed_endpoint_is_rejected(endpoint):
    with pytest.raises(EndpointNotAllowedError):
        FlociExecutor(Toolchain(mode="local"), endpoint=endpoint)


def test_disallowed_host_endpoint_is_rejected():
    with pytest.raises(EndpointNotAllowedError):
        FlociExecutor(Toolchain(mode="local"), host_endpoint="https://example.com")


def test_allowed_hosts_are_accepted():
    for endpoint in ("http://floci:4566", "http://localhost:4566", "http://127.0.0.1:4566"):
        FlociExecutor(Toolchain(mode="local"), endpoint=endpoint)


_HOST_SECRETS = {
    "AWS_PROFILE": "prod",
    "AWS_ACCESS_KEY_ID": "AKIAREAL",
    "AWS_SECRET_ACCESS_KEY": "real-secret",
    "AWS_SESSION_TOKEN": "real-token",
    "AWS_ENDPOINT_URL": "https://s3.amazonaws.com",
}


def test_local_env_does_not_leak_host_credentials(monkeypatch):
    for k, v in _HOST_SECRETS.items():
        monkeypatch.setenv(k, v)
    env = Toolchain(mode="local", endpoint="http://localhost:4566")._local_env()
    assert env["AWS_ACCESS_KEY_ID"] == "test" and env["AWS_SECRET_ACCESS_KEY"] == "test"
    assert env["AWS_ENDPOINT_URL"] == "http://localhost:4566"
    assert env["AWS_EC2_METADATA_DISABLED"] == "true" and env["TF_IN_AUTOMATION"] == "1"
    assert "AWS_PROFILE" not in env and "AWS_SESSION_TOKEN" not in env
    assert "real-secret" not in env.values() and "AKIAREAL" not in env.values()


def test_docker_command_passes_only_sandbox_env(monkeypatch):
    for k, v in _HOST_SECRETS.items():
        monkeypatch.setenv(k, v)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    Toolchain(mode="docker").run(["terraform", "version"], Path("."))
    cmd = " ".join(calls[0])
    assert "AWS_ACCESS_KEY_ID=test" in cmd and "AWS_ENDPOINT_URL=http://floci:4566" in cmd
    assert "AWS_PROFILE" not in cmd and "AWS_SESSION_TOKEN" not in cmd
    assert "AKIAREAL" not in cmd and "real-secret" not in cmd


def test_toolchain_endpoint_must_be_allowed():
    with pytest.raises(EndpointNotAllowedError):
        Toolchain(mode="local", endpoint="https://s3.amazonaws.com")


def test_agent_worker_floci_hosts_are_allowed():
    # E3: um Floci por worker (floci, floci2, floci3, floci4), todos na rede interna
    for host in ("floci", "floci2", "floci3", "floci4"):
        FlociExecutor(Toolchain(mode="local"), endpoint=f"http://{host}:4566")


def test_floci_rejects_aws_emulator_host():
    with pytest.raises(EndpointNotAllowedError):
        FlociExecutor(Toolchain(mode="local"), endpoint="http://aws-emulator:4566")
    with pytest.raises(EndpointNotAllowedError):
        Toolchain(mode="local", endpoint="https://aws-emulator:9297")


def test_aws_emulator_host_is_allowed():
    AwsEmulatorExecutor(Toolchain(mode="docker", target="aws-emulator"))
    Toolchain(mode="docker", target="aws-emulator", endpoint="https://aws-emulator:9297")


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://s3.amazonaws.com",
        "https://169.254.169.254",
        "https://aws-emulator.evil.com:9297",
        "https://aws-emulator.amazonaws.com",
        "https://evil-aws-emulator:9297",
    ],
)
def test_aws_emulator_rejects_real_aws_metadata_and_lookalikes(endpoint):
    with pytest.raises(EndpointNotAllowedError):
        AwsEmulatorExecutor(Toolchain(mode="docker", target="aws-emulator"), endpoint=endpoint)

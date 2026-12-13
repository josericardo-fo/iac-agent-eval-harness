"""Executor AWS Emulator (oficial, CC0): container novo por reset na rede interna `iac-sandbox`.

O emulador guarda o estado em memória e não tem rota de reset, então cada `reset()` remove o
container anterior e sobe outro. TLS sempre verificado: o certificado que o emulador gera cobre só
`localhost`, `127.0.0.1`, `::1` e o endereço de bind (`-b`), nunca um nome DNS. Por isso o
emulador faz bind no IP do próprio container na `iac-sandbox`, e o endpoint usado pela toolchain e
pelo agente é `https://<esse IP>:<porta>`. As chaves (geradas a cada execução) e a CA são lidas
por `docker exec`; as chaves ficam só em memória e seguem como segredo (`-e NOME`).
"""

from __future__ import annotations

import configparser
import ipaddress
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from iac_harness.executors.floci import FlociExecutor, provider_override
from iac_harness.shell import query
from iac_harness.toolchain import (
    AWS_EMULATOR_ALLOWED_HOSTS,
    AWS_EMULATOR_ENDPOINT,
    DEFAULT_NETWORK,
    EMULATOR_CA_MOUNT,
    EmulatorSession,
    Toolchain,
    check_endpoint_allowed,
)
from iac_harness.types import CheckStatus

if TYPE_CHECKING:
    from iac_harness.agentic.targets import AwsEmulatorTarget

__all__ = ["AwsEmulatorExecutor"]

# Versão fixada da imagem (docker/aws-emulator.Dockerfile).
EMULATOR_VERSION = "1.0.1213"
DEFAULT_IMAGE = f"iac-harness-aws-emulator:{EMULATOR_VERSION}"
DEFAULT_CONTAINER = "iac-harness-aws-emulator-1"
DEFAULT_MEMORY = "2g"
EMULATOR_HOME = "/home/emulator/.aws/emulator"
START_ATTEMPTS = 3
HEALTH_TIMEOUT_S = 60.0
REMOVE_TIMEOUT_S = 30.0
DOCKER_TIMEOUT_S = 120

# Bind no IPv4 do próprio container (o nome dado por `--hostname`), para o certificado cobri-lo.
_START_SCRIPT = (
    "ip=$(getent ahostsv4 \"$(cat /etc/hostname)\" | awk 'NR==1{{print $1}}'); "
    '[ -n "$ip" ] || {{ echo "sem IPv4 no container" >&2; exit 1; }}; '
    'exec aws-emulator -b "$ip" -p {port} --telemetry off'
)


def _docker(args: list[str], timeout: float = DOCKER_TIMEOUT_S) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)


class AwsEmulatorExecutor:
    """Backend AWS Emulator; ver `executors.Backend` e a docstring do módulo."""

    KIND = "aws-emulator"
    NAME = "AWS Emulator"
    TOOLCHAIN_TARGET = "aws-emulator"

    def __init__(
        self,
        toolchain: Toolchain,
        endpoint: str = AWS_EMULATOR_ENDPOINT,
        image: str = DEFAULT_IMAGE,
        container: str = DEFAULT_CONTAINER,
        network: str = DEFAULT_NETWORK,
        memory: str = DEFAULT_MEMORY,
        allowed_hosts: tuple[str, ...] = AWS_EMULATOR_ALLOWED_HOSTS,
    ) -> None:
        if toolchain.target != self.TOOLCHAIN_TARGET:
            raise ValueError(
                f"AwsEmulatorExecutor exige toolchain com target 'aws-emulator': "
                f"{toolchain.target!r}"
            )
        check_endpoint_allowed(endpoint, allowed_hosts)
        parsed = urlparse(endpoint)
        if parsed.scheme != "https":
            raise ValueError(f"o AWS Emulator só serve HTTPS: {endpoint}")
        self.endpoint = endpoint  # nome lógico (alias na rede); o efetivo é o da sessão
        self.hostname = parsed.hostname or "aws-emulator"
        self.port = parsed.port or 9297
        self.image = image
        self.container = container
        self.network = network
        self.memory = memory
        self._tc = toolchain
        self._ca_dir: Path | None = None

    # ---------- Backend ----------

    def reset(self) -> None:
        """Container novo (estado de conta vazia); levanta se não ficar saudável.

        Até START_ATTEMPTS tentativas, como no levantamento sem agente; a sessão anterior é
        descartada antes, para nada usar chaves de um container que já não existe.
        """
        self._tc.emulator_session = None
        self._check_network()
        for attempt in range(1, START_ATTEMPTS + 1):
            try:
                self._tc.emulator_session = self._start()
                return
            except (RuntimeError, subprocess.SubprocessError):
                if attempt == START_ATTEMPTS:
                    self._remove()
                    raise

    def cleanup(self) -> None:
        """Para e remove o container e apaga a cópia da CA (via `final_cleanup`)."""
        self._tc.emulator_session = None
        self._remove()
        if self._ca_dir is not None:
            shutil.rmtree(self._ca_dir, ignore_errors=True)
            self._ca_dir = None

    def override_for(self, files: dict[str, str]) -> str:
        """Override com o endpoint HTTPS da execução corrente e a CA montada no container.

        Sem credenciais no arquivo: o provider lê as do ambiente (segredo, `-e NOME`).
        """
        session = self._session()
        return provider_override(
            session.endpoint,
            FlociExecutor.find_aliases(files),
            FlociExecutor.uses_awscc(files),
            backend_name=self.NAME,
            fixed_credentials=False,
            ca_bundle=EMULATOR_CA_MOUNT,
        )

    @staticmethod
    def classify_error(output: str) -> CheckStatus:
        return FlociExecutor.classify_error(output)

    def provenance(self) -> dict[str, Any]:
        """Tipo, imagem configurada, ID e RepoDigests da imagem local e versão do emulador.

        Lido da imagem (não do container): a procedência é gravada antes do primeiro reset.
        """
        image_id = query(["docker", "image", "inspect", "--format", "{{.Id}}", self.image])
        digests = query(["docker", "image", "inspect", "--format", "{{json .RepoDigests}}",
                         self.image])  # fmt: skip
        version = query(["docker", "run", "--rm", "--network", "none",
                         "--entrypoint", "aws-emulator", self.image, "-v"])  # fmt: skip
        fields = {}
        if version and not version.startswith("erro:"):
            for line in version.splitlines():
                key, _, value = line.partition(":")
                fields[key.strip().lower()] = value.strip()
        return {
            "sandbox_kind": self.KIND,
            "sandbox_image": self.image,
            "sandbox_image_id": image_id,
            "sandbox_repo_digests": digests,
            "emulator_version": fields.get("version", version),
            "emulator_commit": fields.get("commit"),
        }

    def agent_target(self) -> AwsEmulatorTarget:
        # Import local: agentic.targets importa os executores.
        from iac_harness.agentic.targets import AwsEmulatorTarget

        return AwsEmulatorTarget(self._tc, self)

    # ---------- ciclo de vida do container ----------

    def _session(self) -> EmulatorSession:
        session = self._tc.emulator_session
        if session is None:
            raise RuntimeError(f"{self.NAME} sem execução ativa: chame reset() antes")
        return session

    def _check_network(self) -> None:
        proc = _docker(["network", "inspect", "--format", "{{.Name}}", self.network])
        if proc.returncode != 0:
            raise RuntimeError(
                f"rede Docker {self.network!r} não existe; ela é criada pelo compose: "
                "`docker compose -f docker/compose.yaml up -d --wait` "
                "(com `--profile agent` para o agent-run)"
            )

    def _remove(self) -> None:
        """`docker rm -f` e espera o container sumir (o `--rm` é assíncrono)."""
        _docker(["rm", "-f", self.container], timeout=60)
        deadline = time.monotonic() + REMOVE_TIMEOUT_S
        while True:
            ps = _docker(["ps", "-aq", "--filter", f"name=^{self.container}$"], timeout=30)
            if not ps.stdout.strip():
                return
            if time.monotonic() > deadline:
                raise RuntimeError(f"container {self.container} não foi removido")
            time.sleep(0.5)

    def _run_args(self) -> list[str]:
        """Argumentos do `docker run`: só na rede interna, sem porta publicada no host."""
        return [
            "run", "-d", "--rm", "--name", self.container,
            "--network", self.network,
            "--network-alias", self.hostname, "--hostname", self.hostname,
            f"--memory={self.memory}", f"--memory-swap={self.memory}",
            "-e", "EMULATOR_TELEMETRY=off",
            "--entrypoint", "sh",
            self.image, "-c", _START_SCRIPT.format(port=self.port),
        ]  # fmt: skip

    def _start(self) -> EmulatorSession:
        self._remove()
        proc = _docker(self._run_args())
        if proc.returncode != 0:
            raise RuntimeError(
                f"docker run {self.image} falhou ({proc.returncode}): {proc.stderr.strip()}"
            )
        ip = self._container_ip()
        endpoint = f"https://{ip}:{self.port}"
        files = f"{EMULATOR_HOME}/{self.port}"
        self._wait_healthy(endpoint, f"{files}/ca.pem")
        published = self._read_file(f"{files}/config")
        config = configparser.ConfigParser()
        config.read_string(published)
        if config.get("default", "endpoint_url", fallback=None) != endpoint:
            raise RuntimeError(f"{self.NAME} publicou outro endpoint: {published!r}")
        creds = configparser.ConfigParser()
        creds.read_string(self._read_file(f"{files}/emulator_credentials"))
        return EmulatorSession(
            endpoint=endpoint,
            ca_file=self._write_ca(self._read_file(f"{files}/ca.pem")),
            access_key_id=creds.get("default", "aws_access_key_id"),
            secret_access_key=creds.get("default", "aws_secret_access_key"),
        )

    def _container_ip(self) -> str:
        """IPv4 do container na rede interna; recusa o que não for endereço privado comum."""
        fmt = f'{{{{(index .NetworkSettings.Networks "{self.network}").IPAddress}}}}'
        proc = _docker(["inspect", "--format", fmt, self.container], timeout=30)
        try:
            ip = ipaddress.ip_address(proc.stdout.strip())
        except ValueError:
            raise RuntimeError(
                f"sem IP de {self.container} na rede {self.network}: {proc.stderr.strip()}"
            ) from None
        # Defesa em profundidade: nunca loopback, link-local (metadados 169.254.x) ou público.
        if not ip.is_private or ip.is_loopback or ip.is_link_local:
            raise RuntimeError(f"IP inesperado para {self.container}: {ip}")
        return str(ip)

    def _wait_healthy(self, endpoint: str, ca: str) -> None:
        """GET /__admin/health de dentro do container, conferindo o certificado contra a CA."""
        url = f"{endpoint}/__admin/health"
        deadline = time.monotonic() + HEALTH_TIMEOUT_S
        while True:
            proc = _docker(["exec", self.container, "curl", "-sf", "--max-time", "5",
                            "--cacert", ca, url], timeout=30)  # fmt: skip
            if proc.returncode == 0:
                return
            if time.monotonic() > deadline:
                logs = _docker(["logs", "--tail", "5", self.container], timeout=30)
                raise RuntimeError(
                    f"{self.NAME} não ficou saudável em {HEALTH_TIMEOUT_S:.0f}s ({url}): "
                    f"{(logs.stdout + logs.stderr)[-600:]}"
                )
            time.sleep(0.5)

    def _read_file(self, path: str) -> str:
        """Conteúdo de um arquivo do container (o valor nunca vai para argv nem para log)."""
        proc = _docker(["exec", self.container, "cat", path], timeout=30)
        if proc.returncode != 0:
            raise RuntimeError(f"não consegui ler {path} em {self.container}")
        return proc.stdout

    def _write_ca(self, pem: str) -> Path:
        """Cópia da CA (pública) no host, legível pelos containers (montada só leitura)."""
        if self._ca_dir is None or not self._ca_dir.is_dir():
            self._ca_dir = Path(tempfile.mkdtemp(prefix="iac-aws-emulator-"))
            self._ca_dir.chmod(0o755)
        path = self._ca_dir / "ca.pem"
        path.write_text(pem)
        path.chmod(0o644)
        return path

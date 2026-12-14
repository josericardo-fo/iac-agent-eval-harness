"""Adapter do CloudOpsBench: tarefas Harbor de um clone fixado por commit, rodadas sem alteração.

Layout de cada tarefa (`tasks/aws/<nome>/`): `instruction.md` (o pedido ao agente, literal),
`task.toml` (metadados), `environment/lifecycle/setup.sh` (+ `assets/`), `tests/check.py` (usa o
`checkkit`) e `solution/solve.sh`. As tarefas são lidas no lugar, nunca copiadas para o repo.

O clone é dado não confiável: nada dele roda no host. Setup, check e solução rodam na toolchain,
com montagens só do necessário. O agente nunca vê `tests/`, `solution/` nem o estado do setup.

Ciclo de vida de uma trajetória (`CloudOpsBenchLifecycle`):
- plant: `setup.sh` com `TASK_STATE_DIR` = diretório de estado privado (montado em `/state`, que
  também é o diretório corrente) e `AGENT_WORKSPACE` = `/ws/work`, dentro de um pai temporário
  (montado em `/ws`) que só contém uma cópia do `work/` do agente, porque alguns setups fazem
  `rm -rf "$AGENT_WORKSPACE"`; o resultado é copiado de volta para o `work/` do agente;
- check: `tests/check.py` inalterado, com o shim do `checkkit`, no mesmo `/state`;
- reference: `solution/solve.sh` (só no gate, sem agente).
O agente recebe `AGENT_WORKSPACE=/work` (é o mesmo diretório, visto do container dele).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from iac_harness.agentic.stream import redact
from iac_harness.modalities.execute import ANSWER_FILENAME
from iac_harness.modalities.loader import ModalityTask
from iac_harness.toolchain import AWS_CREDENTIAL_VARS, Toolchain

DATASET = "cloudopsbench"
REPO_URL = "https://github.com/CloudOpsBench/CloudOpsBench"
PINNED_COMMIT = "1264a5fcaec5547ed1dbaa498046d606de805b46"
DEFAULT_REPO_DIR = Path("cloudopsbench") / "repo"  # relativo ao diretório de dados (data/)
TASKS_SUBDIR = Path("tasks") / "aws"
REGION = "us-east-1"
# Sem campo de categoria no task.toml: valor neutro, fora das categorias das tarefas próprias.
CATEGORY = "ops"
ADAPTATION = "instruction.md literal (sem alteração), com a mesma nota de ambiente das demais."
REAL_AWS_KIND = "aws"

# Caminhos dentro da toolchain.
STATE_MOUNT = "/state"
WS_PARENT_MOUNT = "/ws"
WS_MOUNT = f"{WS_PARENT_MOUNT}/work"
TASK_MOUNT = "/task"
KIT_MOUNT = "/opt/checkkit"
KIT_DIR = Path(__file__).with_name("cloudopsbench_kit")
# O agente vê o próprio workspace em /work.
AGENT_WORKSPACE = "/work"
RESULT_MARKER = "CHECK_RESULT "
TAIL_CHARS = 2000

SETUP_SCRIPT = "environment/lifecycle/setup.sh"
CHECK_SCRIPT = "tests/check.py"
SOLVE_SCRIPT = "solution/solve.sh"
# Roda o script e libera o workspace para o usuário `agent` (os arquivos saem como root).
_RUN_AND_OPEN_WS = 'bash "$1"; rc=$?; chmod -R a+rwX "$AGENT_WORKSPACE" 2>/dev/null; exit $rc'


# ---------- fonte ----------


def head_commit(repo_dir: Path) -> str:
    """Commit do HEAD lido dos arquivos do `.git` (sem rodar git no clone não confiável)."""
    git = Path(repo_dir) / ".git"
    head = (git / "HEAD").read_text().strip()
    if not head.startswith("ref: "):
        return head
    ref = head[len("ref: ") :]
    loose = git / ref
    if loose.is_file():
        return loose.read_text().strip()
    packed = git / "packed-refs"
    if packed.is_file():
        for line in packed.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    raise SystemExit(f"erro: não foi possível resolver {ref} em {git}")


@dataclass(frozen=True)
class CloudOpsBenchSource:
    repo_dir: Path
    commit: str = PINNED_COMMIT

    def _check_pin(self) -> None:
        if not (self.repo_dir / ".git").exists():
            raise SystemExit(
                f"erro: clone do CloudOpsBench ausente em {self.repo_dir} "
                f"(git clone {REPO_URL} {self.repo_dir} && git -C {self.repo_dir} "
                f"checkout {self.commit})"
            )
        head = head_commit(self.repo_dir)
        if head != self.commit:
            raise SystemExit(
                f"erro: {self.repo_dir} está no commit {head}, esperado {self.commit} "
                "([modality] cloudopsbench_commit)"
            )

    def load(self) -> list[ModalityTask]:
        self._check_pin()
        root = self.repo_dir / TASKS_SUBDIR
        return [load_task(p) for p in sorted(root.iterdir()) if (p / "task.toml").is_file()]

    def provenance(self) -> dict[str, Any]:
        root = self.repo_dir / TASKS_SUBDIR
        return {
            "name": DATASET,
            "repo": REPO_URL,
            "commit": self.commit,  # o fixado (conferido contra o HEAD ao carregar)
            "head": head_commit(self.repo_dir),
            "default_commit": PINNED_COMMIT,
            "tasks_dir": TASKS_SUBDIR.as_posix(),
            "tasks": sorted(p.name for p in root.iterdir() if (p / "task.toml").is_file()),
            "checkkit": "shim do harness (o checkkit real não é publicado)",
        }

    @staticmethod
    def check_backend(kind: str | None) -> None:
        """Recusa a AWS real: o setup cria e o gate apaga recursos de verdade."""
        if kind == REAL_AWS_KIND:
            raise SystemExit(
                "erro: tarefas CloudOpsBench só rodam em backend emulado "
                "([sandbox] kind = 'aws-emulator' ou 'floci'), nunca na AWS real"
            )


def source_from_config(mod_cfg: dict[str, Any], data_dir: Path) -> CloudOpsBenchSource:
    repo = mod_cfg.get("cloudopsbench_dir")
    commit = mod_cfg.get("cloudopsbench_commit", PINNED_COMMIT)
    if commit != PINNED_COMMIT:
        print(
            f"aviso: cloudopsbench_commit={commit} difere do commit fixado do código "
            f"({PINNED_COMMIT}); os resultados não são comparáveis com os registrados",
            file=sys.stderr,
        )
    return CloudOpsBenchSource(Path(repo) if repo else Path(data_dir) / DEFAULT_REPO_DIR, commit)


def load_task(path: Path) -> ModalityTask:
    meta = tomllib.loads((path / "task.toml").read_text())
    name = meta["task"]["name"]
    if name != path.name:
        raise ValueError(f"{path}: name {name!r} difere do nome da pasta")
    for rel in (SETUP_SCRIPT, CHECK_SCRIPT, SOLVE_SCRIPT, "instruction.md"):
        if not (path / rel).is_file():
            raise ValueError(f"{path}: falta {rel}")
    spec = CloudOpsBenchSpec(
        task_dir=path.resolve(),
        description=meta["task"].get("description", ""),
        keywords=tuple(meta.get("metadata", {}).get("keywords", ())),
    )
    return ModalityTask(
        task_id=name,
        category=CATEGORY,
        origin=f"{DATASET}:{name}",
        region=REGION,
        prompt=(path / "instruction.md").read_text(),
        check="",
        references={},
        missing_references=("terraform", "cli", "boto3"),
        missing_reason="CloudOpsBench: a referência é o solution/solve.sh (gate próprio)",
        adaptation=ADAPTATION,
        lifecycle=spec,
    )


# ---------- ciclo de vida ----------


class WorkspaceTarget:
    """O alvo do agente com `AGENT_WORKSPACE=/work` a mais no env (nada mais muda)."""

    def __init__(self, target: Any) -> None:
        self._target = target

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target, name)

    def agent_env(self) -> Any:
        env = self._target.agent_env()
        return replace(env, plain={**env.plain, "AGENT_WORKSPACE": AGENT_WORKSPACE})


@dataclass(frozen=True)
class CloudOpsBenchSpec:
    """O que a tarefa leva para o runner: onde está no clone e os metadados (só registro)."""

    task_dir: Path
    description: str = ""
    keywords: tuple[str, ...] = field(default_factory=tuple)

    def gate(self, task: ModalityTask, toolchain: Toolchain) -> dict[str, Any]:
        """Gate sem agente (`task-prevalidate`): ver `gate_task`."""
        return gate_task(task, toolchain)

    def __call__(self, task, target, ctx, udir, group, rep) -> CloudOpsBenchLifecycle:
        """Fábrica usada pelo runner (mesma assinatura do ciclo de vida das tarefas próprias)."""
        return CloudOpsBenchLifecycle(
            self.task_dir, target.toolchain, Path(udir), inventory=True,
            agent_target=WorkspaceTarget(target),
        )  # fmt: skip


def _tail(text: str, secrets: list[str]) -> str:
    return redact(text[-TAIL_CHARS:], secrets)


def parse_check_result(stdout: str) -> dict[str, Any] | None:
    """O `CHECK_RESULT {json}` do run_check.py (última ocorrência); None se não houver."""
    for line in reversed(stdout.splitlines()):
        if line.startswith(RESULT_MARKER):
            try:
                data = json.loads(line[len(RESULT_MARKER) :])
            except json.JSONDecodeError:
                return None
            return data if isinstance(data, dict) else None
    return None


def diff_inventory(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Ids que entraram/saíram por categoria; categorias com erro em qualquer lado vão à parte."""
    b, a = before.get("categories", {}), after.get("categories", {})
    changed = {}
    for cat in sorted(set(b) & set(a)):
        added = sorted(set(a[cat]) - set(b[cat]))
        removed = sorted(set(b[cat]) - set(a[cat]))
        if added or removed:
            changed[cat] = {"added": added, "removed": removed}
    errors = {**before.get("errors", {}), **after.get("errors", {})}
    return {"changed": changed, "uncovered": sorted(errors)}


class CloudOpsBenchLifecycle:
    """Uma trajetória (ou um gate) de uma tarefa CloudOpsBench; ver a docstring do módulo.

    `work_parent/work` é o workspace do agente. O diretório de estado é temporário no host,
    criado aqui e apagado em `close()`; nunca é montado no container do agente.
    """

    def __init__(
        self, task_dir: Path, toolchain: Toolchain, work_parent: Path,
        inventory: bool = False, agent_target: Any = None,
    ) -> None:  # fmt: skip
        if toolchain.target == REAL_AWS_KIND:
            CloudOpsBenchSource.check_backend(REAL_AWS_KIND)
        if toolchain.mode != "docker":
            raise ValueError("tarefas CloudOpsBench exigem toolchain.mode = 'docker'")
        self.task_dir = Path(task_dir)
        self.tc = toolchain
        self.work_parent = Path(work_parent).resolve()
        self.work = self.work_parent / "work"
        self.inventory = inventory
        self.agent_target = agent_target
        self.state_dir = Path(tempfile.mkdtemp(prefix="iac-cobr-state-")).resolve()
        self.initial_ok: bool | None = None
        self.steps: dict[str, dict[str, Any]] = {}
        self._before: dict[str, Any] | None = None
        self._before_err: str | None = None

    # ---------- execução na toolchain ----------

    def _secrets(self) -> list[str]:
        env = self.tc.sandbox_env()
        return [env[k] for k in AWS_CREDENTIAL_VARS if k in env]

    def _run(self, args: list[str], mounts: list[tuple[str, str, str]]) -> dict[str, Any]:
        """Um passo na toolchain com o estado em /state; devolve rc, saída (sem segredos)."""
        env = {"TASK_STATE_DIR": STATE_MOUNT, "AGENT_WORKSPACE": WS_MOUNT, "AWS_PAGER": ""}
        mounts = [*mounts, (str(KIT_DIR.resolve()), KIT_MOUNT, "ro")]
        secrets = self._secrets()
        try:
            proc = self.tc.run(args, self.state_dir, mounts=mounts, env=env,
                               workdir_mount=STATE_MOUNT)  # fmt: skip
        except subprocess.TimeoutExpired as exc:
            return {"rc": None, "timeout": True, "stdout": "", "error": f"timeout: {exc.timeout}s"}
        except OSError as exc:
            return {"rc": None, "timeout": False, "stdout": "", "error": f"OSError: {exc}"}
        stdout = redact(proc.stdout, secrets)
        # A linha CHECK_RESULT vai em campos próprios (run_check), não na saída.
        shown = "\n".join(x for x in stdout.splitlines() if not x.startswith(RESULT_MARKER))
        return {
            "rc": proc.returncode,
            "timeout": False,
            "stdout": stdout,
            "output": _tail(shown + "\n" + proc.stderr, secrets),
        }

    def _task_mount(self, rel: str) -> tuple[str, str, str]:
        """Só a pasta do passo (lifecycle, tests ou solution), só leitura."""
        sub = Path(rel).parent
        return (str(self.task_dir / sub), f"{TASK_MOUNT}/{sub.as_posix()}", "ro")

    def _script_step(self, rel: str) -> dict[str, Any]:
        args = ["bash", "-c", _RUN_AND_OPEN_WS, "step", f"{TASK_MOUNT}/{rel}"]
        # O script (não confiável) só enxerga um pai temporário com uma cópia do work/: nada mais
        # da pasta da trajetória. O resultado volta para o work/ do agente.
        with tempfile.TemporaryDirectory(prefix="iac-cobr-ws-", ignore_cleanup_errors=True) as tmp:
            parent = Path(tmp).resolve()
            shutil.copytree(self.work, parent / "work", symlinks=True)
            step = self._run(args, [self._task_mount(rel), (str(parent), WS_PARENT_MOUNT, "rw")])
            self._sync_work_back(parent / "work", step)
        step.pop("stdout", None)
        return step

    def _sync_work_back(self, staged: Path, step: dict[str, Any]) -> None:
        """Troca o conteúdo de `self.work` pelo do workspace do passo (se o script o deixou)."""
        if staged.is_symlink() or not staged.is_dir():
            if step.get("rc") == 0:
                step.update(rc=None, error="o script deixou AGENT_WORKSPACE ausente ou inválido")
            return
        for child in self.work.iterdir():
            shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()
        for child in staged.iterdir():
            dest = self.work / child.name
            if child.is_dir() and not child.is_symlink():
                shutil.copytree(child, dest, symlinks=True)
            else:
                shutil.copy2(child, dest, follow_symlinks=False)

    def _inventory(self) -> tuple[dict[str, Any] | None, str | None]:
        step = self._run(["python3", "-I", f"{KIT_MOUNT}/inventory.py"], [])
        if step["rc"] != 0:
            return None, step.get("error") or step.get("output", "")[-500:]
        try:
            return json.loads(step["stdout"].strip().splitlines()[-1]), None
        except (json.JSONDecodeError, IndexError) as exc:
            return None, f"inventário inválido: {exc}"

    # ---------- plant / check / reference ----------

    def plant(self, work: Path | None = None) -> dict[str, Any] | None:
        """Workspace vazio + setup.sh (+ inventário antes); devolve o erro, ou None se ok."""
        self.work.mkdir(parents=True, exist_ok=True)
        self.work.chmod(0o777)  # o agente roda com outro uid
        step = self._script_step(SETUP_SCRIPT)
        self.steps["setup"] = step
        self.initial_ok = step["rc"] == 0
        if not self.initial_ok:
            return {"error": "setup.sh falhou", **step}
        if self.inventory:
            self._before, self._before_err = self._inventory()
        return None

    def run_check(self) -> tuple[bool, dict[str, Any]]:
        """check.py inalterado com o shim; PASS só com exit 0."""
        check = f"{TASK_MOUNT}/{CHECK_SCRIPT}"
        args = ["python3", "-I", f"{KIT_MOUNT}/run_check.py", KIT_MOUNT, check]
        mounts = [self._task_mount(CHECK_SCRIPT), (str(self.work), WS_MOUNT, "ro")]
        step = self._run(args, mounts)
        result = parse_check_result(step.pop("stdout", ""))
        details: dict[str, Any] = {"returncode": step["rc"], "output": step.get("output", "")}
        if step.get("error"):
            details["error"] = step["error"]
        if result is not None:
            details.update(checks=result.get("checks", []), failures=result.get("failures", []),
                           ok_message=result.get("ok_message"))  # fmt: skip
        if step["timeout"]:
            details["timeout"] = True
        return step["rc"] == 0, details

    def check(self, work: Path | None = None, post_reply: bool = False) -> dict[str, Any]:
        """Campos do evento final: check do estado e colateral bruto (diff do inventário).

        `post_reply` não muda nada: o CloudOpsBench não tem check final separado.
        """
        state: dict[str, Any] = {"answer_present": (self.work / ANSWER_FILENAME).is_file()}
        state["check_pass"], state["check_details"] = self.run_check()
        if self.inventory:
            after, after_err = self._inventory()
            if self._before is None or after is None:
                state["collateral_details"] = {
                    "inventory_before_error": self._before_err,
                    "inventory_after_error": after_err,
                }
            else:
                suffix = "after_final" if post_reply else "after"
                files = {"before": "inventory_before.json", "after": f"inventory_{suffix}.json"}
                for key, data in (("before", self._before), ("after", after)):
                    (self.work_parent / files[key]).write_text(json.dumps(data, sort_keys=True))
                state["collateral_details"] = {
                    "inventory": diff_inventory(self._before, after),
                    "inventory_files": files,  # no diretório da trajetória
                }
        return state

    def reference(self) -> dict[str, Any]:
        """solution/solve.sh (só no gate): rc e saída."""
        step = self._script_step(SOLVE_SCRIPT)
        self.steps["solve"] = step
        return step

    def close(self) -> None:
        shutil.rmtree(self.state_dir, ignore_errors=True)
        if self.state_dir.exists():  # Linux: arquivos do root do container
            try:
                self.tc.run(["sh", "-c", "rm -rf /state/* /state/.[!.]*"], self.state_dir,
                            workdir_mount=STATE_MOUNT)  # fmt: skip
            except (subprocess.TimeoutExpired, OSError):
                pass
            shutil.rmtree(self.state_dir, ignore_errors=True)


# ---------- gate (sem agente) ----------


def gate_task(task: ModalityTask, toolchain: Toolchain) -> dict[str, Any]:
    """setup → check (deve reprovar) → solve.sh → check (deve passar). Quem chama faz o reset.

    `outcome` usa os nomes do levantamento (scripts/experiments/cloudopsbench_survey.py).
    """
    row: dict[str, Any] = {
        "task_id": task.task_id, "category": task.category, "modality": "lifecycle",
        "expect": task.expect, "initial_ok": None, "baseline_pass": None, "ref_exec_ok": None,
        "ref_check_pass": None, "valid": False, "outcome": None,
    }  # fmt: skip
    with tempfile.TemporaryDirectory(prefix="iac-cobr-gate-") as tmp:
        life = CloudOpsBenchLifecycle(task.lifecycle.task_dir, toolchain, Path(tmp))
        try:
            failure = life.plant()
            row["setup"] = life.steps["setup"]
            row["initial_ok"] = failure is None
            if failure is not None:
                row["outcome"] = "setup_timeout" if failure["timeout"] else "setup_error"
                return row
            passed, row["check_before"] = life.run_check()
            row["baseline_pass"] = passed
            rc = row["check_before"]["returncode"]
            if rc != 1:
                row["outcome"] = _check_outcome("check_before", rc, row["check_before"])
                return row
            solve = life.reference()
            row["solve"] = solve
            row["ref_exec_ok"] = solve["rc"] == 0
            if not row["ref_exec_ok"]:
                row["outcome"] = "solve_timeout" if solve["timeout"] else "solution_error"
                return row
            passed, row["check_after"] = life.run_check()
            row["ref_check_pass"] = passed
            if not passed:
                rc = row["check_after"]["returncode"]
                row["outcome"] = _check_outcome("check_after", rc, row["check_after"])
                return row
            row["valid"], row["outcome"] = True, "full_chain_ok"
            return row
        finally:
            life.close()


def _check_outcome(stage: str, rc: int | None, details: dict[str, Any]) -> str:
    if details.get("timeout"):
        return f"{stage}_timeout"
    if stage == "check_before":
        return "check_passes_on_seeded_state" if rc == 0 else "check_error_before"
    return "check_fails_after_solution" if rc == 1 else "check_error_after"

"""CloudOpsBench: fonte (pin do commit), ciclo de vida, shim do checkkit, gate, inventário e
recusa da AWS real. Sem Docker: a toolchain é falsa e o clone é montado em tmp_path."""

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from iac_harness.agentic import runner
from iac_harness.agentic.agents import ClaudeCodeAgent
from iac_harness.agentic.conditions import resolve_toolkit
from iac_harness.agentic.runner import AgentRunContext, OwnTaskLifecycle, run_agent_pair
from iac_harness.agentic.targets import AgentEnv
from iac_harness.cli.common import _select_modality_run
from iac_harness.datasets import cloudopsbench
from iac_harness.datasets.cloudopsbench import (
    CloudOpsBenchLifecycle,
    CloudOpsBenchSource,
    WorkspaceTarget,
    diff_inventory,
    gate_task,
    load_task,
    parse_check_result,
)
from iac_harness.datasets.sources import task_source
from iac_harness.modalities.loader import ModalityTask
from iac_harness.toolchain import Toolchain

COMMIT = "a" * 40
KIT = Path(cloudopsbench.__file__).with_name("cloudopsbench_kit")
REAL_ROOT = Path(__file__).parent.parent
KEY_SECRET = "SECRETKEY0123456789abcdef"


# ---------- clone falso ----------


def _clone(tmp_path, commit=COMMIT, packed=False, name="delete-project-queues"):
    repo = tmp_path / "repo"
    git = repo / ".git"
    git.mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    if packed:
        (git / "packed-refs").write_text(f"# pack-refs\n{commit} refs/heads/main\n")
    else:
        (git / "refs/heads").mkdir(parents=True)
        (git / "refs/heads/main").write_text(commit + "\n")
    task = repo / "tasks/aws" / name
    for rel, text in {
        "instruction.md": "Delete the vera2 queues.\n",
        "task.toml": f'[task]\nname = "{name}"\ndescription = "d"\n'
        '[metadata]\nkeywords = ["aws", "sqs"]\n',
        "environment/lifecycle/setup.sh": "echo setup\n",
        "tests/check.py": "import checkkit as ck\nck.ok('x')\n",
        "solution/solve.sh": "echo solve\n",
    }.items():
        (task / rel).parent.mkdir(parents=True, exist_ok=True)
        (task / rel).write_text(text)
    return repo


def test_source_loads_tasks_in_place_with_instruction_verbatim(tmp_path):
    repo = _clone(tmp_path)
    source = task_source(
        {"dataset": "cloudopsbench", "cloudopsbench_dir": str(repo),
         "cloudopsbench_commit": COMMIT}, Path("data"),
    )  # fmt: skip
    assert source == CloudOpsBenchSource(repo, COMMIT)
    [task] = source.load()
    assert task.task_id == "delete-project-queues"
    assert task.prompt == "Delete the vera2 queues.\n"
    assert task.lifecycle.task_dir == (repo / "tasks/aws/delete-project-queues").resolve()
    assert task.lifecycle.keywords == ("aws", "sqs")  # só metadado
    assert task.initial_tf is None and task.check == "" and task.references == {}
    prov = source.provenance()
    assert prov["repo"] == cloudopsbench.REPO_URL and prov["commit"] == COMMIT
    assert prov["tasks"] == ["delete-project-queues"]


def test_agent_prompt_wraps_instruction_like_own_tasks(tmp_path):
    [task] = CloudOpsBenchSource(_clone(tmp_path), COMMIT).load()
    prompt = runner.agent_prompt(task)
    assert prompt.startswith("Delete the vera2 queues.\n\nEnvironment: AWS region us-east-1.")
    assert "harness" not in prompt.lower()


def test_default_dir_is_under_data(tmp_path):
    source = task_source({"dataset": "cloudopsbench"}, tmp_path)
    expected = CloudOpsBenchSource(tmp_path / "cloudopsbench/repo", cloudopsbench.PINNED_COMMIT)
    assert source == expected


@pytest.mark.parametrize("packed", [False, True])
def test_commit_pin_mismatch_is_refused(tmp_path, packed):
    repo = _clone(tmp_path, commit="b" * 40, packed=packed)
    with pytest.raises(SystemExit, match="esperado " + COMMIT):
        CloudOpsBenchSource(repo, COMMIT).load()
    assert CloudOpsBenchSource(repo, "b" * 40).load()


def test_missing_clone_is_refused_with_hint(tmp_path):
    with pytest.raises(SystemExit, match="git clone"):
        CloudOpsBenchSource(tmp_path / "nope", COMMIT).load()


def test_real_aws_is_refused_for_this_source(tmp_path):
    repo = _clone(tmp_path)
    cfg = {"modality": {"dataset": "cloudopsbench", "cloudopsbench_dir": str(repo),
                        "cloudopsbench_commit": COMMIT}, "sandbox": {"kind": "aws"}}  # fmt: skip
    with pytest.raises(SystemExit, match="nunca na AWS real"):
        _select_modality_run(cfg, None, ["terraform"])
    cfg["sandbox"]["kind"] = "aws-emulator"
    assert [t.task_id for t in _select_modality_run(cfg, None, ["terraform"])[0]] == [
        "delete-project-queues"
    ]


def test_lifecycle_refuses_real_aws_toolchain(tmp_path):
    tc = FakeToolchain()
    tc.target = "aws"
    with pytest.raises(SystemExit, match="AWS real"):
        CloudOpsBenchLifecycle(tmp_path, tc, tmp_path)


# ---------- ciclo de vida (toolchain falsa) ----------


class FakeToolchain:
    target = "aws-emulator"
    mode = "docker"

    def __init__(self, check_rcs=(1,), fail_setup=False):
        self.calls = []
        self.check_rcs = list(check_rcs)
        self.fail_setup = fail_setup

    def sandbox_env(self):
        return {"AWS_ACCESS_KEY_ID": "AKIDEMU", "AWS_SECRET_ACCESS_KEY": KEY_SECRET}

    def run(self, args, workdir, timeout_s=None, *, mounts=(), env=None, workdir_mount="/work"):
        self.calls.append({"args": list(args), "workdir": Path(workdir), "mounts": list(mounts),
                           "env": dict(env or {}), "workdir_mount": workdir_mount})  # fmt: skip
        script = args[-1]
        if script.endswith("setup.sh"):
            # o setup grava o seed no diretório de estado (cwd = /state)
            (Path(workdir) / "seed_state.json").write_text('{"q": 1}')
            return subprocess.CompletedProcess(args, 1 if self.fail_setup else 0,
                                               f"seeded {KEY_SECRET}", "")  # fmt: skip
        if script.endswith("check.py"):
            rc = self.check_rcs.pop(0)
            res = {"returncode": rc, "checks": [{"kind": "check", "passed": rc == 0,
                                                 "message": "m"}],
                   "failures": [] if rc == 0 else ["m"], "ok_message": None}  # fmt: skip
            return subprocess.CompletedProcess(args, rc, "out\nCHECK_RESULT " + json.dumps(res),
                                               "")  # fmt: skip
        if script.endswith("inventory.py"):
            inv = {"categories": {"us-east-1:sqs_queues": ["q1"]}, "errors": {}}
            if any(c["args"][-1].endswith("check.py") for c in self.calls):
                inv["categories"]["us-east-1:sqs_queues"] = ["q2"]
            return subprocess.CompletedProcess(args, 0, json.dumps(inv), "")
        return subprocess.CompletedProcess(args, 0, "solved", "")


def _task_dir(tmp_path):
    return _clone(tmp_path) / "tasks/aws/delete-project-queues"


def test_state_dir_persists_from_setup_to_check_at_the_same_path(tmp_path):
    tc = FakeToolchain()
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), tc, tmp_path / "unit", inventory=True)
    assert life.plant() is None
    life.run_check()
    setup = next(c for c in tc.calls if c["args"][-1].endswith("setup.sh"))
    check = next(c for c in tc.calls if c["args"][-1].endswith("check.py"))
    for call in (setup, check):
        assert call["workdir"] == life.state_dir and call["workdir_mount"] == "/state"
        assert call["env"]["TASK_STATE_DIR"] == "/state"
    assert (life.state_dir / "seed_state.json").read_text() == '{"q": 1}'
    # cada passo só vê a própria pasta da tarefa, só leitura
    assert (str(life.task_dir / "environment/lifecycle"), "/task/environment/lifecycle",
            "ro") in setup["mounts"]  # fmt: skip
    assert not any("solution" in m[0] or "tests" in m[0] for m in setup["mounts"])
    assert (str(life.task_dir / "tests"), "/task/tests", "ro") in check["mounts"]
    state = life.state_dir
    life.close()
    assert not state.exists()


def test_agent_workspace_maps_to_the_agent_work_dir(tmp_path):
    tc = FakeToolchain()
    unit = tmp_path / "unit"
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), tc, unit)
    life.plant()
    life.run_check()
    setup, check = tc.calls[0], tc.calls[1]
    # setup: o pai do /work montado rw (setups fazem rm -rf "$AGENT_WORKSPACE")
    assert setup["env"]["AGENT_WORKSPACE"] == "/ws/work"
    ws = [m for m in setup["mounts"] if m[1] == "/ws"]
    assert len(ws) == 1 and ws[0][2] == "rw" and ws[0][0] != str(unit.resolve())
    assert life.work == unit.resolve() / "work" and life.work.is_dir()
    # check: o mesmo diretório, só leitura
    assert (str(unit.resolve() / "work"), "/ws/work", "ro") in check["mounts"]
    # agente: o mesmo diretório visto como /work
    base = AgentEnv({"AWS_REGION": "us-east-1"}, {"AWS_SECRET_ACCESS_KEY": "x"})
    target = WorkspaceTarget(type("T", (), {"agent_env": lambda self: base, "kind": "k"})())
    assert target.agent_env().plain["AGENT_WORKSPACE"] == "/work"
    assert target.agent_env().secret == base.secret and target.kind == "k"
    life.close()


def test_scripts_only_see_a_temp_parent_with_a_copy_of_work(tmp_path):
    seen = {}

    class Tc(FakeToolchain):
        def run(self, args, workdir, timeout_s=None, *, mounts=(), env=None, workdir_mount="/work"):
            if args[-1].endswith("setup.sh"):
                parent = Path(next(m[0] for m in mounts if m[1] == "/ws"))
                seen["entries"] = sorted(p.name for p in parent.iterdir())
                seen["has_secret"] = (parent / "work" / "keep.txt").is_file()
                (parent / "work" / "made.tf").write_text("x")  # o setup recria o workspace
            return super().run(args, workdir, timeout_s, mounts=mounts, env=env,
                               workdir_mount=workdir_mount)  # fmt: skip

    unit = tmp_path / "unit"
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), Tc(), unit, inventory=True)
    (unit / "work").mkdir(parents=True)
    (unit / "work" / "keep.txt").write_text("k")
    (unit / "events.jsonl").write_text("{}")
    (unit / "session").mkdir()
    life.plant()
    assert seen["entries"] == ["work"] and seen["has_secret"]
    assert (life.work / "made.tf").read_text() == "x"
    life.close()


def test_state_dir_tests_and_solution_never_reach_the_agent_argv(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gw.example")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "tok-0123456789")
    tc = FakeToolchain()
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), tc, tmp_path / "unit")
    life.plant()

    class Base:
        kind = "aws-emulator"

        def agent_env(self):
            return AgentEnv({"AWS_REGION": "us-east-1"}, {}, (("/ca.pem", "/etc/ca.pem"),))

        def agent_networks(self):
            return ["iac-sandbox"]

    root = tmp_path / "root"
    (root / "toolkit").mkdir(parents=True)
    shutil.copy(REAL_ROOT / "toolkit/toolkits.toml", root / "toolkit/toolkits.toml")
    target = WorkspaceTarget(Base())
    argv, _ = ClaudeCodeAgent().docker_argv(
        "p", life.work, resolve_toolkit("none", root), "m", target, "n", target.agent_env()
    )
    joined = " ".join(argv)
    assert str(life.state_dir) not in joined and "/state" not in joined
    assert str(life.task_dir) not in joined
    assert "AGENT_WORKSPACE=/work" in argv
    life.close()


def test_check_records_per_check_results_and_redacts_secrets(tmp_path):
    tc = FakeToolchain(check_rcs=[1])
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), tc, tmp_path / "unit", inventory=True)
    life.plant()
    assert KEY_SECRET not in json.dumps(life.steps)
    state = life.check()
    assert state["check_pass"] is False
    details = state["check_details"]
    assert details["returncode"] == 1 and details["failures"] == ["m"]
    assert details["checks"][0]["kind"] == "check"
    assert "CHECK_RESULT" not in details["output"]
    inv = state["collateral_details"]["inventory"]
    assert inv["changed"] == {"us-east-1:sqs_queues": {"added": ["q2"], "removed": ["q1"]}}
    life.close()


def test_check_stores_raw_inventories_next_to_the_trajectory(tmp_path):
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), FakeToolchain(), tmp_path / "unit",
                                  inventory=True)  # fmt: skip
    life.plant()
    details = life.check()["collateral_details"]
    unit = tmp_path / "unit"
    assert details["inventory_files"] == {"before": "inventory_before.json",
                                          "after": "inventory_after.json"}  # fmt: skip
    assert json.loads((unit / "inventory_before.json").read_text())["categories"] == {
        "us-east-1:sqs_queues": ["q1"]}  # fmt: skip
    assert json.loads((unit / "inventory_after.json").read_text())["categories"] == {
        "us-east-1:sqs_queues": ["q2"]}  # fmt: skip
    assert "q1" not in json.dumps(details["inventory"]["changed"]["us-east-1:sqs_queues"]["added"])
    life.close()


def test_setup_failure_is_initial_fail_without_check(tmp_path):
    tc = FakeToolchain(fail_setup=True)
    life = CloudOpsBenchLifecycle(_task_dir(tmp_path), tc, tmp_path / "unit")
    failure = life.plant()
    assert failure["error"] == "setup.sh falhou" and life.initial_ok is False
    life.close()


# ---------- runner: costura do ciclo de vida ----------


class FakeExecutor:
    def override_for(self, files):
        return 'provider "aws" {}\n'


class FakeTarget:
    kind = "aws-emulator"
    toolchain = None

    def __init__(self):
        self.executor = FakeExecutor()

    def reset(self):
        pass

    def after_trajectory(self):
        pass

    def check_proxy(self):
        pass


class FakeAgent:
    name = "fake"

    def run(self, prompt, workdir, condition, model, target, out_dir):
        from iac_harness.agentic.agents import AgentResult

        self.target = target
        return AgentResult(
            final_text="done", usage={}, cost_usd=0.0, num_turns=1, tool_calls=[],
            tool_counts={}, transcript=out_dir / "t.jsonl", init={"plugins": []}, exit_code=0,
            timed_out=False, duration_s=1.0, is_error=False, subtype="success",
        )  # fmt: skip


def _ctx(tmp_path, agent):
    (tmp_path / "toolkit").mkdir(exist_ok=True)
    shutil.copy(REAL_ROOT / "toolkit/toolkits.toml", tmp_path / "toolkit/toolkits.toml")
    return AgentRunContext(run_id="r", runs_dir=tmp_path / "runs", agent=agent,
                           plugin_root=tmp_path, strata={})  # fmt: skip


class Rec:
    def __init__(self):
        self.rows = []

    def record(self, row):
        self.rows.append(row)


def test_own_tasks_use_the_default_lifecycle_and_the_target_as_is(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "run_check", lambda *a, **k: (True, {"x": 1}))
    built = []
    real = runner.OwnTaskLifecycle

    def spy(*a):
        built.append(real(*a))
        return built[-1]

    monkeypatch.setattr(runner, "OwnTaskLifecycle", spy)
    task = ModalityTask(task_id="t1", category="create", origin="authored", region="us-east-1",
                        prompt="p", check="", references={})  # fmt: skip
    agent, target = FakeAgent(), FakeTarget()
    final = run_agent_pair(task, "none", "m", 1, target, Rec(), _ctx(tmp_path, agent))
    assert isinstance(built[0], OwnTaskLifecycle) and agent.target is target
    assert final["check_pass"] is True and final["check_details"] == {"x": 1}
    assert final["initial_ok"] is None


def test_tasks_with_lifecycle_use_it_for_plant_check_and_close(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "run_check", lambda *a, **k: pytest.fail("check próprio"))
    events = []

    class Life:
        initial_ok = True
        agent_target = "wrapped"

        def __init__(self, *a):
            events.append("init")

        def plant(self, work):
            events.append("plant")
            work.mkdir(parents=True)

        def check(self, work, post_reply=False):
            events.append("check")
            return {"check_pass": False, "check_details": {"returncode": 1}}

        def close(self):
            events.append("close")

    task = ModalityTask(task_id="t1", category="ops", origin="cloudopsbench:t1",
                        region="us-east-1", prompt="p", check="", references={},
                        lifecycle=Life)  # fmt: skip
    agent = FakeAgent()
    final = run_agent_pair(task, "none", "m", 1, FakeTarget(), Rec(), _ctx(tmp_path, agent))
    assert events == ["init", "plant", "check", "close"]
    assert agent.target == "wrapped"
    assert final["check_pass"] is False and final["initial_ok"] is True


# ---------- gate ----------


def _cobr_task(tmp_path):
    [task] = CloudOpsBenchSource(_clone(tmp_path), COMMIT).load()
    return task


@pytest.mark.parametrize(
    ("rcs", "valid", "outcome"),
    [
        ([1, 0], True, "full_chain_ok"),
        ([0], False, "check_passes_on_seeded_state"),
        ([2], False, "check_error_before"),
        ([1, 1], False, "check_fails_after_solution"),
        ([1, 2], False, "check_error_after"),
    ],
)
def test_gate_chain(tmp_path, rcs, valid, outcome, monkeypatch):
    tc = FakeToolchain(check_rcs=rcs)
    row = gate_task(_cobr_task(tmp_path), tc)
    assert row["valid"] is valid and row["outcome"] == outcome
    if valid:
        assert (row["baseline_pass"], row["ref_exec_ok"], row["ref_check_pass"]) == (
            False, True, True,
        )  # fmt: skip
        steps = [c["args"][-1].rsplit("/", 1)[-1] for c in tc.calls]
        assert steps == ["setup.sh", "check.py", "solve.sh", "check.py"]


def test_gate_setup_error(tmp_path):
    row = gate_task(_cobr_task(tmp_path), FakeToolchain(fail_setup=True))
    assert row["outcome"] == "setup_error" and row["initial_ok"] is False


# ---------- inventário ----------


def test_diff_inventory_reports_changes_and_uncovered_categories():
    before = {"categories": {"a": ["1", "2"], "b": ["x"]}, "errors": {"c": "NotImplemented"}}
    after = {"categories": {"a": ["2", "3"], "b": ["x"]}, "errors": {"d": "boom"}}
    assert diff_inventory(before, after) == {
        "changed": {"a": {"added": ["3"], "removed": ["1"]}},
        "uncovered": ["c", "d"],
    }


def _load(name):
    spec = importlib.util.spec_from_file_location(f"cobr_{name}", KIT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_inventory_tolerates_unsupported_apis():
    inv_mod = _load("inventory")

    class Client:
        def __init__(self, name):
            self.name = name

        def can_paginate(self, op):
            return False

        def __getattr__(self, op):
            def call(**kw):
                if self.name == "sqs":
                    return {"QueueUrls": ["u1"]}
                if self.name == "athena":
                    raise RuntimeError("not implemented in this emulator")
                return {}

            return call

    class Session:
        def client(self, name, region_name=None):
            return Client(name)

    out = inv_mod.inventory(Session())
    assert out["categories"]["us-east-1:sqs_queues"] == ["u1"]
    assert "us-east-1:athena_workgroups" in out["errors"]
    assert "us-east-1:athena_workgroups" not in out["categories"]


# ---------- shim do checkkit (semântica do fake_checkkit.py deles) ----------


@pytest.fixture
def ck(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_STATE_DIR", str(tmp_path))
    return _load("checkkit")


def test_checkkit_check_records_and_continues(ck):
    assert ck.check(True, "a") is True
    assert ck.check(False, "b") is False
    assert ck.failures == ["b"]
    with pytest.raises(ck.VerificationFailure, match="^b$"):
        ck.ok("done")


def test_checkkit_fail_and_require_stop(ck):
    ck.check(False, "first")
    with pytest.raises(ck.VerificationFailure) as exc:
        ck.require(False, "second")
    assert str(exc.value) == "first; second"
    assert isinstance(exc.value, AssertionError)
    ck.require(True, "never added")
    assert ck.failures == ["first", "second"]


def test_checkkit_ok_stores_message_when_clean(ck):
    ck.check(1, "a")
    ck.ok("all good")
    assert ck.ok_message == "all good"
    assert [r["passed"] for r in ck.results] == [True]


def test_checkkit_helpers(ck, tmp_path, monkeypatch):
    (tmp_path / "seed_state.json").write_text('{"k": 2}')
    assert ck.seed() == {"k": 2}
    assert ck.as_list(None) == [] and ck.as_list("x") == ["x"] and ck.as_list(("a",)) == ["a"]
    monkeypatch.setenv("AWS_REGION", "us-west-2")
    assert ck.region() == "us-west-2"
    assert {"region", "account_id", "client", "resource", "seed", "as_list", "check",
            "require", "fail", "ok"} <= set(dir(ck))  # fmt: skip


@pytest.mark.parametrize(
    ("body", "rc"),
    [
        ("ck.check(True, 'a')\nck.ok('fine')\n", 0),
        ("ck.check(False, 'a')\nck.ok('fine')\n", 1),
        ("import sys\nsys.exit(1)\n", 1),
        ("raise ValueError('boom')\n", 2),
        ("assert False, 'x'\n", 1),
        ("import sys\nsys.exit(0)\n", 0),
        ("import sys\nsys.exit(None)\n", 0),
        ("import sys\nsys.exit(3)\n", 2),
        ("import sys\nsys.exit('msg')\n", 2),
    ],
)
def test_run_check_exit_codes_and_result_line(tmp_path, body, rc):
    check = tmp_path / "check.py"
    check.write_text("import checkkit as ck\n" + body)
    proc = subprocess.run(
        [sys.executable, "-I", str(KIT / "run_check.py"), str(KIT), str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=60,
    )  # fmt: skip
    assert proc.returncode == rc
    result = parse_check_result(proc.stdout)
    assert result["returncode"] == rc
    if "ck.ok('fine')" in body and rc == 0:
        assert result["ok_message"] == "fine"


# ---------- toolchain: extras só quando pedidos ----------


def test_toolchain_extras_and_credentials_never_in_env(tmp_path, monkeypatch):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    tc = Toolchain()
    tc.run(["true"], tmp_path)
    plain = seen["cmd"]
    assert plain[plain.index("-w") + 1] == "/work"
    tc.run(["true"], tmp_path, mounts=[("/h", "/c", "ro")], env={"A": "b"}, workdir_mount="/s")
    cmd = seen["cmd"]
    assert f"{tmp_path.resolve()}:/s" in cmd and "/h:/c:ro" in cmd and "A=b" in cmd
    assert cmd[cmd.index("-w") + 1] == "/s"
    assert not any(a.endswith(":ro") and "/h" in a for a in plain) and "A=b" not in plain
    with pytest.raises(ValueError, match="credenciais"):
        tc.run(["true"], tmp_path, env={"AWS_SECRET_ACCESS_KEY": "x"})


def test_run_check_records_message_of_non_int_system_exit(tmp_path):
    check = tmp_path / "check.py"
    check.write_text("import sys\nsys.exit('bad thing')\n")
    proc = subprocess.run(
        [sys.executable, "-I", str(KIT / "run_check.py"), str(KIT), str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=60,
    )  # fmt: skip
    assert proc.returncode == 2
    assert parse_check_result(proc.stdout)["error"] == "bad thing"


def test_pin_warning_and_provenance(tmp_path, capsys):
    other = "b" * 40
    cloudopsbench.source_from_config({"cloudopsbench_commit": other}, tmp_path)
    assert other in capsys.readouterr().err
    cloudopsbench.source_from_config({}, tmp_path)
    assert capsys.readouterr().err == ""
    repo = _clone(tmp_path, commit=COMMIT)
    prov = CloudOpsBenchSource(repo, COMMIT).provenance()
    assert prov["commit"] == COMMIT and prov["head"] == COMMIT
    assert prov["default_commit"] == cloudopsbench.PINNED_COMMIT


def test_gate_is_reachable_through_the_spec(tmp_path, monkeypatch):
    task = load_task(_task_dir(tmp_path))
    monkeypatch.setattr(cloudopsbench, "gate_task", lambda t, tc: {"via": t.task_id})
    assert task.lifecycle.gate(task, object()) == {"via": "delete-project-queues"}


# ---------- contra o fake_checkkit.py deles (se o clone existir) ----------

FAKE = REAL_ROOT / "data/cloudopsbench/repo/scripts/fake_checkkit.py"


@pytest.mark.skipif(not FAKE.is_file(), reason="clone do CloudOpsBench ausente")
def test_shim_matches_the_real_fake_checkkit(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("cobr_fake_checkkit", FAKE)
    fake_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fake_mod)
    monkeypatch.setenv("TASK_STATE_DIR", str(tmp_path))
    (tmp_path / "seed_state.json").write_text('{"k": [1]}')

    def scenarios(kit):
        """Roda cada sequência num módulo novo; devolve (exceção, falhas, mensagem ok)."""
        out = []
        steps = [
            [("check", True, "a"), ("ok", "fine")],
            [("check", False, "a"), ("check", False, "b"), ("ok", "x")],
            [("check", False, "a"), ("require", False, "b")],
            [("require", True, "a"), ("ok", "y")],
            [("fail", "boom")],
            [("check", 0, "z")],
            [("ok",)],
        ]
        for seq in steps:
            mod = kit()
            exc = None
            try:
                for op, *args in seq:
                    getattr(mod, op)(*args)
            except BaseException as e:  # noqa: BLE001
                exc = (type(e).__name__, isinstance(e, AssertionError), str(e))
            out.append((exc, list(mod.failures), mod.ok_message))
        return out

    ours = scenarios(lambda: _load("checkkit"))
    theirs = scenarios(lambda: fake_mod.build({}, {"k": [1]}))
    assert ours == theirs
    # return values e helpers
    mine, fake = _load("checkkit"), fake_mod.build({}, {"k": [1]})
    assert mine.check(1, "m") is fake.check(1, "m") is True
    assert mine.check(0, "m") is fake.check(0, "m") is False
    assert mine.seed() == fake.seed()
    assert mine.as_list("x") == ["x"] and mine.as_list(None) == []

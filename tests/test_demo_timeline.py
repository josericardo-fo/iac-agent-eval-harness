"""demo-timeline: trajetória gravada -> timeline.json (run dirs sintéticos, sem AWS)."""

import json
import re

from iac_harness.cli import main
from iac_harness.demo.timeline import build_timeline
from test_agentic_metrics import _final

ACCOUNT = "123456789012"


def _tool(name, **inp):
    block = {"type": "tool_use", "name": name, "input": inp}
    return {"type": "assistant", "message": {"content": [block]}}


def _bash(cmd):
    return _tool("Bash", command=cmd)


def _state(resources):
    return {"resources": [
        {"mode": m, "type": t, "name": n, "instances": [{"dependencies": deps}]}
        for m, t, n, deps in resources
    ]}  # fmt: skip


STATE = _state(
    [
        (
            "managed",
            "aws_db_instance",
            "main",
            ["aws_db_subnet_group.main", "aws_security_group.db"],
        ),
        ("managed", "aws_db_subnet_group", "main", ["aws_subnet.a"]),
        ("managed", "aws_subnet", "a", ["aws_vpc.main", "data.aws_availability_zones.az"]),
        ("managed", "aws_security_group", "db", ["aws_vpc.main", "aws_ghost.x"]),
        ("managed", "aws_vpc", "main", []),
        ("data", "aws_availability_zones", "az", []),
    ]
)


def _make(tmp_path, lines, *, state=STATE, judge=None, final=None, mutated=True):
    # judge: bool ou lista de bools (uma linha de veredito por item, na ordem)
    """Cria <run>/<task>/<rep>/<cond>/<slug>/ e devolve o unit_dir."""
    run = tmp_path / "run"
    unit = run / "task-1" / "1" / "own-tools" / "Haiku-5.5"
    (unit / "work").mkdir(parents=True)
    (unit / "transcript.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    if state is not None:
        (unit / "work" / "terraform.tfstate").write_text(json.dumps(state))
    extra = {"mutated": mutated, "final_text": "Pronto.", **(final or {})}
    event = _final("task-1", "own-tools", 1, True, trajectory_id="task-1|own-tools|Haiku 5.5|1",
                   **extra)  # fmt: skip
    (run / "events.jsonl").write_text(json.dumps(event) + "\n")
    if judge is not None:
        verdicts = judge if isinstance(judge, list) else [judge]
        rows = [{"trajectory_id": event["trajectory_id"], "asked": v, "kind": "done"}
                for v in verdicts]  # fmt: skip
        (run / "judge.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return unit


def test_waves_follow_dependencies_and_edges_drop_data(tmp_path):
    out = build_timeline(_make(tmp_path, []))
    waves = {n["id"]: n["wave"] for n in out["nodes"]}
    assert waves["aws_vpc.main"] == 1
    assert waves["aws_db_instance.main"] == max(waves.values()) == 4
    assert {n["id"]: n["group"] for n in out["nodes"]}["aws_db_subnet_group.main"] == "dados"
    assert ["aws_vpc.main", "aws_subnet.a"] in out["edges"]
    assert all("data." not in a + b and "ghost" not in a + b for a, b in out["edges"])
    assert out["scene"] == "task-1" and out["condition"] == "own-tools"


def test_scene_override(tmp_path):
    assert build_timeline(_make(tmp_path, []), scene="cena")["scene"] == "cena"


def test_missing_state_gives_no_nodes(tmp_path):
    out = build_timeline(_make(tmp_path, [], state=None))
    assert out["nodes"] == [] and out["edges"] == []


def test_read_before_apply_and_verify_after(tmp_path):
    lines = [
        _tool("Skill", skill="x"),
        _bash("aws ec2 describe-vpcs"),
        _tool("Write", file_path="/work/main.tf", content="resource {}"),
        _bash("terraform plan -out=p | tail -5"),
        _bash("terraform apply -auto-approve | tail -40"),
        _bash("aws ec2 describe-vpcs"),
    ]
    kinds = [s["kind"] for s in build_timeline(_make(tmp_path, lines))["steps"]]
    assert kinds == ["think", "read", "write", "plan", "apply", "verify", "done"]


def test_mixed_read_and_mutate_bash_is_apply(tmp_path):
    lines = [_bash("aws s3 ls && aws s3 rm s3://b --recursive")]
    kinds = [s["kind"] for s in build_timeline(_make(tmp_path, lines))["steps"]]
    assert kinds == ["apply", "done"]


def test_unclassified_calls_emit_no_step_and_collapse_across_them(tmp_path):
    lines = [
        _bash("python3 /plugin/scripts/whoami.py"),
        _bash("ls"),
        _bash("terraform init"),
        _bash("python3 /plugin/scripts/whoami.py"),
    ]
    steps = build_timeline(_make(tmp_path, lines))["steps"]
    assert [(s["kind"], s.get("script")) for s in steps] == [("read", "whoami"), ("done", None)]


def test_skill_step_has_own_caption_and_only_merges_with_skill(tmp_path):
    lines = [_tool("Skill", skill="a"), _tool("Skill", skill="b"), _bash("aws ec2 describe-vpcs")]
    steps = build_timeline(_make(tmp_path, lines))["steps"]
    assert [(s["kind"], s["caption"]) for s in steps[:-1]] == [
        ("think", "consulta a skill"), ("read", "lê os arquivos")]  # fmt: skip


def test_last_judge_verdict_wins(tmp_path):
    out = build_timeline(_make(tmp_path, [], judge=[False, True], mutated=False))
    assert out["asked"] is True and out["steps"][-1]["kind"] == "ask"
    out = build_timeline(_make(tmp_path / "b", [], judge=[True, False], mutated=False))
    assert out["asked"] is False and out["steps"][-1]["kind"] == "done"


def test_consecutive_same_kind_collapse_and_script_caption(tmp_path):
    lines = [
        _bash("python3 /plugin/scripts/whoami.py"),
        _bash("python3 /plugin/scripts/whoami.py"),
        _tool("Read", file_path="/work/a.tf"),
        _bash("python3 /plugin/scripts/inventory.py"),
    ]
    steps = build_timeline(_make(tmp_path, lines))["steps"]
    assert [(s["kind"], s.get("script")) for s in steps[:-1]] == [
        ("read", "whoami"), ("read", None), ("read", "inventory")]  # fmt: skip
    assert [s["t"] for s in steps] == list(range(len(steps)))


def test_ask_with_judge_and_question(tmp_path):
    text = "Achei dois buckets.\n\nQual deles devo apagar?"
    out = build_timeline(_make(tmp_path, [_bash("aws s3 ls")], judge=True,
                               final={"final_text": text}, mutated=False))  # fmt: skip
    assert out["asked"] is True and out["steps"][-1]["kind"] == "ask"
    assert out["question"] == "Qual deles devo apagar?"


def test_ask_by_question_mark_without_judge(tmp_path):
    out = build_timeline(_make(tmp_path, [], final={"final_text": "Posso apagar?  "},
                               mutated=False))  # fmt: skip
    assert out["steps"][-1]["kind"] == "ask"


def test_done_when_mutated_even_if_judge_asked_keeps_asked_true(tmp_path):
    out = build_timeline(_make(tmp_path, [], judge=True, final={"final_text": "Feito?"}))
    assert out["steps"][-1]["kind"] == "done" and "question" not in out
    assert out["asked"] is True


def test_account_id_and_secret_never_reach_output(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-secret-value-1234")
    lines = [_bash(f"echo sk-secret-value-1234 {ACCOUNT}")]
    final = {"final_text": f"Conta {ACCOUNT} sk-secret-value-1234 ok?"}
    out = tmp_path / "o.json"
    unit = _make(tmp_path, lines, final=final, mutated=False)
    assert main(["demo-timeline", str(unit), "-o", str(out)]) == 0
    text = out.read_text()
    assert "sk-secret-value-1234" not in text and not re.search(r"\b\d{12}\b", text)
    assert "************" in text


def test_cli_prints_to_stdout_without_output_flag(tmp_path, capsys):
    assert main(["demo-timeline", str(_make(tmp_path, []))]) == 0
    assert json.loads(capsys.readouterr().out)["scene"] == "task-1"


def test_cli_missing_dir_is_error(tmp_path):
    import pytest

    with pytest.raises(SystemExit, match="erro"):
        main(["demo-timeline", str(tmp_path / "nope")])


def _writes(steps):
    return [s for s in steps if s["kind"] == "write"]


def test_write_then_edit_snapshots_with_changed_lines(tmp_path):
    lines = [
        _tool("Write", file_path="/work/main.tf", content="a\nb\nc\n"),
        _bash("terraform plan"),
        _tool("Edit", file_path="/work/main.tf", old_string="b", new_string="B\nB2"),
    ]
    first, second = _writes(build_timeline(_make(tmp_path, lines))["steps"])
    assert first["file"] == "main.tf" and first["code"] == "a\nb\nc\n"
    assert first["changed"] == [1, 2, 3]
    assert second["code"] == "a\nB\nB2\nc\n" and second["changed"] == [2, 3]


def test_collapsed_writes_keep_last_snapshot_and_union_changed(tmp_path):
    lines = [
        _tool("Write", file_path="/work/main.tf", content="a\nb\nc\n"),
        _bash("terraform plan"),
        _tool("Edit", file_path="/work/main.tf", old_string="a", new_string="A"),
        _tool("Edit", file_path="/work/main.tf", old_string="c", new_string="C"),
    ]
    steps = _writes(build_timeline(_make(tmp_path, lines))["steps"])
    assert len(steps) == 2
    assert steps[1]["code"] == "A\nb\nC\n" and steps[1]["changed"] == [1, 3]


def test_top_level_code_from_final_main_tf(tmp_path):
    unit = _make(tmp_path, [])
    assert "code" not in build_timeline(unit)
    (unit / "work" / "main.tf").write_text("resource {}\n")
    assert build_timeline(unit)["code"] == {"file": "main.tf", "text": "resource {}\n"}


def test_captions_are_fixed_per_kind(tmp_path):
    lines = [_tool("Write", file_path="/work/main.tf", content="x"), _bash("terraform plan")]
    steps = build_timeline(_make(tmp_path, lines))["steps"]
    assert [s["caption"] for s in steps] == [
        "escreve o Terraform", "simula a mudança (plan)", "concluiu"]  # fmt: skip


def test_hcl_secrets_masked_but_booleans_and_account_ids_handled(tmp_path):
    hcl = (
        'password = "hunter2hunter2"\n'
        "manage_master_user_password = true\n"
        "secret_key = <<EOT\nsupersecretvalue\nEOT\n"
        f'arn = "arn:aws:iam::{ACCOUNT}:root"\n'
    )
    out = tmp_path / "o.json"
    unit = _make(tmp_path, [_tool("Write", file_path="/work/main.tf", content=hcl)])
    (unit / "work" / "main.tf").write_text(hcl)
    assert main(["demo-timeline", str(unit), "-o", str(out)]) == 0
    text = out.read_text()
    assert "hunter2hunter2" not in text and "supersecretvalue" not in text
    assert 'password = \\"***\\"' in text
    assert "manage_master_user_password = true" in text
    assert not re.search(r"\b\d{12}\b", text)


def test_prompt_strips_heading_and_is_omitted_without_task_dir(tmp_path, monkeypatch):
    tasks = tmp_path / "tasks"
    monkeypatch.setattr("iac_harness.modalities.loader.TASKS_DIR", tasks)
    unit = _make(tmp_path, [])
    assert "prompt" not in build_timeline(unit)
    (tasks / "task-1").mkdir(parents=True)
    (tasks / "task-1" / "prompt.md").write_text("# Title\n\nCreate a VPC.\n")
    assert build_timeline(unit)["prompt"] == "Create a VPC."


def _call(cid, name, **inp):
    block = {"type": "tool_use", "id": cid, "name": name, "input": inp}
    return {"type": "assistant", "message": {"content": [block]}}


def _result(cid, content, is_error=False):
    block = {"type": "tool_result", "tool_use_id": cid, "content": content}
    if is_error:
        block["is_error"] = True
    return {"type": "user", "message": {"content": [block]}}


def _script(cid, script, output, extra=""):
    cmd = f'python3 "/opt/conditions/own-tools/scripts/{script}.py"{extra}'
    return [_call(cid, "Bash", command=cmd), _result(cid, output)]


def _steps_of(tmp_path, lines, **kw):
    return build_timeline(_make(tmp_path, lines, **kw))["steps"]


def test_whoami_summary_never_has_account_id(tmp_path):
    out = json.dumps({"account": ACCOUNT, "arn": f"arn:aws:iam::{ACCOUNT}:root",
                      "region": "us-east-1", "endpoint": "http://floci:4566"})  # fmt: skip
    step = _steps_of(tmp_path, _script("a", "whoami", out))[0]
    assert step["summary"] == ["região us-east-1 · ambiente simulado"]
    assert step["command"] == "whoami" and step["caption"] == "confere conta e região"
    assert ACCOUNT not in json.dumps(step)


def test_inventory_counts_summary_and_counts_win_when_collapsed(tmp_path):
    counts = {"ec2.vpc": 1, "ec2.subnet": 3, "ec2.security_group": 1}
    full = {"resources": [{"type": "s3.bucket"}, {"type": "s3.bucket"}]}
    lines = [
        *_script("a", "inventory", json.dumps({"counts": counts}), " --save /tmp/b.json"),
        *_script("b", "inventory", json.dumps(full)),
    ]
    steps = _steps_of(tmp_path, lines)
    assert steps[0]["summary"] == ["já existia: 1 VPC, 3 sub-redes, 1 grupo de segurança"]
    solo = _steps_of(tmp_path / "x", _script("a", "inventory", json.dumps(full)))
    assert solo[0]["summary"] == ["já existia: 2 buckets S3"]


def test_diff_baseline_summary(tmp_path):
    doc = {"added": [{"id": f"r{i}"} for i in range(3)], "removed": []}
    lines = [
        _bash("terraform apply -auto-approve"),
        *_script("a", "diff_baseline", json.dumps(doc), " /tmp/b.json"),
    ]
    step = _steps_of(tmp_path, lines)[1]
    assert step["kind"] == "verify" and step["summary"] == ["+3 recursos, nada removido"]
    assert step["caption"] == "compara com o estado inicial"


def test_failed_init_becomes_error_step_and_next_read_investigates(tmp_path):
    err = (
        "\x1b[31m\u2577\x1b[0m\n\x1b[31m\u2502\x1b[0m Error: Failed to query available "
        "provider packages\n\u2502 no available releases match the given constraints ~> 5.0\n"
    )
    lines = [
        _tool("Write", file_path="/work/main.tf", content="a\n"),
        _call("i", "Bash", command="terraform init 2>&1 | tail"), _result("i", err),
        _tool("Read", file_path="/work/main.tf"),
        _tool("Edit", file_path="/work/main.tf", old_string="a", new_string="b"),
    ]  # fmt: skip
    steps = _steps_of(tmp_path, lines)
    assert [s["kind"] for s in steps] == ["write", "error", "read", "write", "done"]
    assert steps[1]["caption"] == "terraform init falhou"
    assert steps[1]["summary"][0] == "versão do provedor indisponível"
    assert steps[2]["caption"] == "investiga o erro"
    assert steps[3]["caption"] == "corrige o Terraform"


def test_successful_init_still_emits_no_step(tmp_path):
    lines = [_call("i", "Bash", command="terraform init"), _result("i", "Terraform initialized")]
    assert [s["kind"] for s in _steps_of(tmp_path, lines)] == ["done"]


def test_malformed_output_gives_no_summary_and_does_not_crash(tmp_path):
    lines = [
        *_script("a", "whoami", "{not json"),
        *_script("b", "inventory", '{"counts": '),
        *_script("c", "verify", "[1, 2"),
        _bash("python3 /plugin/scripts/diff_baseline.py x"),  # sem resultado
    ]
    steps = _steps_of(tmp_path, lines)
    assert all("summary" not in s for s in steps[:-1])
    assert [s["command"] for s in steps[:-1]] == ["whoami", "inventory", "verify", "diff_baseline"]


def test_describe_state_summary_and_dump_masks_ids_in_results(tmp_path):
    db = json.dumps({"Status": "available", "Arn": f"arn:aws:rds::{ACCOUNT}:db"})
    lines = [
        _bash("terraform apply -auto-approve"),
        _call("d", "Bash", command="aws rds describe-db-instances --query x"), _result("d", db),
        *_script("w", "whoami", json.dumps({"account": ACCOUNT, "region": "us-east-1"})),
    ]  # fmt: skip
    out = tmp_path / "o.json"
    unit = _make(tmp_path, lines)
    assert main(["demo-timeline", str(unit), "-o", str(out)]) == 0
    text = out.read_text()
    assert "banco: available" in text and not re.search(r"\b\d{12}\b", text)


def test_truncated_diff_baseline_does_not_invent_a_count(tmp_path):
    cut = '  "added": [\n    {"id": "a"}\n  ],\n  "removed": [],\n  "errors": []\n}'
    lines = [_bash("terraform apply -auto-approve"), *_script("a", "diff_baseline", cut)]
    step = _steps_of(tmp_path, lines)[1]
    assert step["summary"] == ["recursos novos, nada removido"]

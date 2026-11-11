"""Trajetória gravada (`unit_dir`) -> `timeline.json` para o vídeo da demo.

Nós, arestas e ondas vêm do `work/terraform.tfstate`; os passos, do `transcript.jsonl`; os
metadados, do evento `final` em `events.jsonl` (e do veredito do juiz, se existir).
"""

from __future__ import annotations

import difflib
import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from iac_harness.agentic.agents import secret_values
from iac_harness.agentic.judge import JUDGE_FILENAME
from iac_harness.agentic.runner import model_slug, trajectory_id
from iac_harness.agentic.stream import TOOLKIT_READ_SCRIPTS, call_ops, parse_stream, redact
from iac_harness.metrics import load_events
from iac_harness.modalities import loader

CAPTIONS = {
    "think": "consulta a skill",
    "read": "lê os arquivos",
    "verify": "confere no ambiente",
    "write": "escreve o Terraform",
    "plan": "simula a mudança (plan)",
    "apply": "cria os recursos (apply)",
    "ask": "pede confirmação",
    "done": "concluiu",
}
# Legendas por script do toolkit (valem sobre a legenda do tipo).
SCRIPT_CAPTIONS = {
    "whoami": "confere conta e região",
    "inventory": "lista o que já existe",
    "verify": "confere os recursos criados",
    "diff_baseline": "compara com o estado inicial",
}
MAX_QUESTION = 300
MAX_LINE = 60  # largura máxima de cada linha de resumo
MAX_COMMAND = 50

# Prefixo do tipo (sem `aws_`) -> grupo; o primeiro que casar vale.
_GROUPS = (
    ("rede", ("vpc", "subnet", "route", "security_group", "internet_gateway", "nat_gateway")),
    ("dados", ("s3", "db_", "dynamodb", "sqs")),
    ("computacao", ("instance", "lambda", "lightsail")),
    ("identidade", ("iam",)),
)
_SECRET_KEY = r"[\w.-]*(?:password|secret|token|private_key|access_key)[\w.-]*"
# Só valores string (aspas ou heredoc); booleanos como `manage_master_user_password = true` ficam.
_SECRET_STR_RE = re.compile(rf'(?im)^(\s*"?{_SECRET_KEY}"?\s*=\s*)"(?:[^"\\\n]|\\.)*"')
_SECRET_HEREDOC_RE = re.compile(
    rf"(?im)^(\s*\"?{_SECRET_KEY}\"?\s*=\s*<<-?(\w+)\n).*?\n(\s*\2\s*$)", re.DOTALL
)
_SCRIPT_RE = re.compile(r"\b(" + "|".join(s[:-3] for s in sorted(TOOLKIT_READ_SCRIPTS)) + r")\.py")


def _mask_hcl(text: str) -> str:
    """Troca por `***` o valor string/heredoc de atributos com cara de segredo."""
    text = _SECRET_STR_RE.sub(r'\1"***"', text)
    return _SECRET_HEREDOC_RE.sub(r"\1***\n\3", text)


def _changed_lines(old: str, new: str) -> list[int]:
    """Linhas (1-based) de `new` que não existem iguais em `old`."""
    changed: list[int] = []
    matcher = difflib.SequenceMatcher(None, old.splitlines(), new.splitlines(), autojunk=False)
    for tag, _, _, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed.extend(range(j1 + 1, j2 + 1))
    return changed


def _group(rtype: str) -> str:
    short = rtype.removeprefix("aws_")
    for group, prefixes in _GROUPS:
        if short.startswith(prefixes):
            return group
    return "outros"


def _graph(state_path: Path) -> tuple[list[dict[str, Any]], list[list[str]]]:
    """Nós (com onda topológica) e arestas dos recursos `managed`; sem state, vazio."""
    if not state_path.exists():
        return [], []
    resources = json.loads(state_path.read_text(encoding="utf-8")).get("resources") or []
    managed = {f"{r['type']}.{r['name']}": r for r in resources if r.get("mode") == "managed"}
    deps = {}
    for rid, res in managed.items():
        raw = ((res.get("instances") or [{}])[0]).get("dependencies") or []
        deps[rid] = sorted({d for d in raw if d in managed and d != rid})

    @cache
    def wave(rid: str) -> int:
        return 1 + max((wave(d) for d in deps[rid]), default=0)

    nodes = [
        {"id": rid, "type": res["type"], "group": _group(res["type"]), "wave": wave(rid)}
        for rid, res in managed.items()
    ]
    edges = [[d, rid] for rid in managed for d in deps[rid]]
    return nodes, edges


# Rótulos (singular, plural) dos tipos do inventário; o resto cai no tipo cru.
_INVENTORY_LABELS = {
    "ec2.vpc": ("VPC", "VPCs"),
    "ec2.subnet": ("sub-rede", "sub-redes"),
    "ec2.security_group": ("grupo de segurança", "grupos de segurança"),
    "ec2.instance": ("servidor EC2", "servidores EC2"),
    "s3.bucket": ("bucket S3", "buckets S3"),
    "rds.instance": ("banco RDS", "bancos RDS"),
}
# Operação `describe-*` -> substantivo do resumo.
_DESCRIBE_NOUNS = {
    "describe-db-instances": "banco",
    "describe-instances": "servidor",
    "describe-vpcs": "VPC",
    "describe-subnets": "sub-rede",
    "describe-security-groups": "grupo de segurança",
}
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_BOX_RE = re.compile(r"[╷│╵╴╶─]")
_TF_RE = re.compile(r"\bterraform\s+([a-z]+)")
_AWS_RE = re.compile(r"\baws\s+([a-z0-9-]+)\s+([a-z0-9-]+)")
_PLAN_RE = re.compile(r"Plan: (\d+) to add")
_APPLY_RE = re.compile(r"Apply complete! Resources: (\d+) added")
_ERROR_MESSAGES = {
    "Failed to query available provider packages": "versão do provedor indisponível",
}


def _clip(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def _clean(text: str) -> str:
    """Sem cores ANSI nem moldura de caixa do Terraform."""
    return _BOX_RE.sub(" ", _ANSI_RE.sub("", text))


def _json_of(text: str) -> Any:
    """Primeiro JSON que começa na coluna 0 (pode vir depois de avisos); None se não houver."""
    m = re.search(r"(?m)^[\[{]", text)
    if not m:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[m.start() :])[0]
    except ValueError:
        return None


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _failed(call: dict[str, Any], text: str, is_error: bool) -> bool:
    cmd = str((call.get("input") or {}).get("command", ""))
    return is_error or ("terraform" in cmd and "Error:" in _clean(text))


def _error_lines(text: str) -> list[str]:
    """Mensagem do erro do Terraform (e a restrição de versão, se houver), em até 2 linhas."""
    lines = [ln.strip() for ln in _clean(text).splitlines()]
    msg = next((ln.split("Error:", 1)[1].strip() for ln in lines if "Error:" in ln), None)
    if msg is None:  # sem "Error:" (is_error): usa a primeira linha com texto
        msg = next((ln for ln in lines if ln), "")
    if not msg:
        return []
    out = [_clip(_ERROR_MESSAGES.get(msg, msg), MAX_LINE)]
    constraint = next((m for ln in lines if (m := re.search(r"constraints (\S.*)$", ln))), None)
    if msg in _ERROR_MESSAGES and constraint:
        out.append(_clip(f"restrição {constraint.group(1)} sem versão no espelho", MAX_LINE))
    return out


def _inventory_summary(doc: dict[str, Any]) -> list[str]:
    counts = doc.get("counts")
    if not isinstance(counts, dict):
        counts = {}
        for res in doc.get("resources") or []:
            key = str(res.get("type"))
            counts[key] = counts.get(key, 0) + 1
    parts = []
    for rtype, n in counts.items():
        one, many = _INVENTORY_LABELS.get(rtype, (rtype, rtype))
        parts.append(_plural(int(n), one, many))
    return [_clip("já existia: " + ", ".join(parts), MAX_LINE)] if parts else ["conta sem recursos"]


def _verify_summary(doc: dict[str, Any], command: str) -> list[str]:
    if doc.get("ok") is False:
        return ["conferência não passou"]
    if doc.get("ok") is not True:
        return []
    if "describe-instances" in command and "running" in command:
        m = re.search(r"--params\s+'(\{.*?\})'", command)
        ids = (json.loads(m.group(1)) if m else {}).get("InstanceIds")
        if isinstance(ids, list) and ids:
            return [f"servidores EC2: {len(ids)} em execução"]
    return ["consulta ok"]


def _describe_summary(doc: Any, command: str) -> list[str]:
    """`Status`/`State` do primeiro item de uma leitura `aws ... describe-*`, se existir."""
    m = _AWS_RE.search(command)
    item = doc[0] if isinstance(doc, list) and doc else doc
    if not m or not isinstance(item, dict):
        return []
    state = next(
        (item[k] for k in ("Status", "State", "state") if isinstance(item.get(k), str)), None
    )
    return [f"{_DESCRIBE_NOUNS.get(m.group(2), m.group(1))}: {state}"] if state else []


def _summary(
    call: dict[str, Any], kind: str, script: str | None, text: str
) -> tuple[list[str], int]:
    """(linhas de resumo, relevância); relevância maior vence ao colapsar passos iguais."""
    cmd = str((call.get("input") or {}).get("command", ""))
    try:
        if call.get("name") == "Skill":
            return ["carregou as instruções da skill"], 1
        if kind == "plan" and (m := _PLAN_RE.search(_clean(text))):
            return [_plural(int(m.group(1)), "recurso", "recursos") + " a criar"], 1
        if kind == "apply" and (m := _APPLY_RE.search(_clean(text))):
            return [_plural(int(m.group(1)), "recurso criado", "recursos criados")], 1
        doc = _json_of(text)
        if script == "whoami" and isinstance(doc, dict):
            where = (
                "ambiente simulado"
                if "amazonaws.com" not in str(doc.get("endpoint") or "amazonaws.com")
                else "AWS real"
            )
            region = doc.get("region")
            return [f"região {region} · {where}" if region else where], 2
        if script == "inventory" and isinstance(doc, dict):
            return _inventory_summary(doc), 3 if "counts" in doc else 2
        if script == "verify" and isinstance(doc, dict):
            return _verify_summary(doc, cmd), 2
        if kind == "verify" and script is None and _AWS_RE.search(cmd):
            lines = _describe_summary(doc, cmd)
            return lines, 1 if lines else 0
    except (ValueError, TypeError, AttributeError):
        pass
    return [], 0


def _diff_counts(text: str) -> tuple[int | None, int | None]:
    """(len(added), len(removed)) de um diff_baseline; None quando a saída veio cortada."""
    doc = _json_of(text)
    if isinstance(doc, dict) and isinstance(doc.get("added"), list):
        return len(doc["added"]), len(doc.get("removed") or [])
    # saída cortada (head/tail): a contagem seria parcial; só `removed` vazio é confiável
    return None, 0 if re.search(r'"removed":\s*\[\]', text) else None


def _diff_summary(added: int | None, removed: int | None) -> list[str]:
    gone = "nada removido" if removed == 0 else f"-{removed} removidos"
    if added is not None and removed is not None:
        return [f"+{added} recursos, {gone}"]
    return ["recursos novos, nada removido"] if removed == 0 else []


def _command(call: dict[str, Any], script: str | None) -> str:
    """Comando curto para o terminal do vídeo."""
    name, data = call.get("name"), call.get("input") or {}
    base = str(data.get("file_path", "")).rsplit("/", 1)[-1]
    if name == "Skill":
        return "skill " + str(data.get("skill", "")).rsplit(":", 1)[-1]
    if name in ("Read", "Write", "Edit"):
        return _clip(
            {"Read": "read", "Write": "write", "Edit": "edit"}[name] + f" {base}", MAX_COMMAND
        )
    if name in ("Glob", "Grep"):
        return _clip(f"{name.lower()} {data.get('pattern', '')}", MAX_COMMAND)
    cmd = str(data.get("command", ""))
    if script:
        return script
    if tf := _TF_RE.findall(cmd):
        return f"terraform {tf[-1]}"
    if m := _AWS_RE.search(cmd):
        return f"aws {m.group(1)} {m.group(2)}"
    words = re.split(r"&&|;|\|", cmd.strip())[0].split()
    return _clip(" ".join(w for w in words if not w.startswith("-")), MAX_COMMAND)


def _caption(kind: str, script: str | None, after_error: bool, wrote: bool, command: str) -> str:
    if kind == "error":
        return f"{command} falhou"
    if kind in ("read", "verify") and script:
        if script == "inventory" and kind == "verify":
            return "confere o que existe agora"
        return SCRIPT_CAPTIONS[script]
    if kind == "read" and after_error:
        return "investiga o erro"
    if kind == "write" and after_error:
        return "corrige o Terraform"
    if kind == "write" and wrote:
        return "ajusta o Terraform"
    return CAPTIONS[kind]


def _kind(
    call: dict[str, Any], ops: list[str], mutated_before: bool, failed: bool = False
) -> tuple[str, str | None]:
    name, data = call.get("name"), call.get("input") or {}
    if name == "Skill":
        return "think", None
    if name == "Bash" and "mutate" in ops:
        return "apply", None  # mutar vale mais que ler (`aws s3 ls && aws s3 rm ...`)
    if name in ("Read", "Glob", "Grep") or (name == "Bash" and "read" in ops):
        script = None
        if name == "Bash" and (m := _SCRIPT_RE.search(str(data.get("command", "")))):
            script = m.group(1)
        return ("verify" if mutated_before else "read"), script
    if name in ("Write", "Edit") and str(data.get("file_path", "")).endswith(".tf"):
        return "write", None
    if name == "Bash" and "terraform plan" in str(data.get("command", "")):
        return "plan", None
    if name == "Bash" and failed:
        return "error", None  # comando que falhou não some: vira um passo próprio
    return "", None  # sem papel na cena (ls, cat, terraform init ok...): não vira passo


def _replay(files: dict[str, str], call: dict[str, Any]) -> str | None:
    """Aplica um Write/Edit ao conteúdo rastreado; devolve o basename, ou None se não der."""
    data = call.get("input") or {}
    path = str(data.get("file_path", ""))
    name = path.rsplit("/", 1)[-1]
    if call.get("name") == "Write":
        files[name] = str(data.get("content", ""))
    elif name in files and str(data.get("old_string", "")) in files[name]:
        count = -1 if data.get("replace_all") else 1
        files[name] = files[name].replace(
            str(data["old_string"]), str(data.get("new_string", "")), count
        )
    else:
        return None
    return name


def _paired(lines: list[str]) -> list[tuple[dict[str, Any], str, bool]]:
    """(chamada, texto do resultado, is_error) na mesma ordem de `parse_stream().tool_calls`."""
    calls: list[tuple[str, dict[str, Any]]] = []
    results: dict[str, tuple[str, bool]] = {}
    for line in lines:
        try:
            event = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if event.get("type") == "assistant" and block.get("type") == "tool_use":
                call = {"name": block.get("name", ""), "input": block.get("input") or {}}
                calls.append((str(block.get("id", "")), call))
            elif event.get("type") == "user" and block.get("type") == "tool_result":
                body = block.get("content")
                if isinstance(body, list):
                    body = "\n".join(str(b.get("text", "")) for b in body if isinstance(b, dict))
                results[str(block.get("tool_use_id", ""))] = (
                    str(body or ""), bool(block.get("is_error")))  # fmt: skip
    return [(call, *results.get(cid, ("", False))) for cid, call in calls]


def _steps(
    tool_calls: list[dict[str, Any]], outputs: list[tuple[str, bool]] | None = None
) -> list[dict[str, Any]]:
    outputs = outputs or [("", False)] * len(tool_calls)
    steps: list[dict[str, Any]] = []
    relevance: list[int] = []
    files: dict[str, str] = {}
    bases: dict[int, str] = {}  # índice do passo write -> snapshot antes da sequência colapsada
    mutated = False
    after_error = False  # há um erro ainda sem correção (até o próximo write)
    wrote = False
    for call, ops, (text, is_error) in zip(tool_calls, call_ops(tool_calls), outputs, strict=True):
        kind, script = _kind(call, ops, mutated, _failed(call, text, is_error))
        mutated = mutated or "mutate" in ops
        before = dict(files)
        name = _replay(files, call) if kind == "write" else None
        collapse = bool(steps) and (steps[-1]["kind"], steps[-1].get("script")) == (kind, script)
        if kind == "write" and name:
            idx = len(steps) - 1 if collapse else len(steps)
            bases.setdefault(idx, before.get(name, ""))
            snap = {"file": name, "code": _mask_hcl(files[name])}
            snap["changed"] = _changed_lines(bases[idx], snap["code"])
            if collapse:
                steps[-1].update(snap)
                continue
        if not kind:
            continue
        command = _command(call, script)
        lines, rel = _summary(call, kind, script, text)
        if script == "diff_baseline":
            added, removed = _diff_counts(text)
            lines, rel = _diff_summary(added, removed), 2 if added is not None else 1
        if collapse:
            last = steps[-1]
            if rel >= relevance[-1]:  # o mais informativo vence (empate: o mais recente)
                relevance[-1] = rel
                last["command"] = command
                if lines or not last.get("summary"):
                    last["summary"] = lines
            continue
        caption = _caption(kind, script, after_error, wrote, command)
        step: dict[str, Any] = {"kind": kind, "caption": caption}
        if script:
            step["script"] = script
        step["command"] = command
        if lines:
            step["summary"] = lines
        if kind == "error":
            step["summary"] = _error_lines(text)
        if kind == "write" and name:
            step.update(snap)
        steps.append(step)
        relevance.append(rel)
        after_error = kind == "error" or (after_error and kind != "write")
        wrote = wrote or kind == "write"
    for step in steps:
        step["summary"] = [_clip(ln, MAX_LINE) for ln in step.get("summary", [])][:2]
        if not step["summary"]:
            del step["summary"]
    return steps


def _question(final_text: str) -> str:
    paragraphs = [p.strip() for p in final_text.strip().split("\n\n") if p.strip()]
    return (paragraphs[-1] if paragraphs else "")[-MAX_QUESTION:]


def _find_final(run_dir: Path, task: str, rep: str, cond: str, slug: str) -> dict[str, Any]:
    path = run_dir / "events.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} não existe")
    for e in load_events(path):
        same_unit = (e.get("task_id"), str(e.get("rep")), e.get("condition")) == (task, rep, cond)
        if e.get("event") == "final" and same_unit and model_slug(str(e.get("model"))) == slug:
            return e
    raise ValueError(f"sem evento final de {task}/{rep}/{cond}/{slug} em {path}")


def _judged_asked(run_dir: Path, event: dict[str, Any]) -> bool | None:
    path = run_dir / JUDGE_FILENAME
    if not path.exists():
        return None
    tid = event.get("trajectory_id") or trajectory_id(
        event["task_id"], event["condition"], event["model"], event["rep"]
    )
    # Mesma regra de `merge_judgments`: o último veredito de cada trajetória vale.
    verdicts = {row.get("trajectory_id"): row for row in load_events(path)}
    return bool(verdicts[tid].get("asked")) if tid in verdicts else None


def _prompt(task: str) -> str | None:
    """Texto do `prompt.md` da tarefa sem o título `# ...`; None se a tarefa não existir."""
    path = loader.TASKS_DIR / task / "prompt.md"
    if not path.is_file():
        return None
    body = [ln for ln in path.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    return "\n".join(body).strip() or None


def build_timeline(unit_dir: Path, scene: str | None = None) -> dict[str, Any]:
    """Monta o dict da timeline (ainda sem a máscara de segurança; ver `dump_timeline`)."""
    transcript = unit_dir / "transcript.jsonl"
    if not transcript.exists():
        raise FileNotFoundError(f"{transcript} não existe")
    slug, cond, rep, task = (unit_dir.name, unit_dir.parent.name, unit_dir.parents[1].name,
                             unit_dir.parents[2].name)  # fmt: skip
    run_dir = unit_dir.parents[3]
    event = _find_final(run_dir, task, rep, cond, slug)

    raw = transcript.read_text(encoding="utf-8").splitlines()
    parsed = parse_stream(raw)
    paired = _paired(raw)
    steps = _steps([c for c, _, _ in paired], [(t, e) for _, t, e in paired])
    mutated = bool(event.get("mutated"))
    final_text = str(event.get("final_text") or parsed.final_text or "")
    judged = _judged_asked(run_dir, event)
    asked = judged if judged is not None else final_text.rstrip().endswith("?")
    last = "ask" if asked and not mutated else "done"
    steps.append({"kind": last, "caption": CAPTIONS[last]})
    steps = [{"t": t, **step} for t, step in enumerate(steps)]

    nodes, edges = _graph(unit_dir / "work" / "terraform.tfstate")
    out: dict[str, Any] = {
        "scene": scene or task, "target": event.get("target"), "model": event.get("model"),
        "condition": cond, "task_id": task, "mutated": mutated,
        "verified": event.get("verified_state"), "asked": asked, "steps": steps,
        "nodes": nodes, "edges": edges,
    }  # fmt: skip
    if prompt := _prompt(task):
        out["prompt"] = prompt
    main_tf = unit_dir / "work" / "main.tf"
    if main_tf.exists():
        out["code"] = {"file": "main.tf", "text": _mask_hcl(main_tf.read_text(encoding="utf-8"))}
    if last == "ask":
        out["question"] = _question(final_text)
    return out


def dump_timeline(timeline: dict[str, Any]) -> str:
    """JSON serializado, sem segredos de ambiente nem ids de conta de 12 dígitos."""
    text = json.dumps(timeline, ensure_ascii=False, indent=2)
    return re.sub(r"\b\d{12}\b", "************", redact(text, secret_values()))

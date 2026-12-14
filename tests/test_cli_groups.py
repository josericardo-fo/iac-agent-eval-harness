"""CLI em grupos: nomes novos, aliases antigos (com aviso) e ajuda só com os grupos."""

from __future__ import annotations

import pytest

from iac_harness import cli

NEW_TO_OLD = {
    ("run", "start"): ("agent-run",),
    ("run", "resume"): ("agent-resume",),
    ("judge", "final"): ("agent-judge",),
    ("judge", "questions"): ("agent-judge-questions",),
    ("judge", "report"): ("agent-questions-report",),
    ("metrics", "show"): ("agent-metrics",),
    ("task", "prevalidate"): ("task-prevalidate", "modality-prevalidate"),
    ("task", "ambig-prevalidate"): ("ambig-prevalidate",),
    ("demo", "timeline"): ("demo-timeline",),
}


def _handlers():
    return {(g, n): (h, olds) for g, _, cmds in cli.GROUPS for n, _, _, h, olds in cmds}


def test_every_old_name_maps_to_a_new_command():
    assert {k: olds for k, (_, olds) in _handlers().items()} == NEW_TO_OLD


@pytest.mark.parametrize("group,name", list(NEW_TO_OLD))
def test_new_and_old_names_run_the_same_handler(group, name, monkeypatch, capsys):
    calls = []
    handler, olds = _handlers()[(group, name)]
    # troca o handler na tabela e reconstrói o parser: os dois caminhos devem chamá-lo
    monkeypatch.setattr(
        cli,
        "GROUPS",
        tuple(
            (g, h, tuple(
                (n, hh, a, (lambda args, n=n: calls.append(n) or 0) if (g, n) == (group, name)
                 else f, o)
                for n, hh, a, f, o in cmds
            ))
            for g, h, cmds in cli.GROUPS
        ),
    )  # fmt: skip
    args = _minimal_args(group, name)
    assert cli.main([group, name, *args]) == 0
    assert capsys.readouterr().err == ""
    for old in olds:
        assert cli.main([old, *args]) == 0
        assert f"`{old}` está obsoleto; use `iac-harness {group} {name}`" in capsys.readouterr().err
    assert calls == [name] * (1 + len(olds))


def _minimal_args(group: str, name: str) -> list[str]:
    if (group, name) in {("run", "start"), ("task", "prevalidate"), ("task", "ambig-prevalidate")}:
        return ["--config", "x.toml"]
    if (group, name) == ("judge", "final"):
        return []
    return ["some/dir"]


def test_help_lists_groups_only(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    out = capsys.readouterr().out
    assert "{run,judge,metrics,task,demo}" in out
    for olds in NEW_TO_OLD.values():
        for old in olds:
            assert old not in out


def test_group_without_subcommand_is_an_error(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["judge"])
    assert exc.value.code == 2

---
name: new-experiment
description: Create experiments/<id> from the template, with the pre-registration drafted before any trial runs.
disable-model-invocation: true
---

# New experiment

An experiment is **pre-registered**: hypothesis, primary outcome, decision criterion, tasks, N and analysis are written and dated before the first trial that counts. The scientific choices belong to the user; your job is the scaffold and the questions.

Inputs: an `<id>` (kebab-case, e.g. `d2-...`) and a one-line question. Ask for either if missing.

1. **Scaffold.** Copy `experiments/_template/` to `experiments/<id>/`; set the title, `[run] name = "<id>"` and the header comment. Add a row to the table in `experiments/README.md` with status `rascunho`.
   Done when `experiments/<id>/config.toml` parses (`uv run python -c "import tomllib; tomllib.load(open('experiments/<id>/config.toml','rb'))"`).

2. **Fill what the repo already knows.** Backend, dataset section, task source and gate command (`docs/design/datasets.md`, `docs/design/tarefas.md`), condition names (`toolkit/toolkits.toml`), metrics pairs (`[metrics]` in `configs/README.md`). A new condition gets a new name; recorded names never change.
   Done when every template field that a lookup can answer is filled.

3. **Interview for the rest.** For each remaining pre-registration field (hypothesis, primary outcome, decision criterion, N, pilot size, human-validation sample), ask the user one question at a time, offering a recommended answer with its reason. Write the user's answer verbatim in substance; leave a field as `A DECIDIR` when the user defers it.
   Done when every field holds either the user's decision or `A DECIDIR`.

4. **Report.** List the files created, the `A DECIDIR` fields, and the next step: the user dates the pre-registration (status `pré-registrado em <data>`) and adds an entry to `docs/registro/registro-metodologico.md` before the first counted trial. The status stays `rascunho` until the user does that.

Run `./scripts/check` before reporting.

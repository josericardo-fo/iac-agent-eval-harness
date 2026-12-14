# Índice dos runs (DuckDB)

`index_runs.py` lê todos os diretórios de `runs/` e grava um índice único em `runs/index.duckdb`
(fora do git, como os runs). O banco é refeito do zero a cada execução. Nada em `runs/` é
alterado; o tarball `homelab-runs-*.tar.gz` não é extraído. O duckdb não é dependência do
harness: entra só nesta execução.

```bash
uv run --with duckdb python analysis/index_runs.py
```

O script roda no ambiente do projeto e usa as definições do próprio harness, para os números
baterem com `agent-metrics` (e com o `modality-metrics`, removido; está na tag `v1.0.0`):

- agente: `merge_judgments` com o `judge.jsonl` (juiz principal) dá `success`, `success_final` e
  `asked`; trajetórias com falha do harness (`HARNESS_FAILURES`) ficam marcadas e fora da `v_rates`;
- modalidades: `success` do evento e `_first_attempt`; `asked` é o do evento (só no E2);
- pipeline legado A/B/C (removido, tag `v1.0.0`): sucesso = `final_status == "PASS"`.

Consulta rápida: `uv run --with duckdb python -c "import duckdb; print(duckdb.connect('runs/index.duckdb', read_only=True).sql('SELECT ...'))"`.

## Tabelas

Toda tabela de linhas tem uma coluna `raw` (JSON) com o registro original: os esquemas mudaram ao
longo do projeto.

| Tabela | Uma linha por | Colunas principais |
|---|---|---|
| `runs` | diretório de `runs/` | `run_id`, `started_at` (null nos nomes fixos), `name`, `kind` (`agentic`, `modality`, `prevalidation`, `legacy`, `other`), `has_run_config`, `reps`, `agent`, `image`, `models`, `conditions` (condições ou modalidades), `n_tasks`, `backend` (`floci`, `aws-emulator` ou `aws`), `prompt_version`, `git_commit`, `judge_model`, `user_sim_*`, `n_events`, `n_finals`, `n_attempts`, `n_discarded`, `judge_files`, `run_config` |
| `trajectories` | evento `final` (agente, modalidade ou legado) | `run_id`, `run_kind`, `trajectory_key` (`tarefa\|condição ou modalidade\|modelo\|rep`), `task_id`, `arm` (condição ou modalidade), `condition`, `modality`, `model`, `rep`, `category`, `expect`, `target`, `termination`, `harness_failure`, `success`, `success_final`, `first_attempt_success`, `check_pass(_final)`, `asked` (a usada nas métricas), `event_asked`, `judge_kind`, `judge_asked`, tokens, `cost_usd`, `duration_s`, `agent_duration_s` |
| `attempts` | evento `attempt` (modalidades e legado) | `run_id`, `run_kind`, `task_id`, `arm`, `model`, `rep`, `attempt`, `exec_ok`, `format_ok`, `termination`, tokens, `duration_s` |
| `replays` | evento `replay` (E1) | `run_id`, `src_run`, `task_id`, `modality`, `rep`, `skipped_reason`, `check_pass`, `check_pass_original`, `collateral_ok` |
| `judgments` | linha de cada `judge*.jsonl` | `run_id`, `judge_file`, `line_no`, `trajectory_id` e as partes (`task_id`, `condition`, `model`, `rep`), `kind`, `asked`, `total` (juiz das perguntas), `error`, `tiebreak`, `judge_model`, `judge_provider`, `judge_prompt_version` |
| `experiments` | (experimento, run), de `experiments.csv` | `experiment`, `question_short`, `config`, `run_prefix`, `reported_result`, `role`, `source` (`registro` ou `configs-readme`), `notes`, `run_id`, `run_exists`, `config_exists` (null sem config) |
| `v_rates` (view) | run × `arm` × modelo | `n`, `success_k/_n`, `success_final_k/_n`, `asked_k/_n`, `first_attempt_k/_n` (n conta só os valores não nulos; sem falhas do harness) |

`experiments.csv` é transcrito à mão da tabela "Experimentos" do `docs/registro/registro-metodologico.md`,
completada pelo `configs/README.md` (pilotos, gates, smokes). O prefixo casa com o nome exato do
diretório ou com o início dele.

Cuidados: `e3-aws-30-merged` repete trajetórias de `20261109T163420` e `20261118T131615`; não
some runs sem filtrar. Nos `judge*.jsonl` vale o último veredito de cada `trajectory_id` (como no
harness); a tabela `judgments` guarda todas as linhas.

## Consultas de exemplo

E19, `success_final` por condição (registro: `none` 1/9, v2 5/9, v3 3/9):

```sql
SELECT arm, success_final_k, success_final_n FROM v_rates
WHERE run_id LIKE '20261118T165154%' ORDER BY arm;
```

E2, perguntou nas ambíguas e nas claras (registro: 49/54 e 0/54; o 49 sai do reask):

```sql
SELECT run_id, expect, count(*) FILTER (WHERE asked) AS asked_k, count(asked) AS asked_n
FROM trajectories
WHERE run_id LIKE '20261030T131533%' OR run_id LIKE '20261030T144537%'
GROUP BY ALL ORDER BY run_id, expect;
```

E11, sucesso nas ambíguas somando os modelos (registro: `none` 8/12, v1 12/12, v2 11/12):

```sql
SELECT arm, count(*) FILTER (WHERE success) AS k, count(success) AS n
FROM trajectories
WHERE run_id LIKE '20261111T132723%' AND expect = 'ask' AND NOT harness_failure
GROUP BY arm ORDER BY arm;
```

Experimentos com run ou config citados que não existem:

```sql
SELECT experiment, run_prefix, config, run_exists, config_exists FROM experiments
WHERE NOT run_exists OR config_exists = false;
```

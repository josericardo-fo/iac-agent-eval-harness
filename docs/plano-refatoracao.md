# Plano de refatoração: framework × experimentos

Criado em 11/12/2026. Continua o `docs/plano-framework.md` (fases 0–4 feitas em 18–19/11) e
substitui as fases 5 e 6 dele. É um documento de trabalho: marque os itens feitos (`[x]`) e
registre as decisões na seção 7.

## 1. Objetivo

Separar o **framework** (código reutilizável, sem saber de nenhum experimento) dos
**experimentos** (config, sorteio, hipótese e resultado de cada E*n*) e do **dataset** (as tasks).
É o padrão do Inspect (`inspect_ai` × `inspect_evals`), do Harbor (datasets × agents ×
environments × jobs) e dos guias de código de pesquisa (Good Research Code, Cookiecutter Data
Science). A regra: o experimento importa o framework, e o framework nunca conhece o experimento.

Junto, três mudanças decididas em 11/12/2026:

- o pipeline single-shot (`modality-*`) é congelado: sai do `HEAD` e fica na tag `v1.0.0`;
- o Harbor entra no plano (fase 5);
- o texto do artigo fica fora do repo por enquanto.

## 2. Restrições (valem para todas as fases)

- **Valores gravados não mudam.** Nomes de condição (`none`, `own-rules*`, `own-tools`,
  `own-skill-only`, `aws-core`), ids de task, nomes de run, `prompt_version` (`e3-agent-v1`,
  `e3-judge-v2`, `e15-question-v1`) e campos dos eventos. Pode renomear a constante Python, não o
  valor. Os leitores (`agent-metrics`, `agent-questions-report`, `demo-timeline`) continuam lendo
  os runs antigos.
- **`check.py` congelados** (`registro-metodologico.md:316`).
- **Reprodução pela tag.** Os runs registrados se reproduzem em `v1.0.0`. Mover arquivo é
  permitido, mas cada movimento atualiza os caminhos citados nos docs no mesmo commit, ou deixa
  nota no registro.
- **Refatoração sem mudar comportamento.** Feature nova (fases 4–5) em commit separado.
- **Sem dependência nova sem justificativa.** AWS real só com confirmação.

## 3. Estrutura-alvo

```
src/iac_harness/   framework + CLI; não conhece nenhum experimento
tasks/             o dataset: uma pasta por task, AWS-BENCH-NOTICE.md, README (datasheet)
experiments/       uma pasta por experimento
  _template/       README (hipótese, desenho, pré-registro), config.toml
  e13-real-aws/    config.toml, selection.json, select.py, README (hipótese, runs, resultado)
  ...
configs/           só templates reutilizáveis (quickstart-floci, strata) e README de mapeamento
analysis/          index_runs.py, experiments.csv, notebooks e figuras
docs/              design/ (framework, componentes, tarefas, datasets), registro/ (registro,
                   protocolo, literatura, critérios), arquivo/ (planos e rascunhos encerrados)
toolkit/           fica aqui até a fase 6
runs/ data/        fora do git, como hoje
```

## 4. Como verificar

Toda fase:

1. Gate: `./scripts/check`.
2. Ouro: `scripts/golden.sh check` (local, depende de `runs/`). A fase 1 tira os casos
   `modality-metrics-*` e recaptura o snapshot; os casos `agent-*` e `demo-timeline` continuam
   byte a byte.
3. Grep de experimento no framework, que a fase 2 zera e as seguintes mantêm vazio:
   `grep -rnE '\b[eE](1[0-9]|[1-9])\b' src/iac_harness --include='*.py' --exclude-dir=tasks`
   (os valores gravados da seção 2 ficam numa lista de exceções documentada no próprio teste).

Quando tocar agente, backend ou toolchain: `uv run pytest -m "integration and not collateral"` e
um trial no Floci (`agent-run --config configs/quickstart-floci.toml`). Quando tocar checks,
execução ou tasks: também `-m collateral`.

## 5. Fases

### Fase 0: preparação para publicação (sem tocar código)

- [x] `CITATION.cff` citando a tag `v1.0.0`; `CHANGELOG.md` com `v1.0.0` e o que veio depois.
- [x] Alinhar versões: `pyproject.toml` (`0.1.0`), `toolkit/build.py` (`0.2.0`) e a tag
  (`v1.0.0`). Proposta: pacote em `1.1.0.dev0`; o plugin mantém versão própria (é outro produto).
- [x] `docs/iam/README.md`: qual política cada run usou (v1, v2, v2.1, v2.2).
- [x] `.claude/settings.local.json` no `.gitignore`.
- [ ] Snapshot do ouro: documentar como recriá-lo em outra máquina (hoje só existe em `runs/golden/`).

### Fase 1: congelar o pipeline single-shot

Remover do `HEAD`; a tag `v1.0.0` preserva (mesmo tratamento do pipeline de feedback em 18/11).
Confirmar cada órfão com `grep` antes de apagar; não apagar campos de `types.py` que estão
gravados nos eventos.

- [ ] **Sai:** `modality-run`, `modality-replay`, `modality-metrics` (CLI e `cli/modality.py`
  na parte deles), `modalities/runner.py`, `modalities/prompts.py`, `modalities/metrics.py`,
  `agents/` (backend Anthropic e prompts), `interfaces.py`, `datasets/iac_eval_v2.py` (a
  dificuldade já está em `configs/strata.toml`), tabelas `_modality_*`/`_free_table` de
  `cli/tables.py`, configs `modality-*`, `e2-*`, `e4-*` e os testes correspondentes
  (`test_modality_runner.py`, `test_dataset.py`, partes de `test_resume.py`).
- [ ] **Fica, porque o agente usa:** carga de task (`loader.py`), checks e snapshot
  (`checks.py`), execução de artefato (`execute.py`, aplica o `initial.tf`), `spec.py` e
  `prevalidate_pair` (`replay.py`), que é o gate de validação de task usado pelos E13, E16 e E19.
  O comando `modality-prevalidate` vira `task-prevalidate` (o nome antigo fica como alias).
  `ambig-prevalidate` fica.
- [ ] Helpers que o agente importa de `modalities/metrics.py` (`_block`, `_per_task`,
  `_task_majority`) vão para o núcleo `metrics.py`; `_first_attempt` vai para
  `analysis/index_runs.py`, que continua indexando os runs antigos.
- [ ] Remover órfãos que a remoção criar (`types.py`, `workspace.py`, `verifiers/terraform.py`,
  `feedback.py`): conferir com `uvx vulture src --min-confidence 60 --exclude '*/tasks/*'`.
- [ ] `configs/README.md`, `docs/framework.md`, README e mapa da CLI: marcar como "removido;
  está na tag `v1.0.0`".

### Fase 2: separar framework, dataset e experimentos

- [ ] `src/iac_harness/modalities/tasks/` → `tasks/` na raiz. `TASKS_DIR` passa a ser resolvido
  pela config (`[modality] tasks_dir`, já existe) com padrão `tasks/`; atualizar `pyproject.toml`
  (exclusão do ruff), `docs/tarefas.md`, `docs/datasets.md`, `docs/casos-reais.md`, README.
- [ ] Código restante de `modalities/` → `iac_harness/task/` (modelo, carga, checks, execução,
  validação). `agentic/` mantém o nome até a decisão 7.2.
- [ ] `experiments/eNN-*/`: cada experimento ganha uma pasta com `config.toml`, a seleção JSON,
  o script de sorteio (de `scripts/experiments/`) e um README curto (hipótese, desenho, runs,
  resultado, link para a seção do registro). Mapeamento antigo → novo no `configs/README.md` e
  nota no registro. As `selection*.json` saem de `src/`.
- [ ] Os quatro `select_*.py` passam a usar um helper comum de sorteio estratificado com semente
  (`iac_harness.selection` ou `experiments/_lib.py`), mantendo semente e saída idênticas (teste
  que compara com os JSON gravados).
- [ ] Tirar conhecimento de experimento do framework:
  `BASELINE_CONDITION`/`PARTIAL_PAIRS` (`agentic/metrics.py:34,381`) viram config
  (`[metrics] baseline`, `pairs`); rótulos `e13`/`E15` em `agentic/question_metrics.py`; caminhos
  relativos ao cwd (`agentic/strata.py:9`, `cli/common.py:30`) passam a vir da config ou de uma
  raiz explícita. O cabeçalho `# E15:` do relatório é saída do ouro: trocar e recapturar só
  esse caso, com nota.
- [ ] `scripts/analysis/` → `analysis/`.
- [ ] Docs em `docs/design/`, `docs/registro/`, `docs/arquivo/`, com `docs/README.md` (índice e
  status). Vão para `arquivo/`: `plano-framework.md`, `agenda-experimentos-toolkit.md`,
  `desenho-modalidades.md`, `pesquisa.md`, `auditoria-registro.md`, `ideia-demo-animada.md`,
  `plano-demo-animada.md`. O `protocolo.md` ganha aviso de que o MVP (186 tarefas × N=5) não rodou.
- [ ] `AGENTS.md`: atualizar "Where things live".
- [ ] Skill de projeto `new-experiment` (`.claude/skills/`): cria `experiments/eNN-*` a partir
  do `_template`, com hipótese e critério escritos antes de rodar.

### Fase 3: modularizar o que sobrou

- [ ] Métricas: com o single-shot fora, um módulo de estatística (`metrics.py`) e um do agente;
  resolver os dois `_tokens` com semânticas diferentes (`metrics.py:88`, `agentic/runner.py:158`).
- [ ] `cli/agent.py` (544 linhas): separar run/resume, judge, metrics.
- [ ] Testes por componente, não por experimento (as seções "E2", "E4" somem com a fase 1; o
  resto segue o módulo testado).
- [ ] Nomes (decisão 7.2): pacote, CLI em grupos (`run`, `judge`, `metrics`, `task prevalidate`)
  com os nomes antigos como alias por uma versão.

### Fase 4: segundo agente

- [ ] Codex CLI como `CodingAgent` (registro `AGENTS` em `agentic/agents.py`, já existe). Prova
  que o agente é plugável e abre a comparação entre agentes. Inclui imagem, parser do stream e
  variáveis secretas próprias.

### Fase 5: Harbor

Começa por um spike, porque as tasks dependem de um backend de nuvem (Floci ou AWS) ao lado do
agente, e o Harbor modela isso como ambiente multi-container.

- [ ] Spike: uma task (`mod-sqs-retention`) no formato Harbor (`task.toml`, `instruction.md`,
  `environment/` com Floci, `tests/test.sh` chamando o `check.py` e gravando
  `/logs/verifier/reward.txt`), rodada com `harbor run -a claude-code`. Registrar o que não cabe
  (usuário simulado, juízes, toolkit como condição, sweep da AWS real).
- [ ] Decisão 7.3 com base no spike: exportador `tasks/` → Harbor (o dataset roda em qualquer
  agente do Harbor) ou só adaptador de agente.
- [ ] Exportador ou adaptador escolhido, com teste.

### Fase 6: toolkit em repo próprio

- [ ] Novo repo com `plugins/iac-cloud`, `marketplace.json`, versão própria e espaço para as
  skills, conectores e agentes novos.
- [ ] No harness, as condições medidas (`own-rules*`, `own-tools`) ficam como snapshots
  congelados; o teste que exige o mesmo texto entre `iac-cloud` e `own-rules-v2` passa a comparar
  com o snapshot. O toolkit novo entra como condição nova, com nome novo.

## 6. Fora do escopo agora

- Texto do artigo (`paper/`): decidir depois.
- Hydra, MLflow, W&B: a pasta por run, o `run_config.json`, o índice DuckDB e o registro já
  cobrem configuração e rastreio.
- Skills `register-result` e `paper-figure`: depois da fase 2, quando a pasta de experimento
  existir.

## 7. Decisões

1. ~~Destino do single-shot~~ *11/12/2026: congelado (sai do `HEAD`, fica na tag `v1.0.0`).*
2. **Nomes**: pacote e CLI (`iac_harness`/`iac-harness`) e `agentic/`. Trava só a fase 3.
3. **Harbor**: exportador de tasks × adaptador de agente. Decidir depois do spike.
4. **Nome do repo do toolkit.** Trava só a fase 6.

| Data | Decisão | Motivo |
|---|---|---|
| 11/12/2026 | Separar framework, dataset (`tasks/`) e experimentos (`experiments/`) num repo só | padrão Inspect/Harbor; uma tag congela código, tasks e configs para o artigo |
| 11/12/2026 | Single-shot congelado; `prevalidate` fica como validação de task | a pesquisa seguiu pelo agente; o gate de task é usado pelo agente |
| 11/12/2026 | Harbor no plano, começando por spike | alcance e comparação entre agentes; risco do backend de nuvem ao lado |
| 11/12/2026 | Texto do artigo fora do repo por enquanto | ainda não começou |
| 12/12/2026 | Pacote em `1.1.0.dev0`, alinhado à tag; plugin fica em `0.2.0` (versão própria) | a tag `v1.0.0` já é pública e citada em 18 arquivos como referência de reprodução; voltar para `0.x` quebraria essas referências |

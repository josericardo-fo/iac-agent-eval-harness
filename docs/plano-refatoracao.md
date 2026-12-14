# Plano de refatoração: framework × experimentos

Criado em 11/12/2026, revisto em 12/12/2026 e atualizado a cada fase. Continua o `docs/arquivo/plano-framework.md` (fases 0–4
feitas em 18–19/11) e substitui as fases 5 e 6 dele. É um documento de trabalho: marque os itens
feitos (`[x]`) e registre as decisões na seção 7.

## 1. Objetivo

Separar o **framework** (código reutilizável, sem saber de nenhum experimento) dos
**experimentos** (config, sorteio, hipótese e resultado de cada um) e do **dataset** (as tasks).
É o padrão do Inspect (`inspect_ai` × `inspect_evals`), do Harbor (datasets × agents ×
environments × jobs) e dos guias de código de pesquisa (Good Research Code, Cookiecutter Data
Science). A regra: o experimento importa o framework, e o framework nunca conhece o experimento.

Mudanças decididas em 11/12/2026:

- o pipeline single-shot (`modality-*`) é congelado: sai do `HEAD` e fica na tag `v1.0.0`;
- o Harbor entra no plano;
- o texto do artigo fica fora do repo por enquanto.

Revisão de 12/12/2026 (ver `docs/registro/triagem-experimentos.md`, `docs/design/pesquisa-direcoes-2026-12.md`
e `docs/registro/cloudopsbench-aws-emulator.md`):

- **novo foco:** como melhorar agentes que operam nuvem, para leigos e para agentes autônomos,
  com tasks de terceiros. Primeiro experimento: D1, toolkit de hábitos no **CloudOpsBench**;
- **novo backend:** **AWS Emulator** (oficial, CC0), que roda 33 das 45 tasks contra 13 do
  Floci. O Floci fica para os runs antigos e como segunda opinião;
- **experimentos antigos não migram:** ficam no registro, na triagem e na tag `v1.0.0`. A pasta
  `experiments/` nasce com os experimentos novos;
- a integração do CloudOpsBench vem antes da reorganização, porque é ela que destrava a pesquisa.

## 2. Restrições (valem para todas as fases)

- **Valores gravados não mudam.** Nomes de condição (`none`, `own-rules*`, `own-tools`,
  `own-skill-only`, `aws-core`), ids de task, nomes de run, `prompt_version` (`e3-agent-v1`,
  `e3-judge-v2`, `e15-question-v1`) e campos dos eventos. Pode renomear a constante Python, não o
  valor. Os leitores (`agent-metrics`, `agent-questions-report`, `demo-timeline`) continuam lendo
  os runs antigos.
- **`check.py` congelados**, os nossos (`registro-metodologico.md:316`) e os de terceiros: as
  tasks do CloudOpsBench rodam sem alteração (é a regra do próprio benchmark).
- **Reprodução pela tag.** Os runs registrados se reproduzem em `v1.0.0`. Mover arquivo é
  permitido, mas cada movimento atualiza os caminhos citados nos docs no mesmo commit, ou deixa
  nota no registro.
- **Refatoração sem mudar comportamento.** Feature nova em commit separado.
- **Sem dependência nova sem justificativa.** AWS real só com confirmação. AWS Emulator sempre
  com telemetria desligada e porta só em `127.0.0.1`.
- **Pré-registro.** Experimento novo tem hipótese, desfecho e critério escritos antes do
  primeiro trial que conta.

## 3. Estrutura-alvo

```
src/iac_harness/   framework + CLI; não conhece nenhum experimento
tasks/             tasks próprias: uma pasta por task, AWS-BENCH-NOTICE.md, README (datasheet)
experiments/       uma pasta por experimento novo
  _template/       README (hipótese, desenho, pré-registro), config.toml
  d1-habitos-cloudopsbench/
configs/           templates reutilizáveis e as configs dos experimentos antigos (decisão de 14/12)
analysis/          index_runs.py, experiments.csv, notebooks e figuras
docs/              design/, registro/, arquivo/ (planos, experimentos e rascunhos encerrados)
toolkit/           fica aqui até a fase 8
runs/ data/        fora do git, como hoje (o clone do CloudOpsBench fica em data/, fixado por commit)
```

## 4. Como verificar

Toda fase:

1. Gate: `./scripts/check`.
2. Ouro: `scripts/golden.sh check` (local, depende de `runs/`). A fase 1 tira os casos
   `modality-metrics-*` e recaptura o snapshot; os casos `agent-*` e `demo-timeline` continuam
   byte a byte.
3. Grep de experimento no framework, que a fase 4 zera e as seguintes mantêm vazio:
   `grep -rnE '\b[eE](1[0-9]|[1-9])\b' src/iac_harness --include='*.py' --exclude-dir=tasks`
   (os valores gravados da seção 2 ficam numa lista de exceções documentada no próprio teste).

Quando tocar agente, backend ou toolchain: `uv run pytest -m "integration and not collateral"` e
um trial em cada backend (`configs/quickstart-floci.toml`, `configs/quickstart-aws-emulator.toml`
a partir da fase 2). Quando tocar checks, execução ou tasks: também `-m collateral`. Quando tocar
o backend AWS Emulator ou o formato CloudOpsBench: a cadeia sem agente
(`scripts/experiments/cloudopsbench_survey.py --backend aws-emulator`) continua em 33/45.

## 5. Fases

### Fase 0: preparação para publicação (sem tocar código)

- [x] `CITATION.cff` citando a tag `v1.0.0`; `CHANGELOG.md` com `v1.0.0` e o que veio depois.
- [x] Alinhar versões: pacote em `1.1.0.dev0`; o plugin mantém versão própria.
- [x] `docs/iam/README.md` com as políticas (o mapa run → política foi descartado: inferido só
  pela data e de pouco valor com a triagem).
- [x] `.claude/settings.local.json` no `.gitignore`.
- [x] Snapshot do ouro: documentar como recriá-lo em outra máquina (hoje só existe em `runs/golden/`).
  Feito na fase 6: receita no cabeçalho de `scripts/golden.sh` (com `GOLDEN_DIR` para conferir sem
  sobrescrever); recaptura no `HEAD` conferida byte a byte em 14/12/2026.

### Fase 1: congelar o pipeline single-shot

Remover do `HEAD`; a tag `v1.0.0` preserva (mesmo tratamento do pipeline de feedback em 18/11).
Confirmar cada órfão com `grep` antes de apagar; não apagar campos de `types.py` que estão
gravados nos eventos.

- [x] **Sai:** `modality-run`, `modality-replay`, `modality-metrics` (CLI e `cli/modality.py`
  na parte deles), `modalities/runner.py`, `modalities/prompts.py`, `modalities/metrics.py`,
  `agents/` (backend Anthropic e prompts), `interfaces.py`, `datasets/iac_eval_v2.py` (a
  dificuldade já está em `configs/strata.toml`), tabelas `_modality_*`/`_free_table` de
  `cli/tables.py`, configs `modality-*`, `e2-*`, `e4-*` e os testes correspondentes
  (`test_modality_runner.py`, `test_dataset.py`, partes de `test_resume.py`).
- [x] **Fica, porque o agente usa:** carga de task (`loader.py`), checks e snapshot
  (`checks.py`), execução de artefato (`execute.py`, aplica o `initial.tf`), `spec.py` e
  `prevalidate_pair` (`replay.py`), que é o gate de validação de task.
  O comando `modality-prevalidate` vira `task-prevalidate` (o nome antigo fica como alias).
  `ambig-prevalidate` fica.
- [x] Helpers que o agente importa de `modalities/metrics.py` (`_block`, `_per_task`,
  `_task_majority`) vão para o núcleo `metrics.py`; `_first_attempt` também (decisão de 13/12),
  e `analysis/index_runs.py` o importa de lá para indexar os runs antigos.
- [x] Remover órfãos que a remoção criar (`types.py`, `workspace.py`, `verifiers/terraform.py`,
  `feedback.py`): conferir com `uvx vulture src --min-confidence 60 --exclude '*/tasks/*'`.
  `workspace.py`, `verifiers/terraform.py` e `feedback.py` ficaram (o agente e o oráculo do
  Ambig-IaC os usam); de `types.py` saíram os registros do pipeline antigo na limpeza de 14/12.
  Saíram também `FREE` e `_allow_question` (forma livre). Fica `replay_pair`
  (`modalities/replay.py`): sem uso em `src/`, mas a matriz `-m collateral` o usa para validar
  os `collateral.py` das tarefas.
- [x] `configs/README.md`, `docs/design/framework.md`, README e mapa da CLI: marcar como "removido;
  está na tag `v1.0.0`".

### Fase 2: backend AWS Emulator (feature)

O levantamento sem agente já roda o emulador (`docs/registro/cloudopsbench-aws-emulator.md`); esta fase
leva isso para o harness, ao lado do Floci, pelo contrato `Backend`.

- [x] Imagem do emulador construída do RPM oficial com assinatura conferida (como em
  `data/cloudopsbench-survey/aws-emulator-build/`), versão fixada; Dockerfile em `docker/`.
- [x] Executor `aws-emulator`: alvo do agente, credenciais e CA geradas pelo emulador
  (`AWS_CA_BUNDLE` e `SSL_CERT_FILE`), reset por container novo por trial (o emulador não tem
  reset), procedência (versão e digest da imagem local) no `run_config.json`.
- [x] Container do AWS Emulator gerenciado pelo executor (não há serviço no compose): criado a
  cada reset na rede `iac-sandbox`, sem internet, telemetria desligada e sem porta no host.
- [x] `configs/quickstart-aws-emulator.toml` e um trial com uma task própria (`mod-sqs-retention`).
- [x] Teste de integração equivalente ao do Floci.

### Fase 3: tasks no formato CloudOpsBench (feature)

As tasks do CloudOpsBench usam o layout Harbor (`instruction.md`, `task.toml`,
`environment/lifecycle/setup.sh`, `tests/check.py` com `checkkit`, `solution/solve.sh`).

- [x] `TaskSource` novo (o registro já existe) que lê esse layout de um clone fixado por commit
  em `data/`, sem copiar as tasks para o repo.
- [x] Ciclo de vida: `setup.sh` com `TASK_STATE_DIR` privado antes do agente; `check.py`
  inalterado depois, no mesmo diretório; o agente não vê o estado do setup. Tudo dentro da
  toolchain (Linux, bash 5, Terraform da imagem), o que deve resolver a task do `readarray`.
- [x] `checkkit`: shim com a API documentada (`region`, `account_id`, `client`, `resource`,
  `seed`, `as_list`, `check`, `require`, `fail`, `ok`), com teste contra o `fake_checkkit.py`
  deles. Registrar que o `checkkit` real não é publicado.
- [x] Gate de task: a cadeia sem agente (setup → check reprova → solução → check passa) vira um
  subcomando (`task-prevalidate` ou equivalente), e o script do levantamento passa a chamá-lo.
  Desvio: o script do levantamento ficou inalterado, como registro; o gate o substitui
  (`docs/design/datasets.md`, seção CloudOpsBench).
- [x] Colateral: diff do inventário do emulador antes e depois, fora do escopo da task.
- [x] Smoke com o Claude Code em 2 ou 3 tasks no AWS Emulator
  (`runs/20261214T005237-cloudopsbench-smoke`: 3 tasks, Haiku, `none`; 0/3 no check, as três
  por cair na armadilha da task, sem falha do harness).

### Fase 4: separar framework, dataset e experimentos (reduzida)

Concluída em 14/12/2026. Verificado: gate (663), ouro (10 idênticos, com as ressalvas da tabela
de decisões), integração (9) e colateral (40), trial em cada backend
(`runs/20261214T140302-quickstart-floci`, `runs/20261214T140630-quickstart-aws-emulator`: estado
1/1 nas duas condições) e gate do CloudOpsBench nas 45 tasks (33 válidas; ver
`experiments/d1-habitos-cloudopsbench/README.md`).

- [x] `src/iac_harness/modalities/tasks/` → `tasks/` na raiz. `TASKS_DIR` passa a ser resolvido
  pela config (`[modality] tasks_dir`, já existe) com padrão `tasks/`; atualizar `pyproject.toml`
  (exclusão do ruff), `docs/design/tarefas.md`, `docs/design/datasets.md`, `docs/registro/casos-reais.md`, README.
  O padrão é `tasks/` relativo à raiz do repositório (como o `toolkit/` em
  `agentic/conditions.py`), não ao cwd.
- [x] Código restante de `modalities/` → `iac_harness/task/` (modelo, carga, checks, execução,
  validação). `agentic/` mantém o nome até a decisão 7.2. As `selection*.json` foram junto para
  `configs/` (só os scripts de sorteio as escrevem; nada em `src/` as lê).
- [x] `experiments/_template/` e `experiments/d1-habitos-cloudopsbench/`. Os experimentos
  antigos não ganham pasta: suas configs vão para `docs/arquivo/configs/` (ou ficam só na tag),
  com o mapeamento no `configs/README.md` e nota no registro.
  Feito: as configs antigas ficam em `configs/` (o registro cita esses caminhos; o mapa já está
  no `configs/README.md`). A D1 nasce como rascunho, com os campos científicos `A DECIDIR`.
- [x] Tirar conhecimento de experimento do framework:
  `BASELINE_CONDITION`/`PARTIAL_PAIRS` (`agentic/metrics.py:34,381`) viram config
  (`[metrics] baseline`, `pairs`); rótulos `e13`/`E15` em `agentic/question_metrics.py`; caminhos
  relativos ao cwd (`agentic/strata.py:9`, `cli/common.py:30`) passam a vir da config ou de uma
  raiz explícita. O cabeçalho `# E15:` do relatório é saída do ouro: trocar e recapturar só
  esse caso, com nota.
  Feito: `[metrics] baseline` e `pairs` lidos do `run_config.json` ou de `--metrics-config`
  (a `e16-ambig-iac.toml` ganhou os pares, e o caso de ouro do E16 passa a usá-la); raiz em
  `iac_harness/paths.py` (`tasks/`, `toolkit/`, `configs/strata.toml`, `data/`); cabeçalho
  recapturado nos dois casos `questions-report*` (nota em `runs/golden/NOTES`); o grep vira o
  teste `tests/test_framework_boundary.py`, com os `prompt_version` como exceção.
- [x] `scripts/analysis/` → `analysis/`.
- [x] Docs em `docs/design/`, `docs/registro/`, `docs/arquivo/`, com `docs/README.md` (índice e
  status). Vão para `arquivo/`: `plano-framework.md`, `agenda-experimentos-toolkit.md`,
  `desenho-modalidades.md`, `pesquisa.md`, `auditoria-registro.md`, `ideia-demo-animada.md`,
  `plano-demo-animada.md`. O `protocolo.md` ganha aviso de que o MVP (186 tarefas × N=5) não rodou.
  Feito: os docs de `registro/` e `arquivo/` só mudaram de pasta (texto datado; links
  relativos corrigidos); o `docs/README.md` traz o mapa dos caminhos antigos.
- [x] `AGENTS.md`: atualizar "Where things live".
- [x] Skill de projeto `new-experiment` (`.claude/skills/`): cria `experiments/<id>` a partir
  do `_template`, com hipótese e critério escritos antes de rodar.

### Fase 5: experimento D1

- [ ] Pré-registro em `experiments/d1-habitos-cloudopsbench/README.md`: hipótese, condições
  (`none` × toolkit de hábitos), desfechos (reward do benchmark, colateral, ações irreversíveis,
  custo), tasks (as que passam no gate da fase 3), N (proposta: 5), análise.
- [ ] Toolkit de hábitos como condição nova, com nome novo (não altera `own-rules*`).
- [ ] Piloto pequeno, fora da contagem; depois o run completo.
- [ ] Leitura humana de uma amostra (30 a 50 trajetórias) para validar os juízes e a
  classificação de ações irreversíveis.
- [ ] Resultado no README do experimento e entrada no registro.

### Fase 6: modularizar o que sobrou

- [x] Métricas: com o single-shot fora, um módulo de estatística (`metrics.py`) e um do agente;
  resolver os dois `_tokens` com semânticas diferentes (`metrics.py:88`, `agentic/runner.py:158`).
  Feito: estatística pura em `iac_harness/stats.py` (Wilson, McNemar, Holm, bootstrap, kappas);
  `metrics.py` com leitura e agregação, reexportando; `_repair_tokens` e `_usage_tokens`.
- [x] `cli/agent.py` (544 linhas): separar run/resume, judge, metrics.
  Feito: `cli/agent_build.py` (montagem a partir da config), `cli/agent_run.py`,
  `cli/agent_judge.py`; `cli/agent.py` fica com `agent-metrics` e reexporta.
- [x] Testes por componente, não por experimento.
  Conferido: os arquivos já são por componente; as menções a E-ids testam configs registradas.
  `test_modalities.py` mantém o nome (10 `meta.toml` de tasks o citam).
- [x] Nomes (decisão 7.2): pacote, CLI em grupos (`run`, `judge`, `metrics`, `task prevalidate`)
  com os nomes antigos como alias por uma versão.
  Feito: grupos `run`, `judge`, `metrics`, `task`, `demo`; aliases ocultos com aviso (argparse
  3.12 não tem `deprecated=`); pacote e executável mantêm o nome (`iac_harness`, `iac-harness`).

### Fase 7: Harbor e segundo agente

O CloudOpsBench já é distribuído no formato Harbor, então o caminho natural é rodar as mesmas
tasks também pelo Harbor e comparar agentes.

- [ ] Spike: uma task do CloudOpsBench com `harbor run -a claude-code` e o AWS Emulator como
  serviço; comparar o reward com o do harness na mesma task.
- [ ] Decisão 7.3 com base no spike.
- [ ] Codex CLI como `CodingAgent` (registro `AGENTS` em `agentic/agents.py`, já existe), ou
  pelo Harbor, conforme a decisão 7.3.

### Fase 8: toolkit em repo próprio

- [ ] Novo repo com `plugins/iac-cloud`, `marketplace.json`, versão própria e espaço para as
  skills, conectores e agentes novos (inclusive o toolkit de hábitos da D1).
- [ ] No harness, as condições medidas (`own-rules*`, `own-tools`) ficam como snapshots
  congelados; o teste que exige o mesmo texto entre `iac-cloud` e `own-rules-v2` passa a comparar
  com o snapshot.

## 6. Fora do escopo agora

- Texto do artigo (`paper/`): decidir depois.
- Vera (comercial, licença presa à máquina): só se o AWS Emulator travar a D1.
- Refazer experimentos antigos: decidir caso a caso depois da D1 (a triagem sugere só o E10).
- Hydra, MLflow, W&B: a pasta por run, o `run_config.json`, o índice DuckDB e o registro já
  cobrem configuração e rastreio.
- Skills `register-result` e `paper-figure`: depois da fase 4.

## 7. Decisões

1. ~~Destino do single-shot~~ *11/12/2026: congelado (sai do `HEAD`, fica na tag `v1.0.0`).*
2. ~~**Nomes**~~ *14/12/2026: CLI em grupos com aliases; pacote, executável e `agentic/`
   mantêm o nome.*
3. **Harbor**: rodar as tasks pelo harness, pelo Harbor ou pelos dois. Decidir depois do spike
   da fase 7.
4. **Nome do repo do toolkit.** Trava só a fase 8.

| Data | Decisão | Motivo |
|---|---|---|
| 11/12/2026 | Separar framework, dataset (`tasks/`) e experimentos (`experiments/`) num repo só | padrão Inspect/Harbor; uma tag congela código, tasks e configs para o artigo |
| 11/12/2026 | Single-shot congelado; `prevalidate` fica como validação de task | a pesquisa seguiu pelo agente; o gate de task é usado pelo agente |
| 11/12/2026 | Harbor no plano, começando por spike | alcance e comparação entre agentes; risco do backend de nuvem ao lado |
| 11/12/2026 | Texto do artigo fora do repo por enquanto | ainda não começou |
| 12/12/2026 | Pacote em `1.1.0.dev0`, alinhado à tag; plugin fica em `0.2.0` (versão própria) | a tag `v1.0.0` já é pública e citada em 18 arquivos como referência de reprodução; voltar para `0.x` quebraria essas referências |
| 12/12/2026 | Novo foco: agentes de nuvem para leigos e autônomos, com tasks de terceiros; D1 no CloudOpsBench | triagem mostrou que a maior fraqueza eram tasks e checks próprios; CloudOpsBench é Apache-2.0 e nota pelo estado |
| 12/12/2026 | Leitura humana de amostra nos experimentos novos | toda validação de juiz até aqui foi por modelo |
| 12/12/2026 | AWS Emulator como backend principal; Floci como segunda opinião; Vera fora | 33/45 contra 13/45 no levantamento sem agente; oficial, CC0, sem licença paga, roda sem internet |
| 12/12/2026 | Experimentos antigos não migram para `experiments/`; integração do CloudOpsBench antes da reorganização | evita organizar o que pode ser descartado; a integração destrava a pesquisa |
| 13/12/2026 | Fase 1: `_first_attempt` foi para o núcleo `metrics.py` (com `_block`), não para `index_runs.py`; o script importa de lá | o `_block` que o agente usa chama `_first_attempt`; copiar a função duplicaria a definição de 1ª tentativa |
| 13/12/2026 | Fase 2: o executor cria o container do AWS Emulator a cada reset (sem serviço no compose); endpoint pelo IP do container, sem porta no host | o emulador não tem reset; o certificado dele só cobre localhost e o IP de bind, então `https://aws-emulator` não passaria na verificação TLS |
| 14/12/2026 | Fase 4: pares das notas parciais saem do código para `[metrics] pairs`, com padrão "cada condição × baseline"; runs do Ambig-IaC usam `--metrics-config configs/e16-ambig-iac.toml` | manter o padrão antigo deixaria conhecimento do E16 no framework; só o bloco `partial_scores` desses runs muda sem a opção (nota no registro) |
| 14/12/2026 | Fase 4: docs de `registro/` e `arquivo/` só mudam de pasta; caminhos antigos explicados no `docs/README.md` | texto datado não se reescreve; só links relativos foram corrigidos |
| 14/12/2026 | Fase 4: configs dos experimentos antigos ficam em `configs/` | o registro cita esses caminhos; o mapa já está no `configs/README.md` |

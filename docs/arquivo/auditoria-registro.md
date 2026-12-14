# Auditoria do registro metodológico contra os runs

Feita em 26/11/2026 sobre `docs/registro-metodologico.md` (978 linhas, HEAD `a915431`). Objetivo:
conferir cada número e cada referência antes do TCC. Nada foi alterado no registro, nos runs nem
no índice; esta é só a lista do que conferiu, do que diverge e do que não dá para conferir.

## Como foi recalculado

- Índice `runs/index.duckdb` (`scripts/analysis/index_runs.py`), consultado só em leitura.
- Métricas do próprio harness, sem reimplementar estatística: `iac-harness agent-metrics`
  (inclusive `--judge-file judge-luna.jsonl` e `judge-desempate.jsonl`), `modality-metrics`
  (com `--exclude-tasks` e `--baseline`), `agent-judge --agreement` (amostras `judge_sample_opus.csv`),
  `agent-questions-report` sem `--compare` (o `--compare` grava arquivo no run), e as funções
  `judge_pair_agreement`, `compare_runs`, `merge_judgments`, `question_agreement`,
  `paired_bootstrap` e `mcnemar_exact` chamadas direto quando a CLI não cobre o recorte
  (E10 técnica × leiga, E12 pareado com o E6, sensibilidade do E13, Floci × real).
- Saídas intermediárias em `/tmp/audit/` (fora do repo).

## 1. Resumo

| Status | Afirmações |
|---|---|
| confere | 116 |
| diverge (inclui 1 omissão) | 16 |
| não verificável | 8 |
| referência quebrada | 2 |
| **Total de linhas na tabela da seção 2** | **142** |

Cada linha da tabela agrupa os números de uma frase ou de uma tabela do registro (ex.: a tabela
do E3 real inteira é uma linha). A seção 3 lista à parte 19 referências quebradas ou
desatualizadas, no registro e nos outros documentos.

As divergências que mudam a leitura (e não só a redação):

1. **E2, os "5 chutes" (l. 364-370) e a manchete "chutes em remoção e em premissa falsa" (l. 38).**
   O 49/54 vem do reask; nele os 5 que não perguntaram são todos `amb-del-s3` (3 Terraform, 2 CLI),
   ou seja, só remoção. Os chutes em `amb-s3-versioning` (premissa falsa) e no boto3 só existem no
   run original, e são justamente as trajetórias que perguntaram na 1ª tentativa com o
   `question.md` que o parser não lia: no reask elas viram `ASKED`. A lista mistura os dois runs.
2. **E9 (l. 116):** as 2 células do Haiku sem a mensagem de bloqueio são `none` (para em
   `iam:CreateRole`) e `aws-core` (CloudFormation com `AccessDenied`), não `none` e `own-tools`
   (`own-tools` tem a mensagem `Blocked`).
3. **E18 (l. 887-889):** diz que na ambig-034 a v2/v3 não perguntam e que na 008/009 a v2/v3 não
   perguntam; os dados do E16 mostram pergunta da v2 e da v3 nas quatro tarefas (008, 009, 034, 071),
   como o próprio §3 do E16 diz na l. 830.
4. **E15 na tabela de experimentos (l. 47):** "+0,6 a +0,9 de 10, nos dois juízes" só vale para
   `own-rules` e `own-tools`; `own-skill-only` dá +0,25 no Luna e a v2 dá +0,17 no Sonnet (IC
   cruzando zero).
5. **E3 real com 30 tarefas (l. 621, 626-628):** os kappas 0,60 e 0,77 não são "das duas tarefas",
   são `kind` e `asked` do complemento inteiro (por tarefa: `kind` 0,39 na task-130 e 0,71 no
   Lambda). E a concordância Floci × real com 30 tarefas é calculável com
   `agent-metrics runs/<skillfix> --compare runs/e3-aws-30-merged`: 174/180 (a task-130 cai de 10
   para 1 discordância).
6. **Omissão no E19:** a concordância Sonnet × Luna no `asked` do E19 é 19/27 (κ 0,38; `kind`
   15/27, κ 0,35), bem abaixo de todos os outros runs, e não aparece no registro nem no resumo do
   E14 (l. 46).

As outras divergências são de rótulo ou de faixa (tokens "somados" que são médias, F1 0,29 que é
0,28, faixas do E10 e do E16); estão na tabela.

## 2. Tabela das afirmações

Legenda das fontes: `am(<run>)` = `agent-metrics <run> --format json`; `mm(<run>)` =
`modality-metrics`; `idx` = consulta ao `runs/index.duckdb`. Runs abreviados pelo carimbo.

### Tabela "Experimentos" (l. 34-51)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| Modalidades | runs `20261020T184924`, `20261027T150905`, `20261028T*`, `20261029T003159`; "nenhuma forma domina" (l. 36) | runs existem; nenhuma comparação de sucesso com Holm < 1 | mm dos 5 runs | confere | n/a |
| E1 | nenhum colateral em 180 trajetórias (l. 37) | 180/180 `collateral_ok`, 0 puladas | idx `replays` | confere | n/a |
| E2 | run `20261030T131533`; 49/54 ambíguas (l. 38) | esse run dá 39/54; 49/54 é do reask `20261030T144537` | idx `trajectories` | diverge | citar os dois runs: "`20261030T131533` (reclassificado por `20261030T144537`)" |
| E2 | "os chutes são em remoção e em premissa falsa" (l. 38) | no reask os 5 chutes são todos `amb-del-s3` (remoção) | idx | diverge | "os 5 chutes são todos em remoção (`amb-del-s3`)" |
| E4 | escolhe pelo tipo de caso (l. 39) | TF 31/36 criar, 24/24 modificar, CLI 6/6 consultar | mm(`20261030T153918 --baseline`) | confere | n/a |
| E3 Floci | 18/18 com a skill × 10-12/18 sem; não ganha no total (l. 40) | 18/18; `none`/`aws-core` 10-12/18; Holm 1 | idx, am | confere | n/a |
| E3 real | complemento de 18/11 sem run id (l. 41) | run `20261118T131615-e3-agent-aws-30` | `runs/` | referência quebrada | pôr o id na célula |
| E11 | `none` 8/12 × v1 12/12 × v2 11/12 (l. 42) | igual | idx (`expect='ask'`) | confere | n/a |
| E12 | v2 52/58 × v1 47/58 (l. 43) | igual | am E12 + am E6 | confere | n/a |
| E10 | técnica 30 e 29 × leiga 27 e 27 (l. 44) | igual | função `paired_bootstrap` sobre `merge_judgments` | confere | n/a |
| E13 | 2/27 × 11/27, 12/27 depois; 4 das 6 `act` em 6/6 (l. 45) | igual | am E13 | confere | n/a |
| E14 | 1790/1806 (κ 0,81-1,00); E13 47/54 (κ 0,67) (l. 46) | igual | `judge_pair_agreement` nos 9 runs | confere | acrescentar complemento (19/20, κ 0,77) e E19 (19/27, κ 0,38) |
| E15 | total +0,6 a +0,9, nos dois juízes (l. 47) | `own-rules` +0,76/+0,61, `own-tools` +0,93/+0,85, `own-skill-only` +0,77/+0,25, v2 +0,17/+0,69 | `agent-questions-report` | diverge | "+0,6 a +0,9 com `own-rules` e `own-tools` nos dois juízes; nas outras condições o ganho depende do juiz" |
| E16 | teto 35/50; 9, 8, 9 de 50; 4/50 perguntaram (l. 48) | igual | am E16 e teto | confere | n/a |
| E17 | config `e17-lay-detail.toml` (l. 49) | não existe (o registro admite) | `configs/` | referência quebrada | já declarado; manter |
| E19 | 1/9 × 5/9 × 3/9 (l. 51) | igual | am E19 | confere | n/a |

### Modalidades (l. 155-268)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| Mod. | A1: `query-sg-ssh-open` TF 3/3 na real, 1/3 no Floci (l. 162) | 3/3 e 1/3 | idx | confere | n/a |
| Mod. | A2: 36/36 × 29 × 28; 12 das 15 falhas são task-115/230; sem elas 30/29/28 (l. 164-167) | igual | mm Haiku, com e sem exclusão | confere | n/a |
| Mod. | Haiku Floci: criar, consultar, total; único IC sem zero criar TF×boto3 −0,22 [−0,44; −0,03] (l. 184) | igual | mm(`20261027T150905`) | confere | n/a |
| Mod. | sem task-115/230: 66, 68, 67 de 69; 0 discordantes em criar (l. 185) | igual | mm `--exclude-tasks task-115 task-230` | confere | n/a |
| Mod. | sem `query-sg-ssh-open`: consultar 3/3 nas 3 (l. 186) | igual | mm `--exclude-tasks` | confere | n/a |
| Mod. | Sonnet 36/36, 36/36, 33/36; 75, 75, 72 (l. 187) | igual | mm(`20261020T184924`) | confere | n/a |
| Mod. | Haiku real N=1: 7/8, 6/8, 5/8; 9, 8, 8 de 12 (l. 188) | igual | mm(`20261028T133701`) | confere | n/a |
| Mod. | Floci × real, 18 tarefas, tabela por categoria e 51/51/49 (l. 202-206) | igual | mm Haiku com 7 tarefas excluídas × mm(`20261028T180350`) | confere | n/a |
| Mod. | real TF×boto3 IC [−0,20; +0,11] (l. 208) | igual | mm | confere | n/a |
| Mod. | 5 combinações mudam, lista e task-230 3/3 TF (l. 209-216) | as mesmas 5 | idx | confere | n/a |
| Mod. | R1: 19/17/19 de 24, 6/7/8 de 12, 25/24/27 de 36 (l. 225-228) | igual | mm(`20261029T003159`) | confere | n/a |
| Mod. | R1: Holm 1; instáveis 1/3, 1/4, 1/6 (l. 230-232) | igual | mm | confere | n/a |
| Mod. | R1: falhas por origem e `local-exec` em 6 (l. 234-241) | igual | idx, mm | confere | n/a |
| Mod. | pass^3 e pass@3, 4 runs (l. 248-253) | igual | idx | confere | n/a |
| Mod. | Haiku Floci: tarefas que tiram cada forma do 100% (l. 255-258) | igual | idx | confere | n/a |
| Mod. | H1: CLI 1,2× a 2,0× o TF; ICs por categoria (l. 265) | 1,21× a 1,97×; ICs como descritos | mm `total_tokens` | confere | a frase "continua sem task-115/230 e `query-sg-ssh-open`" não foi reconferida |
| Mod. | H3: recuperadas 0/4/6, 7/10/6, 6/3/6, 5/5/8 (l. 266) | igual | mm (1ª tentativa × final) | confere | são trajetórias, não tarefas: trocar "Tarefas recuperadas" por "Trajetórias recuperadas" |
| Mod. | falha silenciosa, todos os runs, 20 de 32 (l. 267) | igual | idx `attempts` (última tentativa com `exec_ok`) | confere | n/a |
| Mod. | auditoria dos 37 checks: 3 sim, 3 parcial, 31 não (l. 272-299) | a tabela soma 3/3/31 = 37 | contagem da própria tabela | confere | a classificação de cada check não foi refeita |

### E1, E2, E4 (l. 320-413)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E1 | 24/24 e 6/6 nas 3 formas; 90/90 `check_pass` igual; nenhuma pulada (l. 330-334) | igual nos 2 replays | mm dos replays, idx `replays` | confere | n/a |
| E1 | o `check.py` aprovou as 10 sabotagens na 1ª validação (l. 326) | sem artefato | n/a | não verificável | citar commit ou log do teste |
| E2 | 108 trajetórias, ~US$ 0,12 (l. 340-341) | 108; US$ 0,120 | mm(`20261030T131533`) | confere | n/a |
| E2 | tabela: 15/16/18 de 18; claras 18/16/15; sem `clr-del-s3` 15/15; 0/18 a mais (l. 357-359) | igual no reask | idx `20261030T144537` | confere | dizer na legenda que é o reask |
| E2 | 49/54, sempre na 1ª tentativa; 0/54 nas claras (l. 361-362) | igual (todas `ASKED` com `attempts = 1`) | idx | confere | n/a |
| E2 | `clr-del-s3`: CLI e boto3 falham 5 de 6 (l. 351) | 5/6 | idx | confere | n/a |
| E2 | os 5 chutes: TF em `amb-del-s3` ×3 e `amb-s3-versioning` 2/3; boto3 em `amb-dynamodb-pitr` e `amb-sg-https`; CLI 2 em `amb-del-s3`; "todos silenciosos: execução ok" (l. 364-370) | reask: só TF `amb-del-s3` ×3 (`EXEC_OK`) e CLI `amb-del-s3` ×2 (`BUDGET_EXHAUSTED`). Os itens de `amb-s3-versioning` e do boto3 são `ASKED` no reask | idx, os dois runs | diverge | reescrever com os 5 do reask; tirar "premissa falsa"; os CLI não são "execução ok" |
| E4 | 75 trajetórias, ~US$ 0,09 (l. 380-381) | 75; US$ 0,090 | mm | confere | n/a |
| E4 | tabela inteira (escolhas, mais barata, razões e ICs) (l. 385-391) | igual | mm `--baseline` | confere | n/a |
| E4 | 31/36, 24/24, 6/6; R11 61/66; 0/75 trocas; % por tarefa; 72/75; 24 de 25; 18 de 23 (l. 393-403) | igual | mm `--baseline` (`tasks`) | confere | n/a |

### E3 Floci (l. 415-514)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E3 | piloto 06/11: 15/15; skill 6/6 e 0/3; `aws-core` 0/3; `verify.py` 2/3 (l. 422-425) | igual | idx (`tool_counts`, `verify_calls`) | confere | n/a |
| E3 | piloto 06/11: no `amb-del-s3` as 5 condições perguntaram sem apagar (l. 425) | as 5 mensagens finais perguntam e `mutated = false` | leitura do `final_text` (o run não tem `judge.jsonl`) | confere | dizer que é leitura à mão (sem juiz) |
| E3 | piloto: "tokens somados" 100k, 123k, 130k, 144k, 146k (l. 426) | somas 299k, 370k, 391k, 432k, 439k; os valores citados são a média por trajetória | idx | diverge | "tokens por trajetória (média)" |
| E3 | 1050/1050 `DONE`, sem falha do harness (l. 438) | igual | am | confere | n/a |
| E3 | tabela: perguntou/sucesso nas ambíguas, claras, perguntou nas claras, skill (l. 444-453) | igual | idx (`expect='ask'`), am (estrato `clear`), `tool_counts.Skill` | confere | n/a |
| E3 | coluna "Tokens (soma)" (l. 442) | os valores são `mean_total` por trajetória | am | diverge | "Tokens (média por trajetória)" |
| E3 | colateral 30/30 (l. 456) | igual | am | confere | n/a |
| E3 | McNemar p ≥ 0,69, Holm 1 (l. 458) | p = 0,6875 a 1; Holm 1 | am `vs_none` | confere | n/a |
| E3 | 18/18; Sonnet 99/105; Haiku 30/105; `aws-core` +39-40% de tokens (l. 460-463) | igual (+40% e +39%) | idx, am | confere | n/a |
| E3 | task-118 0/9 com skill, 3/3 sem; task-373 só Haiku (l. 465-470) | igual | idx | confere | n/a |
| E3 | "+19-33% de tokens" do toolkit (l. 472) | `own-rules` +21%/+19%, `own-tools` +33%/+24%; `own-skill-only` +8%/+9% | am | diverge | "+19-33% com a regra no system prompt; +8-9% só com a skill" |
| E3 | fix118: 0/18 → 18/18 (l. 479) | 18/18, 0 perguntas | am dos 2 runs | confere | n/a |
| E3 | skillfix: 210/210, 13 refeitas, totais por condição, ambíguas e claras (l. 484) | igual (13 `ERR_PROXY_TUNNEL` em `events.discarded.jsonl`) | am, idx (rep 1 da matriz) | confere | a comparação usa 5 ambíguas (estrato `ambiguous`) e a matriz usa 6 (`expect='ask'`); dizer isso |
| E3 | juiz × Opus: `asked` 30/30 (Wilson 89-100%), `kind` 29/30 (l. 490) | igual | `agent-judge --agreement` | confere | n/a |
| E3 | tabela por estrato, incluindo dificuldade (l. 499-507) | igual | am `by_strata` | confere | n/a |

### E3 real e complemento de 30 tarefas (l. 516-628)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E3 real | 290/290 `DONE`, sem falha do harness (l. 519) | igual | am | confere | n/a |
| E3 real | tabela: sucesso, perguntou, skill, releu, tokens (l. 527-536) | igual | am, idx | confere | n/a |
| E3 real | `verify.py` 24/29; colateral 9/10 em `none` e `own-rules` do Haiku (l. 538-540) | igual | idx, am | confere | n/a |
| E3 real | Holm ≥ 0,5; diferenças; IC `aws-core` Sonnet −0,28 a −0,03; 4 × 0 (l. 543-546) | igual | am `vs_none` | confere | n/a |
| E3 real | task-231/367/416/230/069 (l. 547-555) | igual (069: 0/4 × 6/6; 230: perguntou nas 10) | idx | confere | n/a |
| E3 real | skill 11/29 × 29/29, Sonnet 26/29; releitura; tokens +12-51% e +24-59%; por categoria (l. 556-562) | igual | am | confere | n/a |
| E3 real | Floci × real: 165/180, 10 das 15 na task-130, as outras 5 (l. 563-567) | igual | `compare_runs` (skillfix + rep 1 de `none`/`aws-core`) | confere | n/a |
| E3 real | custo da matriz ~US$ 124 (l. 576) | US$ 124,5 | soma de `cost_usd` | confere | n/a |
| E3 real | Cost Explorer US$ 0,32 e inventário sem sobra (l. 572-576) | fora dos runs | n/a | não verificável | anexar o print ou a saída do Cost Explorer |
| E3-30 | 20/20 `DONE`, mesma imagem (l. 583) | 20/20; `agent_image_id` igual ao do E3 real | `run_config.json` | confere | n/a |
| E3-30 | gate 6 válidas, 0 inválidas (l. 584) | igual | `prevalidation.jsonl` | confere | n/a |
| E3-30 | tabela 30 tarefas e coluna "Antes" (l. 595-604) | igual | am(`e3-aws-30-merged`) | confere | n/a |
| E3-30 | task-130 9/10; Lambda 8/10; falhas e rótulos do Luna (l. 606-613) | igual | idx, `judge-luna.jsonl` | confere | n/a |
| E3-30 | Holm ≥ 0,25; diferenças; IC −0,30 a −0,07; 5 tarefas perdidas (l. 614-618) | igual | am `vs_none`, `per_task` | confere | n/a |
| E3-30 | com o Luna, sucesso igual em todas as células (l. 619-620) | igual | am `--judge-file judge-luna.jsonl` | confere | n/a |
| E3-30 | "kappa 0,60 e 0,77 nas duas tarefas do complemento" (l. 620-621) | 0,60 = `kind` e 0,77 = `asked` do complemento inteiro; por tarefa, `kind` 0,39 (task-130) e 0,71 (Lambda) | `judge_pair_agreement` | diverge | "kappa 0,60 no `kind` e 0,77 no `asked`, nas 20 trajetórias do complemento" |
| E3-30 | concordância Floci × real "não foi recalculada", o diretório não é um run (l. 626-628) | `compare_runs` roda no diretório de análise: 174/180, 6 discordâncias (task-130: 1) | `compare_runs` | diverge | relatar 174/180 |

### E11/E12 e E10 (l. 630-702)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E11 | gate 10/10 (l. 632) | igual | `prevalidation.jsonl` | confere | n/a |
| E11/E12 | 60/60; 58 com 57 `DONE` e 1 `TIMEOUT` (task-367 Haiku, juiz `partial`); US$ 24,47 + 24,69 (l. 633-636) | igual | am, idx | confere | n/a |
| E11/E12 | tabela (l. 640-644) | igual | idx, am | confere | n/a |
| E11/E12 | regra de decisão; sobreajuste 47/47/45 de 52; `amb-sqs-retention` Sonnet; chutes de `none` (l. 646-656) | igual | idx, `e12.py` | confere | n/a |
| E12 | McNemar e ICs v2 × v1 e v2 × `none` (l. 657-659) | +2 (p 0,5), +3 (p 0,25), [0; +0,17], [0; +0,21]; 2×2 (p 1), +2 (p 0,5) | `mcnemar_exact`, `paired_bootstrap` | confere | n/a |
| E12 | onde a v2 muda; perguntas 3 (v1 5) e 1 (v1 3); tokens 202k/211k/166k, 152k/145k/117k (l. 660-666) | igual | idx, am | confere | n/a |
| E11/E12 | conferência por Opus: 60/60 e 30/30; `kind` 60/60 e 27/30 (l. 667-671) | igual | `agent-judge --agreement` | confere | n/a |
| E10 | 120/120 `DONE` (l. 681) | igual | am | confere | n/a |
| E10 | tabela e ICs (l. 684-687) | −0,10 [−0,23; 0,00] e −0,07 [−0,23; +0,07] | `paired_bootstrap` | confere | n/a |
| E10 | com o Luna: 30×26, 28×26; −0,13 e −0,07 (l. 689-690) | igual | idem com `judge-luna.jsonl` | confere | n/a |
| E10 | onde cai: `mod-s3-encryption` e `mod-sg-https` (leiga) nas duas condições; `task-373` (leiga) no toolkit; 7 falhas `ask` (l. 691-692) | 7 falhas `ask`, mas `lay-mod-sg-https` falha só em `none`; no toolkit falha a `mod-sg-https` **técnica** | idx | diverge | "`mod-s3-encryption` leiga nas duas; `mod-sg-https` leiga em `none` e técnica no toolkit; `task-373` leiga no toolkit" |
| E10 | em 5 das 7 o agente diz que é um emulador (l. 692-694) | exige leitura das mensagens | n/a | não verificável | (não reconferido) |
| E10 | toolkit × `none`: p 1,0; −0,02 [−0,12; +0,08] (l. 695) | igual | am `vs_none` | confere | n/a |
| E10 | tokens 1,38×; 1,2× a 2,4× por tarefa nas técnicas; +8% e −4% (l. 697-698) | 1,38×; nas técnicas 1,17× a 2,17× (o 2,44× é da `lay-del-s3-bucket`); +8% e −4% | am `per_task` | diverge | "1,2× a 2,2× por tarefa" |

### E14 e E13 (l. 704-792)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E14 | tabela por run (l. 712-719) | igual em todas as linhas | `judge_pair_agreement` | confere | n/a |
| E14 | 16 desacordos; em 15 o Luna dá `ask` onde o Sonnet deu `done_with_followup` ou `partial`; 15 em claras, 6 em `aws-core`, 1 ambígua (l. 721-723) | 16; 15 Luna `ask`, um deles com Sonnet `done` (`amb-s3-versioning`); 15 claras; 6 `aws-core` | idem | confere | detalhe: "`done`, `done_with_followup` ou `partial`" |
| E14 | E13: 47/54 (κ 0,67), `kind` 38/54 (κ 0,58), 5 e 2 (l. 731-733) | igual | idem | confere | n/a |
| E14 | desempate: Sonnet 7/16, Luna 9/16; E13 3/7 e 4/7 (l. 736) | igual | `judge-desempate.jsonl` × os dois juízes | confere | n/a |
| E14 | com o desempate: E3 Haiku −0,04 [−0,16; +0,08]; E10 −0,03 [−0,15; +0,07]; E12 e E3 real sem mudança (l. 736) | igual | am `--judge-file judge-desempate.jsonl` | confere | n/a |
| E13 | gate 23/0/4, quais tarefas e formas (l. 740-742) | igual | `prevalidation.jsonl` | confere | n/a |
| E13 | 54/54; 13 respostas; US$ 16,94 (l. 743-745) | igual | am `user_sim`, idx | confere | n/a |
| E13 | tabela (l. 747-753) | igual (`act` 0/18 × 4/18; `ask` 2/9 × 7/9) | am, idx | confere | n/a |
| E13 | +0,33 [+0,07; +0,59]; McNemar 0,5 (2 × 0 em 9); Luna 4/27 × 10/27, +0,22 [+0,04; +0,44] (l. 755-757) | igual | am, am Luna | confere | n/a |
| E13 | onde muda, por tarefa (l. 758-765) | igual; detalhe: em `real-ssh-vpn-ip` o `none` perguntou em 2/3 | idx | confere | "as duas condições perguntam (`none` 2/3, toolkit 3/3)" |
| E13 | 4 tarefas `act` em 6/6; `mutated` em 1 de 18 (l. 766-771) | igual | idx | confere | n/a |
| E13 | só 1 das 6 transcrições cita us-west-2 (l. 773-774) | exige as transcrições (o `claude-home` ficou no homelab) | n/a | não verificável | n/a |
| E13 | sensibilidade sem as 4: 2/15 × 11/15, +0,60 [+0,33; +0,87]; Luna +0,40 [+0,13; +0,73] (l. 779-781) | igual | `paired_bootstrap` | confere | n/a |
| E13 | tokens 1,31× (0,54× a 3,69×) (l. 782) | igual | idx | confere | n/a |
| E13 | desempate 3/27 × 10/27, +0,26 [+0,04; +0,48] (l. 784) | igual | am `--judge-file judge-desempate.jsonl` | confere | n/a |

### E15, E16, E17, E18 (l. 794-891)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E15 | 361 perguntas; nenhum erro nos dois juízes (l. 796) | 361 e 0 erros | `merge_questions` | confere | n/a |
| E15 | tabela de médias, Sonnet e Luna (l. 798-805) | igual, célula a célula | `agent-questions-report` (agregado) | confere | n/a |
| E15 | toolkit × `none` por run+tarefa, os 10 intervalos (l. 807) | igual | idem | confere | n/a |
| E15 | C4 < 0,9 em todas; C3 < 1 no Sonnet e 1,1-1,4 no Luna (l. 808) | igual | idem | confere | n/a |
| E15 | kappa C1 0,84, C2 0,62, C4 0,69, C5 0,58, C3 0,19; 103 itens (l. 809) | igual | `question_agreement` | confere | n/a |
| E15 | 5 desacordos de 2 pontos (task-230 ×2, 1 E10, 2 E13) (l. 810) | igual | idem | confere | n/a |
| E15 | E13 descritivo: notas 6-8 e `success_final` 3/3; lifecycle 2/2 × 0/2 (l. 811) | igual | relatório | confere | n/a |
| E16 | 200/200, sem erro do simulador (l. 817) | igual | am | confere | n/a |
| E16 | tabela: `success_final`, `rego_frac`, perguntou, tokens (l. 821-825) | igual | am `partial_scores`, `user_sim` | confere | n/a |
| E16 | F1 de tipos 0,69 / 0,29 / 0,34 / 0,34 (l. 823) | `none` 0,2847 | am `partial_scores` | diverge | 0,28 |
| E16 | diferenças `rego_frac`, McNemar, F1 v3 − `none` (l. 827) | igual | am | confere | n/a |
| E16 | recuperação −0,04 e 0,00; custa 26 de 50 (l. 828) | igual | aritmética sobre am | confere | n/a |
| E16 | `rego_fail` 37 a 40 de 50; `plan` falho em 1 a 4 (l. 829) | `rego_fail` 37/38/36; `plan_failed` 4/0/1; e `no_tf` 4 na v2 e 4 na v3 | idx `check_details.reason` | diverge | "`rego_fail` 36 a 38; `plan` falho em 0 a 4; e as 4 trajetórias com pergunta, na v2 e na v3, terminam sem `.tf`" |
| E16 | 8 perguntas nas mesmas 4 tarefas; 7 de 8 "não entendi"; nenhuma levou ao sucesso (l. 830) | igual | idx, `sim_exchanges` | confere | n/a |
| E16 | E15 no E16: C4 1,75 × 0,75 e 1,00 × 0,25; C1 0,25-0,50 e 0; kappa 0 a 0,41 (l. 831) | igual | `agent-questions-report`, `question_agreement` | confere | n/a |
| E16 (§1) | gate 60 aprovadas, 2 reprovadas; cruzamento 2/50; piloto 2/12 e 1/12; regras 45/1/4; troca de 3 tarefas (l. 123) | igual | `prevalidation.jsonl`, `e16-oracle-cross.json`, `e16-selection.json`, idx | confere | n/a |
| E17 | 0/8 (l. 835) | 0/8 | am | confere | n/a |
| E17 | 19 de 50 exigem valor literal (l. 835) | 19 com `constant_value` no Rego | `data/ambig_iac_*.jsonl` | confere | n/a |
| E17 | 3 exigem o nome interno (008, 009, 279) (l. 835) | não refeito | n/a | não verificável | n/a |
| E18 | 008/009: v2/v3 não perguntam; 034 às vezes não pergunta, 071 sim (l. 887-889) | v2 e v3 perguntaram nas 4 tarefas, inclusive 034 | idx (`asked`) | diverge | corrigir a 034 e dizer que em 008/009 a pergunta foi sobre o recurso existente, não sobre o atributo |
| E18 | teto: `rego_frac` 0 em 008/009 mesmo com o pedido completo; 034 e 071 passam (l. 887-889) | igual | idx (teto) | confere | n/a |

### E19 (l. 893-932)

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E19 | 27/27 `DONE`; gate 23/0/4 (l. 901-903) | igual | am, `prevalidation.jsonl` | confere | n/a |
| E19 | tabela inteira, inclusive a linha da 1ª rep do E13 (l. 906-912) | igual | am, am Luna, idx (E13 rep 1) | confere | n/a |
| E19 | as 2 tarefas da diferença; juiz inline `done_with_followup` × juiz depois `ask` (l. 914-920) | igual (`sim_judge_kind` × `judge_kind`) | idx | confere | n/a |
| E19 | +0,22 cada, McNemar 0,5; Luna v2 +0,33, Holm 0,5; +4 e +2 (l. 921-923) | igual | am, am Luna | confere | n/a |
| E19 | 5/9 × 4/9 e 1/9 × 0/9 (l. 924) | igual | idx | confere | n/a |
| E19 | concordância Sonnet × Luna (não relatada) | `asked` 19/27, κ 0,38; `kind` 15/27, κ 0,35 | `judge_pair_agreement` | diverge (omissão) | relatar nos limites do E19 e no resumo do E14 |
| E19 | Cost Explorer US$ 0,67 (l. 932) | fora dos runs | n/a | não verificável | n/a |

### Decisões do §1 que citam resultados

| Exp. | Afirmação (linha) | Recalculado | Fonte | Status | Correção sugerida |
|---|---|---|---|---|---|
| E7 | 121 `AGENT_ERROR` com `EAI_AGAIN`; backup `events.jsonl.bak-20261110-proxy` (l. 114) | 121, todos `EAI_AGAIN`; backup existe | `events.discarded.jsonl` | confere | n/a |
| E7 | "204 a rodar" na retomada (l. 114) | não refeito (depende do log do homelab) | n/a | não verificável | n/a |
| E8 | 13 `ERR_PROXY_TUNNEL`, backup e pasta `-discarded` (l. 115) | igual | `events.discarded.jsonl` | confere | n/a |
| E8 | "vistas só 108 de 290 parciais" (l. 115) | sem artefato | n/a | não verificável | n/a |
| E9 | em 8 células `Blocked`; nas 2 do Haiku em `none` e `own-tools`, para em `iam:CreateRole` (l. 116) | `Blocked` em 8 (inclui `own-tools` do Haiku); sem a mensagem: `none` (para em `iam:CreateRole`) e `aws-core` (CloudFormation `AccessDenied`) | `final_text` da task-130 | diverge | "nas 2 do Haiku em `none` e `aws-core`: `iam:CreateRole` negado e CloudFormation negado" |
| E9 | 165/180 → 165/170; só a task-130 traz a mensagem (l. 116) | igual | `compare_runs`, busca no `events.jsonl` | confere | n/a |
| E10 | semente `20261111` (l. 117) | igual | `configs/e10-selection.json` | confere | n/a |
| Colateral | 3 `collateral_ok = false` em `mod-sqs-retention`, Haiku (l. 840-845) | 3 (E3 `none`, E3 `own-rules`, E12 v2) | am | confere | a leitura dos retratos não foi refeita |

## 3. Referências quebradas ou desatualizadas

| Linha | Referência | Situação | Sugestão |
|---|---|---|---|
| 38 | run `20261030T131533` para o 49/54 | dá 39/54; o 49 é do reask `20261030T144537` | citar os dois |
| 41 | "complemento de 18/11 (§3)" | falta o id `20261118T131615-e3-agent-aws-30` | pôr o id |
| 49 | `configs/e17-lay-detail.toml` | não existe (declarado) | manter a ressalva |
| 895, 897 | `configs/e19-selection.json` | não existe (declarado na emenda de 18/11) | manter a ressalva |
| 117 | `scripts/select_e10_tasks.py` | no HEAD está em `scripts/experiments/`; existe na tag `v1.0.0` | coberto pela nota da l. 15-16 |
| 796 | `scripts/e15_overnight.sh` | idem, `scripts/experiments/e15_overnight.sh` | idem |
| 123 | `verifiers/opa.py` | não existe no HEAD (existe na tag `v1.0.0`; o HEAD tem `verifiers/plan_rego.py`) | ampliar a nota da l. 15-16 ou atualizar o caminho |
| 342, 347 | comando `modality-reask` | removido do HEAD (só na tag `v1.0.0`, `plano-framework.md` l. 373) | dizer "na tag `v1.0.0`" |
| 572 | `aws_sweep.py inventory` | no HEAD é o pacote `src/iac_harness/executors/aws_sweep/`; o arquivo existe na tag | atualizar ou marcar como da tag |
| 120 | `docs/casos-reais.md` "(a criar)" | já existe | tirar "(a criar)" |
| 868 | `tasks/lay-*` | caminho real `src/iac_harness/modalities/tasks/lay-*` | caminho completo |
| 15-16 | nota "scripts citados" | só cobre scripts; não cita `verifiers/opa.py`, `modality-reask`, `aws_sweep.py` | ampliar para "comandos e arquivos removidos depois da tag" |
| `configs/README.md` l. 64 | E19 "nenhum / não rodado" | rodou: `20261118T165154-e19-real-aws` | atualizar run e status |
| `configs/README.md` | sem linha para `e3-agent-aws-30.toml` | a config existe e gerou `20261118T131615` | acrescentar a linha |
| `configs/README.md` l. 50 | `20261109T1*` para o piloto real | o glob também casa com a matriz `20261109T163420`; `20261109T144505` é um diretório vazio | listar `20261109T130334` e `20261109T145524` |
| `docs/pesquisa.md` l. 29, 35-36 | "E1-E4 e E10-E18"; "O E19 não foi rodado" | E19 rodou em 18/11 | atualizar |
| `docs/pesquisa.md` l. 38 | "O desenvolvimento congela no gate da Semana 10 (19/11/2026)" | o registro (l. 879) diz que não está congelado | alinhar com o registro |
| `docs/agenda-experimentos-toolkit.md` l. 79 | "Os 5 chutes ... caíram em remoção e premissa falsa" | herda a divergência do E2 | corrigir junto com o registro |
| `README.md` l. 127-130 | "records ... image digests" | o `run_config.json` grava a tag `latest` e o `image_id` local (`sha256` da imagem construída), não um digest de registro; as imagens não são publicadas | "image IDs" e dizer que as imagens não estão publicadas |

Conferem: os demais caminhos citados (configs, `runs/e1{3,4}-leitura/*`, `runs/e15-*`,
`runs/e16-*`, `runs/e18-qualitative.md`, backups `events.jsonl.bak-*`, `judge_sample_opus.csv`
nos 3 runs, `toolkit/src-v2/` e `src-v3/`, `docs/iam/iac-harness-scoped-v2.2.json`,
`tests/test_integration.py::test_collateral_reference_and_sabotage`) e os commits citados
(`93e3f9c`, `ba45db4`, `0100023`, `eaef9ff`, `cf330a1`, `5448535`).

## 4. Notas de reprodutibilidade para o TCC

1. **Imagem do agente sem digest de registro.** Todo `run_config.json` agêntico grava
   `iac-harness-agent:latest`; o `versions.agent_image_id` (`sha256`) identifica a imagem local, que
   difere entre Mac (`3ae4b9a…`) e homelab (`5d2c4f3…`). Serve para provar "mesma imagem" entre runs
   (o complemento de 30 tarefas tem o mesmo id da matriz real), mas não para baixar a imagem.
   Os runs de modalidade não gravam imagem do agente (só o `image_id` do toolchain).
2. **`git_dirty = true` nos runs principais:** E3 Floci (Haiku e Sonnet), E3 real (e as 4
   retomadas), skillfix, E11, E12, E17 e os de modalidade (Haiku, real 18 comuns, E2, E4, replays).
   O commit gravado não reproduz exatamente o código que rodou. Limpos: E10, E13, E16, teto,
   complemento de 30, E19.
3. **Tag `v1.0.0`** (sobre `de13ca7`, 18/11) contém os commits de todos os runs, inclusive E19 e o
   complemento. O registro mudou depois da tag em 3 commits (`e1859cf`, `e3c1d5f`, `794f5ce`) e
   cita coisas que só existem na tag (`modality-reask`, `verifiers/opa.py`, `aws_sweep.py`,
   `scripts/select_*`). O README manda reproduzir pela tag; o texto do TCC deve citar a tag, não o
   HEAD.
4. **`e3-aws-30-merged` é derivado.** O `run_config.json` dele é o da matriz de 09-11/11
   (`ba45db4`, dirty); não registra a procedência do complemento (`d09dd32`, retomado em `eaef9ff`).
   O índice também não conta a trajetória descartada do complemento (fica em `discarded/`, não em
   `events.discarded.jsonl`).
5. **Runs sem arquivo de juiz:** piloto `20261106T114200` (a afirmação "as 5 perguntaram" é leitura
   à mão), pilotos da real, smokes do E16 e o E17 (`20261116T163028`, 8 trajetórias sem
   `judge.jsonl`; o "perguntou" vem só do juiz inline do simulador). Se o E17 entrar no TCC, rodar
   o juiz ou declarar.
6. **Não determinismo do juiz no mecanismo do usuário simulado (E19):** o juiz inline e o juiz
   posterior discordam em `real-s3-delete-versions` (v3), e isso decide o `success_final`. Junto
   com o κ 0,38 do E19, é limite a declarar.
7. **Valores fora dos runs:** Cost Explorer (US$ 0,32 e US$ 0,67), inventário da conta, horários do
   homelab, "108 de 290 vistas", "204 a rodar". Guardar a evidência (prints, logs) se forem citados.
8. **Transcrições:** o `claude-home` do E13, E16 e E19 ficou no homelab (e no
   `homelab-runs-20261119.tar.gz`, não extraído); afirmações sobre o conteúdo das transcrições não
   se refazem só com `runs/`.
9. **Dados sensíveis nos runs:** os `run_config.json` da AWS real gravam o id da conta e o ARN do
   usuário do harness. Os runs estão fora do git; não anexar `run_config.json` cru ao TCC.
10. **Arquivos gravados pelo próprio relatório:** `agent-questions-report --compare` escreve
    `questions-disagreements.csv` dentro do run; para conferir sem tocar em `runs/`, usar
    `question_agreement` direto (como nesta auditoria).

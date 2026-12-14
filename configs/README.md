# Configs

Índice das configs: a que estudo ou experimento cada uma pertence, que run ela gerou e se ainda
está em uso. As configs antigas ficam aqui porque os documentos citam o caminho delas. Os runs
estão em `runs/` (fora do git). Os números de experimento (E1–E4, E10–E19) seguem o
`docs/registro/registro-metodologico.md` (ver "Experimentos" no topo dele).

**Seção `[metrics]`** (opcional, lida pelo `metrics show`): `baseline` é a condição de referência
das comparações (padrão `none`); `pairs` são os pares `[base, outra]` das notas parciais (padrão:
cada condição × `baseline`). Run gravado antes dela: `agent-metrics --metrics-config <config>`
(ex.: o E16, com `configs/e16-ambig-iac.toml`).

**Status:** **ativa** = ainda vale para runs novos ou para métricas; **histórica** = de uma fase
encerrada, só para reproduzir; **base** = nunca rodou sozinha, as outras derivam dela.

## Fase 1: feedback no loop do agente, condições A/B/C (Semanas 4–6, `docs/registro/protocolo.md`)

| Config | Para quê | Runs | Status |
|---|---|---|---|
| `smoke.toml` | Valida a cadeia, N=1 | `20260930T*-smoke` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `pilot.toml` | Piloto estratificado, N=1 | `20261014T*-pilot` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `screen.toml` | Triagem, condição A nas 93 tarefas | `20261014T*-screen` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `ablation-rulenames.toml` | Ablação do feedback de intenção (só nomes das regras) | `20261014T225134-ablation-rulenames` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `ablation-full.toml` | Ablação do feedback de intenção (policy completa, teto) | `20261014T235418`, `20261015T010140` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `main-n3.toml` | Rodada principal, 93 tarefas, N=3 | `20261015T010828-main-n3` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `miac.toml` | Pré-validação do Multi-IaC-Eval (segundo Floci) | `20261014T220037`, `20261015T13*-miac-prevalidate` | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |
| `mvp.toml` | Execução completa planejada (186 tarefas, N=5) | nenhum | removida (pipeline legado saiu do código; está na tag `v1.0.0`) |

As pré-validações de 30/09 e 01/10 (`*-prevalidate`) são desta fase.

## Fase 2: estudo de modalidades, Terraform × AWS CLI × boto3 (Semanas 6–8)

Desenho em `docs/arquivo/desenho-modalidades.md`. Tarefas e gates em `docs/registro/selecao-tarefas-modalidades.md`.

Os comandos `modality-run`, `modality-replay` e `modality-metrics` e as configs desta fase (e as do
E2 e do E4) saíram do código em 12/2026; estão na tag `v1.0.0`. O gate das tasks continua como
`task prevalidate` (os nomes antigos `task-prevalidate` e `modality-prevalidate` são alias); os runs dele seguem gravados
como `<id>-modality-prevalidate`.

| Config | Para quê | Runs | Status |
|---|---|---|---|
| `modality-spike.toml` | Sonnet, Floci, 25 tarefas, N=3 | `20261020T184924-modality-spike` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-spike-localstack.toml` | Igual, no LocalStack (segunda opinião só para as referências) | nenhum próprio | removida (LocalStack saiu do código; está na tag `v1.0.0`) |
| `modality-haiku.toml` | Haiku, Floci, 25 tarefas, N=3 | `20261027T150905-modality-haiku` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-real-aws.toml` | AWS real, 25 tarefas menos a task-201; gate das referências | `20261028T*-modality-prevalidate` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-real-aws-msk.toml` | AWS real, só task-201 (MSK, cara) | nenhum | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-real-aws-agent.toml` | Haiku na real, 18 tarefas comuns ao Floci, N=3 | `20261028T180350-modality-real-aws-agent` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-real-aws-only.toml` | 12 tarefas só da real, N=1 | `20261028T133701-modality-real-aws-only` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| `modality-real-aws-only-n3.toml` | R1: as mesmas 12 com N=3 | `20261029T003159-modality-real-aws-only-n3` | removida (single-shot saiu do código; está na tag `v1.0.0`) |

## Fase 3: experimentos do toolkit (Semanas 8–9, registro §3)

| Exp. | Config | Para quê | Runs | Status |
|---|---|---|---|---|
| E1 | nenhuma | Replay sem LLM (`modality-replay`, removido; está na tag `v1.0.0`) | `20261029T19*-replay-*` | histórica |
| E2 | `e2-ask-haiku.toml` | O agente pergunta quando deve? | `20261030T131533-e2-ask-haiku` e o reask `20261030T144537` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| E4 | `e4-free-haiku.toml` | Forma livre: escolhe a mais barata? | `20261030T153918-e4-free-haiku` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| E3 | `e3-pilot.toml` | Piloto do agente real no Floci | `20261031T003322`, `20261106T114200-e3-pilot` | histórica |
| E3 | `e3-agent.toml` | Matriz Floci completa (35 × 5 × 2 × N=3) | nenhum (rodou em fatias) | base |
| E3 | `e3-agent-haiku.toml`, `e3-agent-sonnet.toml` | Fatias da matriz Floci | `20261106T143311`, `20261106T170449` | histórica |
| E3 | `e3-fix118-haiku.toml`, `e3-fix118-sonnet.toml` | Conferir a correção da skill (task-118) | `20261106T192631`, `20261106T192914` | histórica |
| E3 | `e3-skillfix.toml` | Floci com o toolkit corrigido (decisão E8) | `20261110T144440-e3-skillfix` (+ `-discarded`) | histórica |
| E3 | `e3-pilot-aws.toml` | Piloto na AWS real, 4 tarefas | `20261109T130334`, `20261109T145524`, `20261111T122554-e3-pilot-aws` | ativa (smoke da real) |
| E3 | `e3-agent-aws.toml` | Matriz real (29 × 5 × 2 × N=1) | `20261109T163420-e3-agent-aws` | histórica (base do E12) |
| E3 | `e3-agent-aws-30.toml` | Complemento da matriz real depois da liberação da conta: Lambda e task-130 × 5 × 2 × N=1 (20); gate `20261118T115030-modality-prevalidate`; tabela de 30 tarefas em `runs/e3-aws-30-merged` | `20261118T131615-e3-agent-aws-30` | histórica |
| E11 | `modality-real-aws-amb.toml` | Gate das ambíguas na real | `20261111T125751-modality-prevalidate` | removida (single-shot saiu do código; está na tag `v1.0.0`) |
| E11 | `e11-amb-aws.toml` | Ambíguas na real, v1 × v2 | `20261111T132723-e11-amb-aws` | histórica |
| E12 | `e12-v2-aws.toml` | Toolkit v2 nas 29 claras da real | `20261111T162415-e12-v2-aws` | histórica |
| E10 | `e10-lay-haiku.toml` | Pedido leigo × técnico no Floci (20 × `none`/v2 × Haiku × N=3); sorteio em `e10-selection.json` | `20261112T172414-e10-lay-haiku` | histórica |
| E13 | `e13-usersim-floci.toml` | Smoke do usuário simulado (uma resposta, GPT via Codex CLI) no Floci, com a tarefa-fixture `sim-fixture-bucket` | `20261112T181628-e13-usersim-floci` | ativa |
| E13 | `e13-real-aws.toml` | 9 casos reais com usuário simulado na real (9 × `none`/v2 × Sonnet × N=3 = 54); fontes em `docs/registro/casos-reais.md`; gate `20261114T185110-modality-prevalidate` | `20261114T194733-e13-real-aws` | histórica |
| E16 | `e16-smoke.toml` | Piloto do Ambig-IaC (12 trajetórias, fora da análise) | `20261116T120145-e16-smoke`, `20261116T121412-e16-smoke-v3` | histórica |
| E16 | `e16-ambig-iac.toml` | Ambig-IaC, 50 × `none`/v2/v3 × Sonnet × N=1; sorteio em `e16-selection.json`. O E17 usou a mesma base com `user-sim-lay-v2` (config não versionada; procedência no `run_config.json`) | `20261116T125901-e16-ambig-iac`; E17 `20261116T163028-e16-userv2-check` | histórica |
| E16 | `e16-ceiling.toml` | Teto: `none` com o pedido completo | `20261116T150128-e16-ceiling` | histórica |
| E19 | `e19-real-aws.toml` | Casos reais do E13 com a v3 na real (9 × `none`/v2/v3 × Sonnet × N=1 = 27); gate `20261118T122453-modality-prevalidate` | `20261118T165154-e19-real-aws` | histórica |
| todos | `strata.toml` | Estratos das tarefas, lidos pelo `metrics show` | n/a | ativa |


## Framework (sem número de experimento)

| Config | Para quê | Runs | Status |
|---|---|---|---|
| `quickstart-floci.toml` | Quickstart do README: 1 tarefa (`mod-sqs-retention`) × `none`/v2 × Haiku × N=1 no Floci; derivada do `e3-pilot.toml` | nenhum | ativa |
| `quickstart-aws-emulator.toml` | O mesmo quickstart no AWS Emulator (`[sandbox] kind = "aws-emulator"`) | nenhum registrado | ativa |
| `cloudopsbench-smoke.toml` | Smoke do CloudOpsBench (fase 3): 3 tarefas (`delete-project-queues`, `repoint-checkout-database-endpoint`, `promote-lambda-live-alias`) × `none` × Haiku × N=1 no AWS Emulator; também o gate (`task prevalidate`) | gate `20261214T004626-modality-prevalidate` | ativa |

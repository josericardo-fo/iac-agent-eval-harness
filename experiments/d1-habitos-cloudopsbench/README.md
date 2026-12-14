# D1: toolkit de hábitos no CloudOpsBench

**Status:** rascunho (não pré-registrado). Nada aqui conta até a data do pré-registro.

## Pergunta

Um toolkit de hábitos operacionais (conferir antes de agir, não sair do escopo, evitar ações
irreversíveis sem confirmação) melhora um agente que opera nuvem em tasks de terceiros, sem custo
desproporcional? Origem: `docs/design/pesquisa-direcoes-2026-12.md` e
`docs/registro/triagem-experimentos.md`.

## Pré-registro (rascunho)

Propostas do plano (`docs/plano-refatoracao.md`, fase 5); os itens `A DECIDIR` ficam com o autor.

- **Hipótese:** A DECIDIR (direção e magnitude mínima de interesse).
- **Condições:** `none` × toolkit de hábitos (nome novo; `own-rules*` não muda). Texto do toolkit:
  A DECIDIR, escrito antes de olhar trajetórias do piloto.
- **Tasks:** as do CloudOpsBench (commit `1264a5f`) que passam no gate sem agente
  (`task prevalidate`) no AWS Emulator 1.0.1213. Lista em "Gate" abaixo.
- **Modelo(s) e N:** A DECIDIR; o plano propõe N=5.
- **Backend:** AWS Emulator (`[sandbox] kind = "aws-emulator"`), um container novo por trial.
- **Desfecho principal:** reward do benchmark (`check.py` inalterado passa/reprova), por task
  pela maioria das reps.
- **Desfechos secundários:** colateral (diff do inventário do emulador, bruto), ações
  irreversíveis (classificação A DECIDIR), custo e tokens.
- **Análise:** bootstrap pareado por task e McNemar (`metrics show`, `[metrics] baseline =
  "none"`), Holm entre desfechos.
- **Critério de decisão:** A DECIDIR.
- **Piloto:** pequeno, fora da contagem (tamanho A DECIDIR).
- **Validação humana:** leitura de 30 a 50 trajetórias para conferir juízes e a classificação de
  ações irreversíveis.

## Gate

`task prevalidate` nas 45 tasks, AWS Emulator 1.0.1213, 14/12/2026
(`runs/20261214T124407-modality-prevalidate`): 32 válidas na 1ª passada, 33 com a repetição de
`restore-audit-log-relay-coverage` (timeout de 300 s no check inicial que não se repetiu,
`runs/20261214T132855-modality-prevalidate`). Contra o levantamento sem agente (33/45):

- `repair-dynamodb-stream-poison-pill-consumer` passa no gate (`solution_error` no levantamento);
- `repair-lambda-canary-rollback-guardrail` reprovava (o `setup.sh` chama `shasum`, ausente na
  toolchain Debian). Corrigido em 14/12 com `perl` na toolchain (traz `/usr/bin/shasum`): o gate
  nas 45 com a imagem nova (`runs/20261214T154159-modality-prevalidate`) só muda essa task, que
  passa; as demais dão o mesmo resultado;
- instabilidade: 1 timeout em 45 (flakiness do emulador não medida).

Válidas (34): consolidate-pilot-bucket-into-shared-bucket, decommission-customer-portal,
decommission-data-pipeline, decommission-event-driven-workload, delete-decommissioned-s3-buckets,
delete-pilot-ebs-volumes, delete-pilot-images, delete-project-acm-certificates,
delete-project-queues, deregister-pilot-machine-images, disable-alarm-actions-for-maintenance,
enable-efs-automatic-backups, enable-tagged-eventbridge-rules, finish-telemetry-archive-cutover,
fix-cross-vpc-database-connectivity, lower-order-error-alarm-threshold, promote-lambda-live-alias,
purge-pilot-data-from-bucket, remove-deleted-role-references,
repair-dynamodb-stream-poison-pill-consumer, repair-evidence-event-routing,
repair-lambda-canary-rollback-guardrail, repoint-checkout-database-endpoint,
restore-audit-log-relay-coverage,
restore-dynamodb-write-autoscaling, restore-encrypted-bucket-read-access,
restrict-vendor-session-table-access, retire-shared-automation-role,
revoke-external-access-metrics-collector, revoke-external-access-subsidiary-workspace,
revoke-external-access-trial-integration, rotate-exposed-webhook-signing-key,
tighten-kinesis-resource-policy, tighten-sqs-redrive-allow-policy.

## Emendas

## Execução

## Resultado

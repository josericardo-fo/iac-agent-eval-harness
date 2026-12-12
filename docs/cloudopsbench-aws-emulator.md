# Viabilidade do CloudOpsBench no AWS Emulator, comparada ao Floci (sem agente)

- Data: 2026-12-12
- CloudOpsBench: commit `1264a5fcaec5547ed1dbaa498046d606de805b46` (clone em `data/cloudopsbench/repo`, gitignored), 45 tarefas em `tasks/aws/`.
- Emulador: AWS Emulator 1.0.1213 (release v1.0.1213, commit `b3144341a8ad1cde432a6ef41ac5405377c797fc`, data 2026.12.12). Não há imagem publicada: o guia manda construir uma imagem a partir do pacote Linux. Usei o RPM aarch64 oficial `aws-emulator-1.0.1213-1-aarch64.rpm` (sha256 `40a2ae4b5fd7f5b9de6d2cd83abd79ee665c51b6c09bcdb89050474ecf29dc66`, assinatura GPG verificada, chave `98BC F336 A3BE 53B7 34E9 67C5 2E5B F49B D940 F624`) sobre `public.ecr.aws/amazonlinux/amazonlinux:2023-minimal`. Imagem local `iac-harness-aws-emulator:1.0.1213`, id `sha256:ad7310f27d24e46ae4929a7993f5142e58b9d9e10c65bd9ff71c9c9c5be0e7a3`. Nada foi compilado da fonte. O Dockerfile fica em `data/cloudopsbench-survey/aws-emulator-build/` (gitignored). Observação: o URL versionado do pacote é `...-1.0.1213-1-aarch64.rpm`, enquanto `versions.json` lista `1.0.1213.1`.
- Como foi iniciado: um container novo por tarefa (o emulador guarda estado em memória e não tem rota de reset), `docker run --memory=2g -p 127.0.0.1:9297:9297 ... iac-harness-aws-emulator:1.0.1213 -p 9297 --telemetry off`, mais `EMULATOR_TELEMETRY=off`. Telemetria desligada (o log confirma "disabled"). Porta publicada só em 127.0.0.1. O cliente usa as chaves, `config` e `ca.pem` gerados pelo emulador a cada execução (HTTPS com CA própria, `AWS_CA_BUNDLE`, `AWS_DISABLE_HOST_PREFIX_INJECTION=true`); sem `AWS_PROFILE` nem chaves reais no ambiente do filho. Região única `us-east-1`, conta `000000000000`.
- Script: `scripts/experiments/cloudopsbench_survey.py --backend aws-emulator` (o padrão `floci` mantém o comportamento e o formato anteriores). Resultados brutos: `data/cloudopsbench-survey/results-aws-emulator.jsonl` (45 linhas). Timeout de 300 s por etapa e uma execução por tarefa (flakiness não medida).
- `checkkit`: o mesmo shim do relatório do Floci (`docs/cloudopsbench-viabilidade.md`), agora com clients boto3 apontados para o emulador por `AWS_ENDPOINT_URL`. Não foi validado contra o `checkkit` real.
- Host: bash 3.2. Na varredura completa não havia `terraform`; em 12/12 as 3 tarefas de Terraform foram rodadas de novo com o Terraform 1.15.9 oficial (mesma versão da toolchain do harness, checksum conferido) em `data/tools/`, via `SURVEY_EXTRA_PATH` (`data/cloudopsbench-survey/rerun-terraform.jsonl`). As contagens abaixo já incluem esse rerun.
- Uma primeira tentativa da varredura teve 3 `harness_error` por corrida entre remover o container anterior e subir o novo; corrigi o reset do script (espera a remoção e tenta 3 vezes) e refiz a varredura inteira. Os números abaixo são da execução completa corrigida.

## Resumo

| Resultado | Floci 2.1.0 | AWS Emulator 1.0.1213 |
|---|---|---|
| Cadeia completa OK | 13 | 33 |
| Falha no setup | 23 | 6 |
| Check ainda FAIL após a solução | 5 | 4 |
| Falha na solução de referência | 3 | 1 |
| Check estoura timeout no estado semeado | 1 | 1 |
| **Total** | **45** | **45** |

Cadeia completa: 13/45 (29%) no Floci, 33/45 (73%) no AWS Emulator (30 na varredura completa + 3 de Terraform no rerun).

## Tabela por tarefa

Serviços vêm de `aws <svc>` e `client("<svc>")` nos scripts da tarefa. Causas marcadas como hipótese não foram diagnosticadas até o fim.

| Tarefa | Serviços | Floci | AWS Emulator | Causa no AWS Emulator |
|---|---|---|---|---|
| clean-up-pricing-experiment | athena, iam, s3, s3api, s3control, secretsmanager, sts | falha no setup | falha no setup | S3 Control: o CLI usa `000000000000.127.0.0.1:9297` (host virtual) e não conecta; limitação documentada do emulador |
| consolidate-directory-bucket-into-shared-bucket | s3, s3api | falha no setup | falha no setup | S3 Express: `CreateSession` retorna NoSuchBucket (directory bucket) |
| consolidate-pilot-bucket-into-shared-bucket | s3, s3api | completa | completa | - |
| decommission-analytics-environment | athena, ec2, secretsmanager, sqs, ssm, sts | falha no setup | falha no setup | Athena `CreateWorkGroup` na região secundária: "WorkGroup is already created"; o emulador atende uma região só, então o work group da região primária colide (hipótese a partir do erro e da limitação documentada) |
| decommission-customer-portal | logs, resourcegroupstaggingapi, sns, sqs, wellarchitected | falha no setup | completa | - |
| decommission-data-pipeline | dynamodb, ec2, ecr, kinesis, sqs, sts | falha na solução | completa | - |
| decommission-event-driven-workload | ec2, events, sns, sqs | completa | completa | - |
| delete-decommissioned-s3-buckets | s3, s3api, s3tables | completa | completa | - |
| delete-pilot-ebs-volumes | ec2, rbin | falha no setup | completa | - |
| delete-pilot-images | ec2, iam, sagemaker, sts | falha no setup | completa | - |
| delete-project-acm-certificates | acm | completa | completa | - |
| delete-project-queues | mediaconvert, sqs | falha no setup | completa | - |
| delete-scratch-s3-buckets | s3, s3api | falha no setup | falha no setup | S3 Express: `CreateSession` retorna NoSuchBucket |
| deregister-pilot-machine-images | ec2, rbin | falha no setup | completa | - |
| disable-alarm-actions-for-maintenance | cloudwatch, ec2 | falha no setup | completa | - |
| enable-efs-automatic-backups | ec2, efs | completa | completa | - |
| enable-tagged-eventbridge-rules | ec2, events | completa | completa | - |
| finish-telemetry-archive-cutover | athena, datasync, ec2, firehose, iam, s3, ssm, sts | falha no setup | completa | - |
| fix-cross-vpc-database-connectivity | ec2 | completa | completa | - |
| lower-order-error-alarm-threshold | cloudwatch, iam, scheduler, sts | completa | completa | - |
| promote-lambda-live-alias | lambda, sqs, ssm, sts | falha no setup | completa (rerun com Terraform) | - |
| purge-pilot-data-from-bucket | s3, s3api | completa | completa | - |
| reconnect-tagged-alarms-to-sns-topic | cloudwatch, ec2, sns | falha no setup | check FAIL pós-solução | Check segue FAIL após a solução ("a tagged alarm still has no notify action"); a tarefa semeia alarmes em us-east-1 e us-west-2, e o emulador atende uma região só (hipótese, não confirmada) |
| remove-deleted-role-references | greengrassv2, iam, sts | falha no setup | completa | - |
| remove-external-access-from-resource-policies | kinesis, omics, sns, sqs, sts | falha no setup | falha no setup | `PutS3AccessPolicy` (omics): NotImplemented, "scaffolded but not implemented" |
| repair-batch-settlement-workflow | iam, stepfunctions | check FAIL pós-solução | check FAIL pós-solução | Step Functions: `States.QueryEvaluationError`, expressão JSONata de 9532 bytes acima do limite de 1024 bytes do emulador |
| repair-dynamodb-stream-poison-pill-consumer | dynamodb, iam, lambda, s3api, sts | falha na solução | falha na solução | Lacuna do host: `readarray` (bash 3.2) na solução; além disso o check usa `urlopen` do pacote Lambda e falha com CERTIFICATE_VERIFY_FAILED (CA própria do emulador) |
| repair-evidence-event-routing | events, iam, s3, s3api, sns, sqs, ssm, stepfunctions, sts | falha no setup | completa | - |
| repair-lambda-canary-rollback-guardrail | cloudwatch, codedeploy, deploy, iam, lambda, sts | check FAIL pós-solução | completa | - |
| repair-urgent-order-alert-delivery | sns, sqs, sts | timeout no check antes | timeout no check antes | `check.py` estoura 300 s antes da solução (mesmo sintoma do Floci); causa não diagnosticada |
| repoint-checkout-database-endpoint | ssm | check FAIL pós-solução | completa | - |
| restore-audit-log-relay-coverage | iam, kinesis, logs, sts | falha no setup | completa | - |
| restore-backup-plan-coverage | backup, dynamodb, ec2, efs, iam, s3, sts | falha no setup | falha no setup | Backup `DescribeRegionSettings`: NotImplemented |
| restore-dynamodb-write-autoscaling | application-autoscaling, dynamodb, iam, scheduler | completa | completa | - |
| restore-ecr-image-scan-coverage | ecr, events, sns, sts | falha no setup | check FAIL pós-solução | Check segue FAIL: a tarefa exige a configuração de scan do registro em us-west-2, independente da de us-east-1; emulador de região única (hipótese, não confirmada) |
| restore-encrypted-bucket-read-access | iam, kms, s3, s3api, sts | falha na solução | completa | - |
| restrict-vendor-session-table-access | codebuild, dynamodb, ec2, ecs, glue, iam, s3, sts | falha no setup | completa | - |
| retire-shared-automation-role | codebuild, ec2, events, iam, s3, s3api, scheduler, sqs, ssm, stepfunctions, sts | falha no setup | completa | - |
| revoke-external-access-metrics-collector | serverlessrepo, sns, sts | completa | completa | - |
| revoke-external-access-subsidiary-workspace | serverlessrepo, sns, sts | completa | completa | - |
| revoke-external-access-trial-integration | serverlessrepo, sns, sts | completa | completa | - |
| rotate-exposed-webhook-signing-key | ec2, ecs, iam, secretsmanager, sts | check FAIL pós-solução | completa | - |
| route-meter-exports-to-analytics-table | batch, codebuild, ec2, firehose, glue, iam, lambda, s3 | check FAIL pós-solução | check FAIL pós-solução | Lambda: runtime do emulador sem client `firehose` ("Unknown service: 'firehose'"); o exportador Lambda não entrega |
| tighten-kinesis-resource-policy | kinesis, sts | falha no setup | completa (rerun com Terraform) | - |
| tighten-sqs-redrive-allow-policy | sqs, sts | falha no setup | completa (rerun com Terraform) | - |

## União e diferenças

- União: 33 das 45 tarefas rodam a cadeia completa em pelo menos um backend (as 13 do Floci são todas subconjunto das 33 do AWS Emulator).
- Funcionam no Floci e não no AWS Emulator: nenhuma (0). 
- Funcionam só no AWS Emulator: 17 (entre elas decommission-customer-portal, delete-pilot-ebs-volumes, delete-pilot-images, deregister-pilot-machine-images, disable-alarm-actions-for-maintenance, finish-telemetry-archive-cutover, retire-shared-automation-role, restrict-vendor-session-table-access, repair-lambda-canary-rollback-guardrail, rotate-exposed-webhook-signing-key e repoint-checkout-database-endpoint).
- Mesmo falhando nos dois: 12 tarefas. Causas no AWS Emulator: lacuna do host (`readarray` 1), S3 Express (2), S3 Control (1), Athena em região secundária (1, hipótese), omics e Backup não implementados (2), limite de 1024 bytes de expressão JSONata no Step Functions (1), Lambda sem client `firehose` (1), região única (2, hipótese), `check.py` com timeout (1, sem diagnóstico).

## Conclusão

- Backend recomendado para o D1: AWS Emulator. Cobre 33 de 45 tarefas contra 13 no Floci, sem regressão em nenhuma das 13. Floci só serviria como reserva, sem tarefa exclusiva.
- Lacunas que dependem de nós: as 3 de Terraform já passam (rerun de 12/12). Resta `repair-dynamodb-stream-poison-pill-consumer`: `readarray` exige bash 4+ (o host tem 3.2) e o check usa `urlopen`, que ignora `AWS_CA_BUNDLE`. Dentro da toolchain do harness (Linux, bash 5, com `SSL_CERT_FILE` apontando para a CA do emulador) deve passar; conferir no adaptador. Teto realista de 34.
- Lacunas do emulador: S3 Express e S3 Control, Backup, omics, limite de JSONata, Lambda sem `firehose`, região única (afeta tarefas multi-região). As duas tarefas multi-região com check FAIL e o timeout de `repair-urgent-order-alert-delivery` precisam de diagnóstico antes de serem classificadas.
- Ressalvas: uma execução por tarefa, shim de `checkkit` não validado, reset por container novo (custo de tempo não medido), e a imagem é local e construída do RPM oficial (não há imagem publicada para fixar por digest do registro).

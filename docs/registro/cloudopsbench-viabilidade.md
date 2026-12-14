# Viabilidade do CloudOpsBench no Floci (sem agente)

- Data: 2026-12-12
- CloudOpsBench: commit `1264a5fcaec5547ed1dbaa498046d606de805b46` (clone raso em `data/cloudopsbench/repo`, gitignored), 45 tarefas em `tasks/aws/`.
- Emulador: Floci 2.1.0 (`floci/floci:2.1.0`, container `iac-harness-floci-1`, `docker/compose.yaml`), reiniciado antes de cada tarefa (restart do container mais VPCs default, igual a `FlociExecutor.reset`).
- Script: `scripts/experiments/cloudopsbench_survey.py` (reexecutável; resultados brutos em `data/cloudopsbench-survey/results.jsonl`, uma linha por tarefa, com o rabo da saída de cada etapa; `results-run1.jsonl` é a primeira passada, anterior à correção de `AGENT_WORKSPACE`).
- `checkkit`: o real não é publicado no repositório (só `scripts/fake_checkkit.py`, um stub de testes). Usei um shim próprio (gerado pelo script em `data/cloudopsbench-survey/shim/checkkit.py`) com a mesma semântica do fake (`check` registra e segue; `fail`/`require` param; `ok` falha se houve falha) e clients boto3 apontados para o Floci por `AWS_ENDPOINT_URL`. Limites: não grava `/logs/verifier/checks.json`, `account_id` usa `sts.GetCallerIdentity` do Floci, `region` vem de `AWS_DEFAULT_REGION` (us-east-1); `ck.resource` é só `boto3.resource`. Nenhuma falha observada foi atribuída ao shim, mas ele não foi validado contra o real.
- Ambiente: credenciais dummy `test`/`test`, só o endpoint do Floci, sem `AWS_PROFILE`. `TASK_STATE_DIR` e `AGENT_WORKSPACE` apontam para diretórios temporários por tarefa. Timeout de 300 s por etapa. `aws` CLI 2.43.7 do host, boto3 1.44.23 em venv isolada.
- Cadeia por tarefa: `setup.sh`, `check.py` (esperado FAIL), `solution/solve.sh`, `check.py` (esperado PASS). Uma única execução por tarefa (sem repetição), então flakiness não foi medida.

## Resumo

| Resultado | Tarefas |
|---|---|
| Cadeia completa OK (setup OK, check FAIL antes, PASS depois) | 13 |
| Falha no setup | 23 |
| Check dá erro/timeout no estado semeado | 1 |
| Falha na solução de referência | 3 |
| Check ainda FAIL após a solução | 5 |
| Check passa no estado semeado | 0 |
| **Total** | **45** |

Por causa (as 32 tarefas sem cadeia completa):

| Causa | Tarefas |
|---|---|
| Serviço/API não suportado no Floci | 19 |
| Resposta do Floci diferente da AWS (campo ausente, parse, comportamento) | 8 |
| Runner sem Terraform (lacuna do meu runner, não do Floci) | 3 |
| Lacuna de runner/shim: `readarray` (bash 3.2 do macOS) | 1 |
| A confirmar (provável lacuna do Floci) | 1 |

Observação: a contagem por causa soma 32. A classificação de cada tarefa está na tabela; as causas "resposta diferente" e "a confirmar" são hipóteses a partir do rabo da saída, não diagnósticos completos.

## Tabela por tarefa

Categoria não é derivável: o `task.toml` só tem `keywords`, sem campo de categoria. Serviços vêm de `aws <svc>` e `client("<svc>")` nos scripts da tarefa. Etapa: onde a cadeia parou.

| Tarefa | Serviços | Etapa | Causa |
|---|---|---|---|
| clean-up-pricing-experiment | athena, iam, s3, s3control, secretsmanager | setup | S3 Control: o CLI usa `000000000000.127.0.0.1:4566` (host virtual do access point) e não conecta |
| consolidate-directory-bucket-into-shared-bucket | s3 | setup | S3 Express: `CreateSession` retorna NoSuchBucket (directory bucket) |
| consolidate-pilot-bucket-into-shared-bucket | s3 | completa | - |
| decommission-analytics-environment | athena, ec2, secretsmanager, sqs, ssm | setup | Athena `CreateWorkGroup` cai no roteador S3 ("POST on bucket requires ?delete"): Athena não suportado |
| decommission-customer-portal | logs, resourcegroupstaggingapi, sns, sqs, wellarchitected | setup | `wellarchitected CreateWorkload`: UnknownOperation |
| decommission-data-pipeline | dynamodb, ec2, ecr, kinesis, sqs | solução | ECR `DeleteRepository`: ServerException "Backing registry unreachable" (registry do Floci) |
| decommission-event-driven-workload | ec2, events, sns, sqs | completa | - |
| delete-decommissioned-s3-buckets | s3, s3tables | completa | - |
| delete-pilot-ebs-volumes | ec2, rbin | setup | `rbin CreateRule`: UnknownOperation |
| delete-pilot-images | ec2, iam, sagemaker | setup | EC2 `CreateSnapshot`: UnsupportedOperation |
| delete-project-acm-certificates | acm | completa | - |
| delete-project-queues | mediaconvert, sqs | setup | `mediaconvert DescribeEndpoints`: UnknownOperation |
| delete-scratch-s3-buckets | s3 | setup | S3 Express: `CreateSession` retorna NoSuchBucket |
| deregister-pilot-machine-images | ec2, rbin | setup | EC2 `CreateSnapshot`: UnsupportedOperation |
| disable-alarm-actions-for-maintenance | cloudwatch, ec2 | setup | CloudWatch `PutCompositeAlarm`: UnsupportedOperation |
| enable-efs-automatic-backups | ec2, efs | completa | - |
| enable-tagged-eventbridge-rules | ec2, events | completa | - |
| finish-telemetry-archive-cutover | athena, datasync, ec2, firehose, iam, s3, ssm | setup | Athena `CreateWorkGroup` (mesmo erro de decommission-analytics-environment) |
| fix-cross-vpc-database-connectivity | ec2 | completa | - |
| lower-order-error-alarm-threshold | cloudwatch, iam, scheduler | completa | - |
| promote-lambda-live-alias | lambda, sqs, ssm | setup | `terraform: command not found` no host (também precisa de provider apontado ao Floci) |
| purge-pilot-data-from-bucket | s3 | completa | - |
| reconnect-tagged-alarms-to-sns-topic | cloudwatch, ec2, sns | setup | CloudWatch `PutCompositeAlarm`: UnsupportedOperation |
| remove-deleted-role-references | greengrassv2, iam | setup | `greengrassv2` associação do service role: UnknownOperation (retry por 300 s) |
| remove-external-access-from-resource-policies | kinesis, omics, sns, sqs | setup | `PutResourcePolicy`: UnsupportedOperation (e `omics` ausente) |
| repair-batch-settlement-workflow | iam, stepfunctions | check pós-solução | Check segue FAIL: transforms JSONata dão valores errados após a solução; provável divergência do avaliador JSONata do Floci Step Functions (a confirmar) |
| repair-dynamodb-stream-poison-pill-consumer | dynamodb, iam, lambda, s3 | solução | `solve.sh` usa `readarray` (bash 3.2 do host); além disso o check antes já mostra `Lambda.InitError` (container Lambda não sobe: `SocketException`) |
| repair-evidence-event-routing | events, iam, s3, sns, sqs, ssm, stepfunctions | setup | CLI falha com `'TagResourceResult'`: resposta de `TagResource` fora do formato AWS |
| repair-lambda-canary-rollback-guardrail | cloudwatch, codedeploy, iam, lambda | check pós-solução | Check segue FAIL (alias com peso de roteamento extra, `TreatMissingData`): CodeDeploy/Lambda alias com comportamento divergente, a confirmar |
| repair-urgent-order-alert-delivery | sns, sqs | check antes | `check.py` estoura 300 s: entrega SNS para SQS com filtro/RawMessageDelivery não chega (polling longo); a confirmar |
| repoint-checkout-database-endpoint | ssm | check pós-solução | Label do SSM Parameter Store: `ParameterNotFound` ao resolver `name:label` depois de `label-parameter-version` (o check já falha antes pelo mesmo motivo, então o estado semeado não resolve o label no Floci) |
| restore-audit-log-relay-coverage | iam, kinesis, logs | setup | `logs describe-log-groups` sem `creationTime` (KeyError no setup) |
| restore-backup-plan-coverage | backup, dynamodb, ec2, efs, iam, s3 | setup | `backup DescribeRegionSettings`: UnknownOperation |
| restore-dynamodb-write-autoscaling | application-autoscaling, dynamodb, iam, scheduler | completa | - |
| restore-ecr-image-scan-coverage | ecr, events, sns | setup | ECR `PutImageScanningConfiguration`: UnsupportedOperation |
| restore-encrypted-bucket-read-access | iam, kms, s3 | solução | `solve.sh` chama IAM com `PolicyArn=None` ("Boundary: None"): o Floci provavelmente não devolve o permissions boundary; a confirmar. Exige `AGENT_WORKSPACE` (corrigido no runner) |
| restrict-vendor-session-table-access | codebuild, dynamodb, ec2, ecs, glue, iam, s3 | setup | ECS `CreateService`: "Unable to describe task definition" |
| retire-shared-automation-role | codebuild, ec2, events, iam, s3, scheduler, sqs, ssm, stepfunctions | setup | SSM `CreateMaintenanceWindow`: UnsupportedOperation |
| revoke-external-access-metrics-collector | serverlessrepo, sns | completa | - |
| revoke-external-access-subsidiary-workspace | serverlessrepo, sns | completa | - |
| revoke-external-access-trial-integration | serverlessrepo, sns | completa | - |
| rotate-exposed-webhook-signing-key | ec2, ecs, iam, secretsmanager | check pós-solução | Secrets Manager: o segredo "não retorna valor" após a solução (update de stages/`AWSPREVIOUS` divergente), a confirmar |
| route-meter-exports-to-analytics-table | batch, codebuild, ec2, firehose, glue, iam, lambda, s3 | check pós-solução | Lambda `InitError` (`Failed to start Lambda container: SocketException`): runtime Lambda do Floci não sobe no container |
| tighten-kinesis-resource-policy | kinesis | setup | `terraform: command not found` |
| tighten-sqs-redrive-allow-policy | sqs | setup | `terraform: command not found` |

Nota: a tabela de causas do resumo agrupa assim. Não suportado (19): clean-up-pricing, consolidate-directory, delete-scratch, decommission-analytics, finish-telemetry, decommission-customer-portal, delete-pilot-ebs-volumes, delete-pilot-images, deregister-pilot-machine-images, delete-project-queues, disable-alarm-actions, reconnect-tagged-alarms, remove-deleted-role-references, remove-external-access, restore-backup-plan, restore-ecr-image-scan, retire-shared-automation-role, restrict-vendor-session-table-access, decommission-data-pipeline. Resposta divergente (8): repair-evidence-event-routing, restore-audit-log-relay-coverage, repoint-checkout-database-endpoint, repair-batch-settlement-workflow, repair-lambda-canary-rollback-guardrail, rotate-exposed-webhook-signing-key, route-meter-exports (Lambda), repair-urgent-order-alert-delivery. Sem Terraform (3): promote-lambda, tighten-kinesis, tighten-sqs. Bash 3.2 (1): repair-dynamodb-stream-poison-pill-consumer (que também depende do Lambda). A confirmar (1): restore-encrypted-bucket-read-access.

## Conclusão

- Viabilidade: no Floci 2.1.0, 13 de 45 tarefas (29%) rodam a cadeia completa e discriminam estado semeado de resolvido, o que torna o D1 viável apenas como subconjunto. Esse subconjunto é concentrado em S3, SNS, SQS, EventBridge, EC2/EFS, ACM, CloudWatch, Scheduler e DynamoDB.
- Teto realista: as 3 tarefas Terraform (instalando `terraform`/`tofu` e o override de provider que o harness já gera) e a de `readarray` (bash 4+) não dependem do Floci; com isso o piso passa de 13 para até 17, mas a de `readarray` ainda depende do Lambda. As demais 28 dependem de features que o Floci não tem ou implementa diferente.
- O que elevaria a cobertura: (1) Floci: S3 Express e S3 Control, Athena, SSM Maintenance Windows, EC2 snapshots, composite alarms, Backup, ECR scan config, `PutResourcePolicy`, e Lambda funcional (afeta ao menos 2 tarefas); (2) outro emulador (por exemplo o AWS Emulator citado no registro) para os serviços de cauda (rbin, mediaconvert, omics, greengrassv2, wellarchitected), que é improvável que qualquer emulador cubra; (3) AWS real para as restantes, com custo e o risco já descrito em `docs/componentes.md`.
- Próximos passos: instalar Terraform na imagem/host e repetir as 3 tarefas; rodar com bash 4+; investigar as 8 falhas "resposta divergente" caso a caso (hoje são hipóteses); repetir a varredura 3 vezes para medir flakiness; só depois decidir o conjunto D1 (13 a 17 tarefas) e validar que `check.py` real (o runner com `checkkit` oficial) se comporta como o shim.

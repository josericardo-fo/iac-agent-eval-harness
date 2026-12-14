# Políticas IAM do usuário `iac-harness`

Políticas anexadas ao usuário IAM que o harness usa no backend AWS real (`[sandbox] kind =
"aws"`, ver `docs/design/componentes.md`). Na conta, a política se chama `iac-harness-scoped-v2`; os
arquivos guardam a evolução dela.

- `iac-harness-scoped-v1.json`: primeira versão (só `us-east-1`, travas de custo).
- `iac-harness-scoped-v2.json`: + Lambda, CloudFront, caches, roles `iac-harness-*`.
- `iac-harness-scoped-v2.1.json`: + Kinesis Video e MFA virtual.
- `iac-harness-scoped-v2.2.json`: + SSM, EC2 em `us-west-2` (usada no E13, ver o registro).

O `run_config.json` não grava qual política estava anexada em cada run.

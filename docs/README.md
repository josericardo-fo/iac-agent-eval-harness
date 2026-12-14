# Documentação

Organizada em 14/12/2026 (fase 4 do [plano de refatoração](plano-refatoracao.md)). Os resultados
registrados valem para a tag `v1.0.0`, não para o `HEAD`.

## design/: como o framework funciona (vivo)

| Doc | Assunto |
|---|---|
| [framework.md](design/framework.md) | arquitetura, método e mapa da CLI |
| [componentes.md](design/componentes.md) | usuário simulado, juízes, backends, sweep da AWS real |
| [tarefas.md](design/tarefas.md) | formato de task e como criar uma |
| [datasets.md](design/datasets.md) | datasets em uso (inclusive CloudOpsBench) e candidatos |
| [guia-decisao.md](design/guia-decisao.md) | Terraform, AWS CLI ou boto3, e quando usar o toolkit |
| [literatura-2026.md](design/literatura-2026.md) | trabalhos recentes sobre perguntar e acionar skills |
| [pesquisa-direcoes-2026-12.md](design/pesquisa-direcoes-2026-12.md) | direções de pesquisa atuais |

## registro/: o que foi decidido e medido (texto datado, não se reescreve)

| Doc | Assunto |
|---|---|
| [registro-metodologico.md](registro/registro-metodologico.md) | decisões de método, pré-registros e resultados (E1–E19) |
| [protocolo.md](registro/protocolo.md) | protocolo experimental v3 (MVP não rodado) |
| [triagem-experimentos.md](registro/triagem-experimentos.md) | o que manter, refazer ou descartar |
| [casos-reais.md](registro/casos-reais.md) | casos reais do E13 |
| [selecao-tarefas-modalidades.md](registro/selecao-tarefas-modalidades.md) | sorteio das tarefas de modalidades |
| [regras-achados.md](registro/regras-achados.md) | regras do toolkit × achados |
| [cloudopsbench-viabilidade.md](registro/cloudopsbench-viabilidade.md) | CloudOpsBench no Floci, sem agente |
| [cloudopsbench-aws-emulator.md](registro/cloudopsbench-aws-emulator.md) | CloudOpsBench no AWS Emulator, sem agente |

## arquivo/: planos, agendas e rascunhos encerrados

[plano-framework.md](arquivo/plano-framework.md),
[agenda-experimentos-toolkit.md](arquivo/agenda-experimentos-toolkit.md),
[desenho-modalidades.md](arquivo/desenho-modalidades.md), [pesquisa.md](arquivo/pesquisa.md),
[auditoria-registro.md](arquivo/auditoria-registro.md),
[ideia-demo-animada.md](arquivo/ideia-demo-animada.md),
[plano-demo-animada.md](arquivo/plano-demo-animada.md).

## Caminhos antigos

Os docs de registro e de arquivo citam caminhos anteriores a 14/12/2026 e não foram reescritos.
Como ler: `docs/<nome>.md` está hoje numa das pastas acima, com o mesmo nome;
`src/iac_harness/modalities/tasks/` é `tasks/`; `src/iac_harness/modalities/` é
`src/iac_harness/task/`; `src/iac_harness/modalities/selection*.json` está em `configs/`;
`scripts/analysis/` é `analysis/`. Na tag `v1.0.0` os caminhos antigos valem como escritos.

Também aqui: [iam/](iam/README.md), políticas IAM da AWS real.

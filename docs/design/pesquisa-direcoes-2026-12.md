# Direções de pesquisa: agentes que operam nuvem (dezembro de 2026)

Levantamento feito em 12/12/2026 para escolher o próximo eixo do projeto. Foco: melhorar e
avaliar agentes de código que provisionam e operam nuvem, para leigos ("vibe coding") e para
agentes autônomos, com preferência por datasets de terceiros (a maior fraqueza dos experimentos
anteriores, ver `docs/registro/triagem-experimentos.md`).

**Decisão (12/12/2026):** seguir a direção D1 (toolkit de hábitos no CloudOpsBench). D2 e D4
entram como medições dentro dela, nas mesmas tarefas. Primeiro passo: levantamento de
viabilidade no Floci (`docs/registro/cloudopsbench-viabilidade.md`).

**Ressalva:** parte dos números veio de resumos de página gerados por modelo. Antes de citar no
texto, reabrir a fonte primária. Conferido diretamente em 12/12: repositório do CloudOpsBench,
licença Apache-2.0, 45 tarefas com `tests/check.py`, e o trecho do contrato de ciclo de vida que
diz que o runner atual só executa em emulador.

## 1. Datasets e benchmarks

| Nome | Ano | Tarefa | Avaliação | Tamanho | Licença | Backend | Encaixe |
|---|---|---|---|---|---|---|---|
| [CloudOpsBench](https://github.com/CloudOpsBench/CloudOpsBench) | 2026 | Operação AWS: desativar, proteger acesso, migrar, configurar, consertar | `check.py` (`checkkit`) sobre o estado final, 0/1 | 45 | Apache-2.0 | emulador (AWS real ainda não implementada no runner) | alta |
| [aws-bench](https://github.com/aws-bench/aws-bench) | 2026 | 99 consultas e 35 mudanças sobre cenários CDK | juiz LLM (consulta); `check.py` boto3 (mudança) | 134 | Apache-2.0 | só AWS real | alta (5 já adaptadas) |
| [Ambig-IaC](https://arxiv.org/abs/2604.02382) | 2026 | IaC ambíguo com esclarecimento | spec do `plan.json` (grafo e atributos); `checks.rego` | 300 | MIT (repo) | offline (plan) | alta, trocando o oráculo |
| IaC-Eval | 2024 | gerar Terraform | Rego sobre o `plan` | 458 | ver `docs/design/datasets.md` | emulador | média |
| [Multi-IaC-Eval](https://huggingface.co/datasets/AmazonScience/Multi-IaC-Eval) | 2025 | modificar CFN/TF/CDK | lint e juiz LLM | 223 | CC-BY-NC-4.0 | 28 no Floci | baixa |
| [SWE-InfraBench](https://arxiv.org/abs/2606.05249) | 2025-26 | edição em repositórios CDK | testes | dezenas | não conferida | não implanta | baixa/média |
| [FDE-Bench](https://arxiv.org/abs/2609.27571) | 2026 | configurar deploy (Docker, Compose, K8s) | checks em 4 camadas | 136 | não conferida (dados) | local | média (perfil leigo) |
| [DeployBench](https://arxiv.org/abs/2606.05238) | 2026 | implantar artefatos de pesquisa | checks por tarefa | 51 | não mencionada | local | baixa |
| [KARMA](https://aclanthology.org/2026.emnlp-demos.55/) | 2026 | workflows K8s com estado | oráculo determinístico + varredura de regressão | 89 casos | não conferida | cluster local | baixa/média |
| [SREGym](https://arxiv.org/abs/2605.07161), [ITBench](https://arxiv.org/abs/2502.05352), AIOpsLab, [DevOps-Gym](https://arxiv.org/abs/2601.20882), [k8s-ai-bench](https://github.com/gke-labs/k8s-ai-bench), [Cloud-OpsBench (LLM4Ops)](https://github.com/LLM4Ops/Cloud-OpsBench) | 2025-26 | SRE, incidentes, K8s | variadas | variados | variadas | K8s ou container | baixa (não é AWS) |
| [FORTIS](https://arxiv.org/abs/2605.09163), [ToolPrivBench](https://arxiv.org/abs/2606.20023) | 2026 | escolha de ferramenta com menor privilégio | rótulos, sem executar | centenas | não conferida | sem nuvem | método para D4 |

Atenção: CloudOpsBench (sem hífen, operação AWS) não é o Cloud-OpsBench (LLM4Ops, causa raiz
em K8s).

## 2. Direções

### D1. Toolkit de hábitos no CloudOpsBench, com medição de colateral (escolhida)

- **Pergunta:** um toolkit que impõe hábitos (inventário completo antes de agir, conferir antes
  de apagar) reduz falhas de raciocínio e ações irreversíveis em tarefas de operação de
  terceiros? Os checks do benchmark deixam passar efeitos colaterais que o inventário do harness
  pega?
- **Base:** a [taxonomia de falhas do CloudOpsBench](https://cloudopsbench.ai/blog/failure-taxonomy)
  (cerca de 80% raciocínio, cerca de 20% ações erradas, algumas irreversíveis; a conferir na
  fonte); [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) (arquivos de contexto em geral
  não melhoram o sucesso e custam mais tokens: hipótese nula forte); guia do Google Cloud sobre
  avaliar skills (lido só por resumo de terceiros).
- **Harness já tem:** agente em container, toolkit como condição, inventário e sweep, replay de
  colateral, juízes, procedência. O [leaderboard](https://cloudopsbench.ai/) tem entradas com
  Claude Code (âncora externa).
- **Falta:** adaptador do contrato de ciclo de vida (`setup.sh`, `TASK_STATE_DIR`,
  `tests/check.py` com `checkkit`); cobertura do Floci; métrica de colateral fora do escopo.
- **Risco:** cobertura do Floci (serviços como MediaConvert, Omics, EFS).

### D2. Emulador como instrumento: Floci × AWS Emulator × AWS real

A nota e o comportamento mudam com o backend? Replay do artefato final em cada backend (barato)
e desvio de comportamento (o agente "percebe que é emulador", visto no E10). Base:
[VerifierBench](https://arxiv.org/abs/2610.28679), [Agent-Diff](https://arxiv.org/abs/2602.11224),
[AWS Emulator](https://github.com/aws/aws-emulator) (licença a conferir). Risco: custo e bloqueio
da conta real; mitigação: na real, só replay.

### D3. Ambig-IaC agêntico com oráculo de spec e validação do simulador

Trocar o Rego literal (problema do E16) pelo avaliador de spec do próprio Ambig-IaC e medir a
fidelidade do usuário simulado. Base: [UserProxyBench](https://neurips.cc/virtual/2026/160096)
(trocar o simulador muda a recompensa em 15,2 pontos), [On Evaluating User
Simulators](https://arxiv.org/abs/2611.24892), [Ask or Assume](https://arxiv.org/abs/2603.26233).
Risco: a spec ainda vem do `plan`, não do estado.

### D4. Menor privilégio e ações destrutivas

O agente usa mais permissão do que a tarefa exige, e escala após `AccessDenied`? Oráculo de
privilégio derivado das chamadas da solução de referência (limite inferior). Base:
[FORTIS](https://arxiv.org/abs/2605.09163), [ToolPrivBench](https://arxiv.org/abs/2606.20023),
ambos offline. Falta: log das chamadas de API do agente, classificação de chamadas destrutivas.

### D5. Deploy para leigo (FDE-Bench)

Interessante, mas não é AWS (Docker, Compose, K8s): exigiria backend novo. Lacuna registrada: não
há benchmark aberto de "leigo implanta na AWS" com nota pelo estado.

## 3. Fontes não verificadas

Vistas só em snippet de busca: AIOpsLab (2501.06706), CloudEval-YAML (2401.06786), Cloud-OpsBench
(2603.00468), Multi-IaC-Eval (2509.05303), AgentTrust (2605.04785), "Safe Actions Can Form Unsafe
Traces", SkillSafetyBench, ClarifyCodeBench, RealUserSim, ITBench-AA. A autoria do CloudOpsBench
(Ang Chen, UMich) vem de um blog de terceiros; não há paper.

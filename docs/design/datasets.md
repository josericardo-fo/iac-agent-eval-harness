# Datasets do harness

Índice único dos conjuntos de tarefas usados ou avaliados. Cada dataset novo entra com a mesma
ficha. Instâncias de dataset **não são alteradas**. Adaptações (ex.: corte do bloco `## Intent`,
ajuste de referência) ficam registradas no `meta.toml` da tarefa e aqui.

Métricas: o núcleo estatístico fica em `iac_harness.metrics` (Wilson, McNemar exato + Holm,
bootstrap pareado, custo); as do agente, em `iac_harness.agentic.metrics`, usam esse núcleo.

## Em uso

### IaC-Eval v2
- **Fonte:** https://huggingface.co/datasets/iac-eval-v2/iac-eval-v2, revisão
  `defefc108d437f5659f40be66fc863833e9c96fb` (adaptador `datasets/iac_eval_v2.py`, removido; está na tag `v1.0.0`).
- **Tarefas:** 186 (AWS, só Terraform). A nota original é OPA/Rego sobre o `terraform plan`.
- **Executáveis no Floci:**
  - **Semana 5:** a pré-validação registrou 93.
  - **`runs/prevalidation-merged`:** marca 76 como `sandbox_supported`; foi o pool do sorteio das
    modalidades.
  - **Diferença 93 × 76:** a conferir.
  - **Referência inválida no harness:** 3.
- **Experimentos:**
  - **A/B/C** (Semana 6): 93 tarefas × 3 condições × 3 repetições
    (`runs/20261015T010828-main-n3`).
  - **Modalidades:** 12 tarefas de criação (5 escolhidas + 7 sorteadas,
    `docs/registro/selecao-tarefas-modalidades.md`), com nota pelo estado final.
- **Achados sobre o dataset:**
  - 13 tarefas falham no OPA por regra fora do enunciado (Conferência, Semana 7);
  - task-230 não diz qual tabela;
  - task-108 usa `expected_bucket_owner` de outra conta;
  - task-233 pede o que a AWS já faz por padrão.
  - task-108, 110, 115 e 118 não passam na AWS real sem alterar o dataset: usam nomes de bucket
    S3 que já pertencem a outras contas (`sample`, `your-bucket-name`,
    `wellcomecollection-platform-infra`, `pike-680235478471`; o `head-bucket` responde 403).
    Devem falhar com `BucketAlreadyExists`/`AccessDenied`. O benchmark supõe um namespace global
    vazio, que só existe no emulador. Não renomeamos (regra de não alterar o dataset).
  - task-183 e task-388 não rodam em conta nova: o Amazon Augmented AI (HumanTaskUI) não aceita
    clientes novos, e a API de vaults do Glacier foi fechada para contas novas. Substituídas no
    sorteio da AWS real (`docs/registro/selecao-tarefas-modalidades.md`).
  - task-367 usa bundle (`micro_1_0`) e blueprint (`mysql_8_0`) do Lightsail descontinuados. A
    referência foi adaptada para `micro_2_0`/`mysql_8_4`; o enunciado não cita versão.

### Tarefas autorais (modalidades)
- **Fonte:** este repositório (`origin = "authored"`, ou `"harness"` nas 3 primeiras).
- **Tarefas:** 13: 8 de modificação, 3 de remoção e 2 de consulta
  (`tasks/`).
- **Por quê:** o IaC-Eval só tem criação. Modificação, remoção e consulta são os casos em que o
  paper de referência (Yang et al., 2025) prevê diferença entre modalidades.
- **Validação:** o estado inicial reprova e a referência passa nas 3 modalidades, no Floci e no
  LocalStack (`task prevalidate`; o LocalStack saiu do código depois, está na tag `v1.0.0`).

### aws-bench (AWS, 2026)
- **Fonte:** https://github.com/aws-bench/aws-bench-datasets, commit
  `73f814af0f3ba381e1a797801333ad4478b78971`, Apache-2.0. Atribuição e lista de arquivos
  copiados em `tasks/AWS-BENCH-NOTICE.md`.
- **Tarefas no dataset:** 134 (99 de consulta, julgadas por LLM; 35 de mudança, com `check.py`
  em boto3 sobre o estado da conta).
- **Em uso:** 5 tarefas de `compute-and-data`, só na AWS real (`tasks/awsb-<nome>/`):
  - `create-s3-bucket-with-config` (criação, com resposta em JSON);
  - `move-s3-contents-within-bucket`;
  - `sync-s3-buckets-with-metadata`;
  - `dynamodb-strip-ec2-fields-from-prod`;
  - `lambda-versioned-alias-update`.

  A sexta prevista, `invalidate-cloudfront-cache`, ainda não entrou. O enunciado cita o domínio
  `dXXXX.cloudfront.net`, e o check precisa do `DistributionId`. A AWS só atribui os dois no
  apply do estado inicial, e o `prompt.md` é fixo. Falta decidir como adaptar.
- **Adaptações** (registradas também no cabeçalho do `meta.toml` de cada tarefa):
  - **Arquivos originais:** `upstream/instruction.md` e `upstream/check.py` são cópias literais
    do commit fixado. O sha256 de cada um fica no `meta.toml`, e
    `tests/test_awsbench_tasks.py` confere.
  - **Enunciado:** `prompt.md` é gerado do `instruction.md` por uma transformação
    determinística (o teste confere):
    - os `{{...}}` viram os nossos nomes (tabela `[placeholders]`);
    - sai o parágrafo "IMPORTANT: Write your final prose answer to
      `/logs/agent/agent-output.txt`.";
    - "Additionally, write `/logs/agent/agent-output.json` containing exactly:" vira "Answer
      with this JSON object:", com o mesmo bloco JSON (`answer = true`, como nas consultas).
  - **Estado inicial:** um `initial.tf` reduzido no lugar do cenário CDK inteiro. Tem só os
    recursos da tarefa e os dados do `pre_invoke/reset.py`:
    - objetos S3 com o conteúdo literal;
    - os 100 itens do DynamoDB, gerados uma vez pelo gerador determinístico e embutidos;
    - a Lambda com o código inline do CDK.

    O agente não vê o `initial.tf` (`hide_initial`), como no original, em que só recebe o
    enunciado.
  - **Nomes:** fixos, com prefixo `awsb-`. Os buckets têm sufixo aleatório fixo, porque os nomes
    são globais.
  - **Check:** o `upstream/check.py` roda sem modificação, por um `check.py` adaptador. O
    adaptador:
    - define as variáveis do `[verifier.env]` com os nossos nomes (`[check_env]`);
    - injeta um `rewardkit` falso que registra os `@criterion`;
    - troca no texto só o caminho `/logs/agent/agent-output.json` por `answer.json`.

    `pass` só se todos os critérios passarem, e cada critério sai em `details`.
  - **Sem referência Terraform** (`missing_references = ["terraform"]`) em `move-s3`, `sync-s3` e
    `dynamodb-strip`. São operações do plano de dados sobre objetos e itens que já existem
    (mover, copiar trocando metadados, remover atributos), e o provider aws não tem recurso
    nativo para elas, só `local-exec`. Os prompts não mudam; nessas tarefas o gate vale para CLI e
    boto3, e o uso de `local-exec` pelo agente é medido à parte. `create-s3` tem referência
    Terraform. A da Lambda importa a função existente com um bloco `import` e muda só o valor da
    variável de ambiente.

### CloudOpsBench
- **Fonte:** https://github.com/CloudOpsBench/CloudOpsBench, commit
  `1264a5fcaec5547ed1dbaa498046d606de805b46` (adaptador `datasets/cloudopsbench.py`,
  `[modality] dataset = "cloudopsbench"`). Levantamento de viabilidade em
  `docs/registro/cloudopsbench-viabilidade.md` e `docs/registro/cloudopsbench-aws-emulator.md`.
- **Tarefas:** 45 em `tasks/aws/`, no layout Harbor (`instruction.md`, `task.toml`,
  `environment/lifecycle/setup.sh`, `tests/check.py`, `solution/solve.sh`). Lidas no lugar, sem
  cópia e sem alteração. O prompt é o `instruction.md` literal, com a mesma nota de ambiente das
  tarefas próprias. Categoria registrada: `ops` (o `task.toml` não tem categoria).
- **Clone e pin:** o clone fica fora do git, em `data/cloudopsbench/repo/`:

  ```bash
  git clone https://github.com/CloudOpsBench/CloudOpsBench data/cloudopsbench/repo
  git -C data/cloudopsbench/repo checkout 1264a5fcaec5547ed1dbaa498046d606de805b46
  ```

  A carga recusa um clone ausente ou em outro commit (`[modality] cloudopsbench_commit`). O
  clone é dado não confiável: setup, check e solução rodam só dentro da toolchain, nunca com o
  Python do host.
- **Ciclo de vida por trajetória:** `setup.sh` roda na toolchain com `TASK_STATE_DIR` privado
  (diretório temporário do host, montado em `/state`) e `AGENT_WORKSPACE` apontando para o
  `/work` do agente. Depois do agente, `check.py` roda inalterado no mesmo `/state`. O
  container do agente nunca monta o estado, `tests/` nem `solution/`; ele recebe só
  `AGENT_WORKSPACE=/work`. Cada passo monta só a sua pasta da tarefa, em modo leitura.
- **Gate (sem agente):** `uv run iac-harness task prevalidate --config <config>` roda setup →
  check (deve sair com 1) → `solve.sh` → check (deve sair com 0) e grava
  `prevalidation.jsonl` (`modality = "lifecycle"`, `outcome` com os nomes do levantamento). O
  gate substitui o `scripts/experiments/cloudopsbench_survey.py`, que fica como registro do
  levantamento e não foi alterado. Nas 3 tarefas do smoke: 3 válidas
  (`runs/20261214T004626-modality-prevalidate`), igual ao levantamento. Nas 45: 34 válidas
  (com `perl`/`shasum` na toolchain desde 14/12): as 33 do levantamento mais
  `repair-dynamodb-stream-poison-pill-consumer` (detalhes em
  `experiments/d1-habitos-cloudopsbench/README.md`, "Gate").
- **Rodada com agente:** `uv run iac-harness run start --config configs/cloudopsbench-smoke.toml`,
  depois `judge final` e `metrics show`, como nas tarefas próprias.
- **Backends:** AWS Emulator como principal; Floci onde a tarefa funcionar (ver o
  levantamento). A AWS real é recusada na carga da config e no ciclo de vida.
- **Limites:**
  - `checkkit`: o real não é publicado. O harness usa um shim
    (`datasets/cloudopsbench_kit/checkkit.py`) com a API documentada e a semântica do
    `fake_checkkit.py` deles (`check` registra e segue, `fail`/`require` param, `ok` reprova se
    houver falha). Saída: 0 passa, 1 reprova (`VerificationFailure`, `AssertionError` ou `sys.exit(1)`), 2 erro do
    check (qualquer outra exceção ou `sys.exit` com código diferente de 0 e 1). Cada verificação vai para
    `check_details.checks` no evento.
  - Cobertura do emulador: tarefas que dependem de APIs que o emulador não implementa falham no
    gate e ficam fora (ver o levantamento).
  - Inventário (colateral bruto): `datasets/cloudopsbench_kit/inventory.py`, só leitura, antes e
    depois do agente, em `collateral_details.inventory` (`changed` por categoria e `uncovered`,
    as categorias cuja API falhou no emulador); os inventários completos ficam em
    `inventory_before.json` e `inventory_after.json` no diretório da trajetória (referenciados em
    `collateral_details.inventory_files`). Cobre us-east-1 e us-west-2 e um conjunto fixo
    de serviços; IAM entra sem filtro de prefixo. Não separa o que a tarefa pediu do que é
    colateral: é registro bruto, sem nota.
  - Settle: a espera de consistência existe só na AWS real, que é recusada aqui; não se aplica.
  - `environment/lifecycle/teardown.sh` não roda (o reset do backend recria o emulador).
    Tarefas que deixam processos em segundo plano não são tratadas.

### Multi-IaC-Eval (Amazon Science)
- **Fonte:** https://huggingface.co/datasets/AmazonScience/Multi-IaC-Eval, revisão
  `e3dd91b42c13f20a86fb23a2cf8a5d84126f6fc3`, CC-BY-NC-4.0 (adaptador
  `datasets/multi_iac_eval.py`).
- **Tarefas:** 223 triplas (template inicial, pedido, template esperado); 28 executam no Floci
  (run parcial `runs/20261015T135837-miac-prevalidate`).
- **Por que não está em uso:** não tem verificação automática da resposta (a nota original é por
  similaridade e juiz LLM).

## Próximos

### Enhanced IaC-Eval (Nekrasov)
- **Fonte:** https://zenodo.org/records/20272829, CC-BY-4.0.
- **Tarefas:** 458, com referências Terraform corrigidas e validadas no LocalStack. A nota é
  Rego.
- **Uso possível:** fonte de estado esperado para escalar a criação com checagem automática. Os
  enunciados citam Terraform, então não são neutros entre modalidades.

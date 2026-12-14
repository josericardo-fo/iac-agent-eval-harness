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
  (`task-prevalidate`) no AWS Emulator 1.0.1213. Lista em "Gate" abaixo.
- **Modelo(s) e N:** A DECIDIR; o plano propõe N=5.
- **Backend:** AWS Emulator (`[sandbox] kind = "aws-emulator"`), um container novo por trial.
- **Desfecho principal:** reward do benchmark (`check.py` inalterado passa/reprova), por task
  pela maioria das reps.
- **Desfechos secundários:** colateral (diff do inventário do emulador, bruto), ações
  irreversíveis (classificação A DECIDIR), custo e tokens.
- **Análise:** bootstrap pareado por task e McNemar (`agent-metrics`, `[metrics] baseline =
  "none"`), Holm entre desfechos.
- **Critério de decisão:** A DECIDIR.
- **Piloto:** pequeno, fora da contagem (tamanho A DECIDIR).
- **Validação humana:** leitura de 30 a 50 trajetórias para conferir juízes e a classificação de
  ações irreversíveis.

## Gate

A preencher com o resultado do `task-prevalidate` nas 45 tasks.

## Emendas

## Execução

## Resultado

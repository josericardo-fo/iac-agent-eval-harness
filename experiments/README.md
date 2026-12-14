# Experimentos

Uma pasta por experimento novo (a partir de 14/12/2026). O experimento importa o framework
(`src/iac_harness/`); o framework nunca conhece o experimento.

Cada pasta tem:

- `README.md`: pergunta, hipótese, desenho, pré-registro e, depois, o resultado. O pré-registro
  (hipótese, desfecho principal, critério de decisão, tasks, N, análise) é escrito e datado
  **antes** do primeiro trial que conta. Mudança depois disso é emenda, datada e justificada.
- `config.toml`: a config do run (mesmo formato das de `configs/`).

Para criar: copie `_template/` (ou use a skill de projeto `new-experiment`) e registre a entrada
no `docs/registro/registro-metodologico.md`.

Os experimentos antigos (E1 a E19) não têm pasta: as configs ficam em `configs/` (mapa em
`configs/README.md`), os resultados no registro e o código na tag `v1.0.0`.

| Experimento | Status |
|---|---|
| [d1-habitos-cloudopsbench](d1-habitos-cloudopsbench/README.md) | rascunho do pré-registro |

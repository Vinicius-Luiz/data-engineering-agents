# Resultados: sql-review

Histórico de execuções da skill `eval-skills` sobre esta pasta. Entradas novas no topo.

## 2026-12-01 · v2 (skills) · baseline pendente

A v2 ainda não tem baseline com LLM. Quem escreveu as skills conhece o gabarito, então o resultado seria contaminado. Rode numa sessão nova: "use a skill eval-skills em sql-review".

Parte determinística (`pytest`, itens com `rule`): **12/12 casos OK**.

## 2026-11-28 · v1 (Python + DeepSeek `deepseek-chat`) · referência

| Modo | Casos | Recall | Falsos positivos | Extras | Tokens |
|---|---|---|---|---|---|
| só regras | 12/12 | 8/8 | 0 | 0 | 0 |
| workflow | 12/12 | 12/12 | 0 | 6 | ~20 mil |
| agent | 12/12 | 13/13 | 0 | 8 | ~58 mil |

A meta da v2 é igualar este placar sem usar chave de API.

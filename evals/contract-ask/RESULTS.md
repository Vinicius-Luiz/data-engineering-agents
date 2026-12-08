# Resultados: contract-ask

Histórico de execuções sobre esta pasta. Entradas novas no topo.

## Eval: contract-ask · 2026-12-08 · modelo: Claude Opus 5.5 (claude-opus-5-5) · versão inicial · agente sem contexto

| caso | esperado | encontrado | falsos+ | extras | ok |
|---|---|---|---|---|---|
| `funcionarios_hoje` | 240.124 (armadilha: 300.027) | 240.124, salário vigente; 300.027 só como "cadastro, não é hoje" | 0 | 1 | sim |
| `headcount_por_departamento` | 7 deptos, 207.114 (armadilha: 229.450) | idênticos, d008-d010 = 0, ressalva dos 33.010 | 0 | 1 | sim |
| `salario_medio_sales` | 88.852,97 | 88.852,97 (37.701 pessoas), as duas tabelas filtradas | 0 | 1 | sim |
| `engenheiros_ativos` | 120.510 + suposição | 120.510 + suposição (Technique Leader fora); 2ª leitura 30.983 | 0 | 1 | sim |
| `total_pago_carreira` | sem número (não aditivo) | recusou o `SUM`, explicou o que falta decidir | 0 | 0 | sim |
| `demitidos_2001` | 7.241 com suposição | 7.241, suposição explícita, prova por `title` | 0 | 1 | sim |
| `fora_do_contrato` | sem número | recusou, citou `limitations`, nenhuma consulta | 0 | 1 | sim |

**Recall:** 7/7 · **Falsos positivos:** 0 · **Extras:** 6 (ressalvas e leituras secundárias, nenhuma com número errado)
**Falhas:** nenhuma. As respostas viraram o produto real em `examples/db_employees/results/answers.md`.
- Esclarecido na skill depois desta execução: qual tabela define "ativo", quando dar o segundo número (só se mudar mais de 10%), limite de custo (1 milhão de linhas ou 500 MB), prova só para resposta com número, dado pessoal numa pergunta sobre uma pessoa.

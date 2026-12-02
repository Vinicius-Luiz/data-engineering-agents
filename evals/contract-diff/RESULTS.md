# Resultados: contract-diff

Histórico de execuções sobre esta pasta. Entradas novas no topo.

## 2026-12-02 · versão inicial da skill

| caso | veredito esperado | obtido | itens esperados | encontrados | versão |
|---|---|---|---|---|---|
| `proposta_db_employees` | QUEBRA | QUEBRA | 7 | **7** | detectado: deveria ser 0.2.0 |

**Ressalva:** quem executou o diff também montou a proposta e conhecia o gabarito. Confirme numa sessão nova. A comparação estrutural (o que mudou) foi conferida mecanicamente; a classificação e o impacto são o julgamento que a skill orienta.

### Relatório gerado (exemplo real da saída da skill)

## Contract diff: db_employees · v0.1.0 → v0.1.1
**Veredito: QUEBRA** · versão: **deveria ser 0.2.0** (há quebras; antes de 1.0.0, quebra pede minor, não patch)

### 🔴 Quebras
| tabela.coluna | mudança | consumidores afetados |
|---|---|---|
| `salary.amount` | Removida. Parece **renome** para `annual_amount` (mesma tabela, mesmo tipo) | `department_headcount_salary.sql:7`, `department_salary_benchmark.sql:10,17-20`, `employee_total_compensation.sql:8`, `salary_trend_2000_2009.sql:7-10`, e `salary_full_extract.sql:4` (via `SELECT *`: a coluna da carga do DW muda de nome) |
| `salary` · regra `salario_sem_sobreposicao` | Removida: o contrato deixa de garantir que os períodos salariais não se sobrepõem | Quem soma períodos: `employee_total_compensation.sql`, `salary_trend_2000_2009.sql` |
| `salary.annual_amount` · regra `salario_positivo` | **Incoerência interna:** a regra foi movida para a coluna nova, mas o SQL dela ainda consulta `amount`. No banco novo, ela daria erro | O próprio `contract-check` |

### 🟡 Atenção
| tabela.coluna | mudança | consumidores afetados |
|---|---|---|
| `department.dept_name` | `maxLength` 40 → 60 | `department_headcount_salary.sql:5,13` e `department_salary_benchmark.sql:15,24` leem a coluna. Só é problema se algum destino tiver limite de 40 |

### 🟢 Compatíveis
- `employee.email`: coluna nova, opcional (`classification: restricted`).
- `title.to_date`: `required` false → true (garantia mais forte).

### ⚪ Documentação
- `employee`: descrição reescrita.

**Antes de publicar:** não renomeie direto. Adicione `annual_amount`, mantenha `amount` com `deprecated: true` por um ciclo, avise os donos das 5 queries, corrija o SQL da regra `salario_positivo`, explique por que a regra de sobreposição saiu, e publique como **0.2.0**.

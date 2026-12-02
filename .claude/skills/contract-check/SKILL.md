---
name: contract-check
description: Verifica se um banco PostgreSQL ou SQL Server cumpre o seu contrato ODCS (examples/<banco>/contract.odcs.yaml) - schema drift (tabelas, colunas, tipos, nulidade, chaves, FKs) e regras de qualidade - e responde com o veredito de conformidade. Use quando o usuário pedir para validar, auditar ou monitorar um contrato, ou antes de promover um contrato a active.
---

# contract-check

O contrato diz o que se promete; este check mede se a promessa está sendo cumprida **agora**. Toda comparação é feita **pelo banco** (consultas via `tools/db.ps1`), não de cabeça: o agente monta as consultas a partir do YAML e só interpreta as diferenças que elas devolvem.

## 1. Leia o contrato

Leia `examples/<banco>/contract.odcs.yaml`. Anote, por tabela (`physicalName`): colunas com `logicalType`, `required`, `logicalTypeOptions.maxLength`, `primaryKey`, `unique`, `relationships` (e se têm `origem: inferido`), e as regras de `quality` (do objeto e das propriedades).

## 2. Schema drift: colunas (uma consulta por banco)

Monte a lista `esperado` com **todas** as colunas do contrato: `(tabela, coluna, obrigatória, tipo lógico, maxLength ou NULL)`. A consulta devolve **só as diferenças**.

**PostgreSQL**
```sql
WITH esperado(tabela, coluna, obrigatoria, tipo, tamanho) AS (VALUES
    ('employees.salary', 'amount', true, 'integer', NULL::int)
  -- , (...) uma linha por coluna do contrato
),
real AS (
  SELECT c.table_schema || '.' || c.table_name AS tabela, c.column_name AS coluna, c.is_nullable = 'NO' AS obrigatoria,
         CASE WHEN c.data_type IN ('smallint', 'integer', 'bigint') THEN 'integer'
              WHEN c.data_type IN ('numeric', 'real', 'double precision', 'money') THEN 'number'
              WHEN c.data_type = 'date' THEN 'date'
              WHEN c.data_type LIKE 'timestamp%' THEN 'timestamp'
              WHEN c.data_type LIKE 'time%' THEN 'time'
              WHEN c.data_type = 'boolean' THEN 'boolean'
              WHEN c.data_type = 'ARRAY' THEN 'array'
              ELSE 'string' END AS tipo,
         c.character_maximum_length AS tamanho
    FROM information_schema.columns c
   WHERE c.table_schema || '.' || c.table_name IN (SELECT DISTINCT tabela FROM esperado)
)
SELECT COALESCE(e.tabela, r.tabela) AS tabela, COALESCE(e.coluna, r.coluna) AS coluna,
       CASE WHEN r.coluna IS NULL THEN 'COLUNA_REMOVIDA'
            WHEN e.coluna IS NULL THEN 'COLUNA_NOVA'
            WHEN e.tipo <> r.tipo THEN 'TIPO_MUDOU: ' || e.tipo || ' -> ' || r.tipo
            WHEN e.obrigatoria AND NOT r.obrigatoria THEN 'FICOU_NULLABLE'
            WHEN NOT e.obrigatoria AND r.obrigatoria THEN 'FICOU_NOT_NULL'
            ELSE 'TAMANHO_MUDOU: ' || e.tamanho || ' -> ' || r.tamanho END AS mudanca
  FROM esperado e FULL JOIN real r ON r.tabela = e.tabela AND r.coluna = e.coluna
 WHERE r.coluna IS NULL OR e.coluna IS NULL OR e.tipo <> r.tipo OR e.obrigatoria <> r.obrigatoria
    OR (e.tamanho IS NOT NULL AND e.tamanho IS DISTINCT FROM r.tamanho)
 ORDER BY 1, 2;
```

**SQL Server**: a mesma ideia sobre `INFORMATION_SCHEMA.COLUMNS` (funciona em qualquer nível de compatibilidade):
```sql
WITH esperado(tabela, coluna, obrigatoria, tipo, tamanho) AS (
    SELECT * FROM (VALUES
        ('Sales.SalesOrderHeader', 'SubTotal', 1, 'number', CAST(NULL AS int))
      -- , (...) uma linha por coluna do contrato
    ) v(tabela, coluna, obrigatoria, tipo, tamanho)
),
real AS (
  SELECT c.TABLE_SCHEMA + '.' + c.TABLE_NAME AS tabela, c.COLUMN_NAME AS coluna,
         CASE WHEN c.IS_NULLABLE = 'NO' THEN 1 ELSE 0 END AS obrigatoria,
         CASE WHEN c.DATA_TYPE IN ('tinyint', 'smallint', 'int', 'bigint') THEN 'integer'
              WHEN c.DATA_TYPE IN ('decimal', 'numeric', 'money', 'smallmoney', 'float', 'real') THEN 'number'
              WHEN c.DATA_TYPE = 'date' THEN 'date'
              WHEN c.DATA_TYPE IN ('datetime', 'datetime2', 'smalldatetime', 'datetimeoffset') THEN 'timestamp'
              WHEN c.DATA_TYPE = 'time' THEN 'time'
              WHEN c.DATA_TYPE = 'bit' THEN 'boolean'
              ELSE 'string' END AS tipo,
         c.CHARACTER_MAXIMUM_LENGTH AS tamanho
    FROM INFORMATION_SCHEMA.COLUMNS c
   WHERE c.TABLE_SCHEMA + '.' + c.TABLE_NAME IN (SELECT DISTINCT tabela FROM esperado)
)
SELECT COALESCE(e.tabela, r.tabela) AS tabela, COALESCE(e.coluna, r.coluna) AS coluna,
       CASE WHEN r.coluna IS NULL THEN 'COLUNA_REMOVIDA'
            WHEN e.coluna IS NULL THEN 'COLUNA_NOVA'
            WHEN e.tipo <> r.tipo THEN 'TIPO_MUDOU: ' + e.tipo + ' -> ' + r.tipo
            WHEN e.obrigatoria = 1 AND r.obrigatoria = 0 THEN 'FICOU_NULLABLE'
            WHEN e.obrigatoria = 0 AND r.obrigatoria = 1 THEN 'FICOU_NOT_NULL'
            ELSE 'TAMANHO_MUDOU: ' + CAST(e.tamanho AS varchar(10)) + ' -> ' + ISNULL(CAST(r.tamanho AS varchar(10)), 'NULL') END AS mudanca
  FROM esperado e FULL JOIN real r ON r.tabela = e.tabela AND r.coluna = e.coluna
 WHERE r.coluna IS NULL OR e.coluna IS NULL OR e.tipo <> r.tipo OR e.obrigatoria <> r.obrigatoria
    OR (e.tamanho IS NOT NULL AND (r.tamanho IS NULL OR e.tamanho <> r.tamanho))
 ORDER BY 1, 2;
```

Uma tabela inteira ausente aparece como todas as colunas `COLUNA_REMOVIDA`. Resultado vazio = colunas em conformidade. Contratos grandes: grave a consulta num arquivo e use `-File`.

## 3. Schema drift: chaves e relacionamentos

Rode as consultas de PK/unique e FK do `db-explore-schema` (passo 2), filtradas pelas tabelas do contrato, e compare com o contrato:
- **PK diferente** (colunas ou ordem) → `error`;
- **`unique: true` sem unique no banco** → `warning`;
- **relationship sem `origem: inferido` e sem FK no banco** → `error` (a FK foi removida);
- **relationship `inferido`** → não exige FK. Só mude o status se uma FK passar a existir (aí ela vira fato: sugira tirar o `inferido`);
- **FK nova no banco**, ainda fora do contrato → `info`.

Faixas e `enum` vindos de CHECK: confira se a CHECK continua existindo (consulta de CHECK do `contract-generate`). Se sumiu, a garantia passou a depender só dos dados → `warning`.

## 4. Regras de qualidade (uma consulta por banco)

Traduza cada regra para uma subconsulta que devolve um número e junte tudo num único `UNION ALL`:

| Regra | Subconsulta |
|---|---|
| `type: sql` | a própria `query`, sem `;` final |
| `metric: rowCount` (objeto) | `SELECT COUNT(*) FROM <tabela>` |
| `metric: nullValues` (propriedade) | `SELECT COUNT(*) FROM <tabela> WHERE <coluna> IS NULL` |
| `metric: duplicateValues` (propriedade) | `SELECT COUNT(<coluna>) - COUNT(DISTINCT <coluna>) FROM <tabela>` |
| `metric: invalidValues` + `validValues` | `SELECT COUNT(*) FROM <tabela> WHERE <coluna> NOT IN (<valores>)` |
| `metric: missingValues` + `missingValues` | `SELECT COUNT(*) FROM <tabela> WHERE <coluna> IS NULL OR <coluna> IN (<valores>)` |
| `unit: percent` | divida por `COUNT(*)` e multiplique por 100 |

```sql
SELECT 'salario_vigente_unico' AS regra, (SELECT COUNT(*) FROM (...) x) AS valor
UNION ALL SELECT 'salary_nao_vazia', (SELECT COUNT(*) FROM employees.salary)
-- ...
```

Compare cada `valor` com o operador da regra (`mustBe`, `mustNotBe`, `mustBeGreaterThan`, `mustBeGreaterOrEqualTo`, `mustBeLessThan`, `mustBeLessOrEqualTo`, `mustBeBetween [a, b]`, `mustNotBeBetween`). Custo: regras sobre tabelas com mais de 10 milhões de linhas e sem índice podem levar minutos. Avise antes de rodar.

## 5. Veredito

Severidade de cada tipo de drift:

| Mudança | Severidade | Por quê |
|---|---|---|
| `COLUNA_REMOVIDA`, `TIPO_MUDOU`, `FICOU_NULLABLE`, PK diferente, FK declarada ausente | `error` | Quebra consumidores ou retira uma garantia |
| `TAMANHO_MUDOU`, `unique` ausente, CHECK sumiu | `warning` | Pode truncar ou deixar passar dado que antes era barrado |
| `COLUNA_NOVA`, `FICOU_NOT_NULL`, FK nova | `info` | Não quebra ninguém; o contrato só ficou desatualizado |

| Situação | Veredito |
|---|---|
| Nenhum drift `error` e nenhuma regra `severity: error` falhando | **CUMPRE** |
| Só `warning` (drift ou regras) | **CUMPRE COM RESSALVAS** |
| Qualquer drift `error` (coluna removida, tipo mudou, ficou nullable, PK ou FK sumiu) ou regra `error` falhando | **NÃO CUMPRE** |

`COLUNA_NOVA` é `info`: não quebra consumidores, mas o contrato está desatualizado (sugira um `contract-diff` e uma versão nova). Para cada falha, use o `consumidoPor` do contrato para dizer **quem é afetado**.

## Saída

Responda **na conversa**, sem criar arquivo ao lado do contrato (ao lado dele ficam só as queries do banco e outros produtos que o usuário pediu). Só grave o relatório se o usuário pedir, e no lugar que ele indicar.

```markdown
# Conformidade: <banco> · <data> · contrato v<version> (<status>)
**Veredito: CUMPRE | CUMPRE COM RESSALVAS | NÃO CUMPRE** · drift: X · regras: Y/Z passando
## Schema drift
| tabela | coluna | mudança | severidade | consumidores afetados |
(ou "Nenhum: N colunas, K chaves e R relacionamentos conferem.")
## Regras de qualidade
| regra | esperado | obtido | resultado |
## O que fazer
- a ação concreta para cada falha (corrigir o dado, atualizar o contrato via contract-diff, avisar consumidores)
```

Se tudo passou, basta o veredito e uma linha com as contagens. Com falhas, use o formato acima.

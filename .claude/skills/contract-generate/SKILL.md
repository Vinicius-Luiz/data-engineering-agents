---
name: contract-generate
description: Gera um rascunho de contrato de dados no padrão ODCS v3.2.0 (YAML) a partir de um banco PostgreSQL ou SQL Server (ou das tabelas do ouro do lake local), separando o que é fato do catálogo, o que é regra sugerida e testada nos dados, e o que só o humano sabe. Use quando o usuário pedir para criar ou documentar o contrato de um banco ou de tabelas.
---

# contract-generate

Monta o contrato de um conjunto de tabelas. O banco responde **como o dado é**; o contrato registra **o que se promete** sobre ele. Você descobre o primeiro e propõe o segundo. Quem promete é o humano: todo contrato nasce `status: draft`.

## 0. Escopo: quais tabelas merecem contrato

Contrato é para dado **consumido por alguém**. Em ordem de preferência:
1. as tabelas que o usuário listar;
2. as tabelas lidas pelas queries que o projeto conhece (`pipelines/gold/<banco>/*.sql`, pastas de SQL do usuário). Isso também dá a lista de **consumidores**;
3. tabelas de fato e dimensões centrais (`db-explore-schema`).

Fora do escopo: staging, logs, tabelas de teste, backups. Um contrato por banco (ou domínio), com uma entrada em `schema` por tabela.

## 1. Fatos do catálogo

Use `db-connect` e `db-explore-schema` (passos 1 a 3, ou as notas em `.agent-notes/`). Depois leia as colunas **com descrição**:

- **PostgreSQL**
  ```sql
  SELECT c.table_schema || '.' || c.table_name AS tbl, c.column_name AS col, c.data_type AS type,
         c.character_maximum_length AS len, c.numeric_precision AS prec, c.numeric_scale AS scale, c.is_nullable AS nullable,
         col_description(format('%I.%I', c.table_schema, c.table_name)::regclass, c.ordinal_position) AS descr
    FROM information_schema.columns c
   WHERE (c.table_schema, c.table_name) IN (VALUES ('<schema>', '<tabela>'), ...)
   ORDER BY 1, c.ordinal_position;
  ```
- **SQL Server.** Também traz as `MS_Description`, que são ouro para o contrato:
  ```sql
  SELECT c.TABLE_SCHEMA + '.' + c.TABLE_NAME AS tbl, c.COLUMN_NAME AS col, c.DATA_TYPE AS type,
         c.CHARACTER_MAXIMUM_LENGTH AS len, c.NUMERIC_PRECISION AS prec, c.NUMERIC_SCALE AS scale, c.IS_NULLABLE AS nullable,
         CAST(ep.value AS nvarchar(400)) AS descr
    FROM INFORMATION_SCHEMA.COLUMNS c
    JOIN (VALUES ('<schema>', '<tabela>'), ...) v(s, t) ON v.s = c.TABLE_SCHEMA AND v.t = c.TABLE_NAME
    LEFT JOIN sys.extended_properties ep ON ep.class = 1 AND ep.name = 'MS_Description'
         AND ep.major_id = OBJECT_ID(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME))
         AND ep.minor_id = COLUMNPROPERTY(ep.major_id, c.COLUMN_NAME, 'ColumnId')
   ORDER BY 1, c.ORDINAL_POSITION;
  ```
- **CHECK constraints.** Viram **fato do tipo**, não regra de `quality` (o banco já garante): faixa → `logicalTypeOptions` (`minimum`, `maximum`, `exclusiveMinimum`); lista de valores → `enum`; regra entre colunas (`ShipDate >= OrderDate`) → frase na `description` da tabela, citando a CHECK. O `contract-check` confere se a CHECK continua lá.
  - PostgreSQL: o passo 2 do `db-explore-schema` (`contype = 'c'`);
  - SQL Server: `SELECT OBJECT_SCHEMA_NAME(parent_object_id)+'.'+OBJECT_NAME(parent_object_id), definition FROM sys.check_constraints`.
- **Colunas calculadas** (SQL Server: `sys.computed_columns.definition`; PostgreSQL: `GENERATED ALWAYS AS`) → `transformLogic` com a fórmula. É o que impede um consumidor de achar que `TotalDue` é receita.

### Mapeamento de tipos

| Banco (`physicalType` = tipo exato, com tamanho) | `logicalType` |
|---|---|
| `smallint`, `integer`, `bigint`, `int`, `tinyint` | `integer` |
| `numeric(p,s)`, `decimal`, `money`, `smallmoney`, `real`, `double precision`, `float` | `number` |
| `varchar(n)`, `nvarchar(n)`, `char`, `nchar`, `text`, `uuid`, `uniqueidentifier`, `xml`, `json`, `tsvector`, `bytea`, `varbinary` | `string` |
| `date` | `date` |
| `timestamp`, `timestamptz`, `datetime`, `datetime2` | `timestamp` |
| `time` | `time` |
| `boolean`, `bit` | `boolean` |
| arrays (`ARRAY`, `text[]`) | `array` (com `items`) |
| tipo enum do PostgreSQL (`USER-DEFINED`) | `string` + `enum` com os valores do tipo (é fato: o banco garante) |

Use `logicalTypeOptions.maxLength` para strings com tamanho. **Armadilha de YAML:** dentro de um mapa em uma linha (`{ name: x, physicalType: ... }`), a vírgula de `numeric(10,2)` quebra o campo. Use aspas: `physicalType: "numeric(10,2)"`.

### Propriedades

- `required: true` quando `NOT NULL`;
- `primaryKey: true` e `primaryKeyPosition` pela ordem da PK;
- `unique: true` para unique de uma coluna só;
- FK declarada → `relationships: [{to: <tabela>.<coluna>}]` na propriedade, **só se a tabela-pai estiver no contrato**; senão, cite na `description`;
- `description` a partir da descrição do banco; sem ela, só escreva se o significado for óbvio pelo nome **e** pelos dados. Nada de inventar.

## 2. Regras sugeridas: só o que o banco NÃO garante

Não repita em `quality` o que PK, FK, `NOT NULL` e CHECK já garantem: isso é ruído. Procure, nesta ordem:

| Padrão | Exemplo de regra |
|---|---|
| Modelo temporal (`from_date`/`to_date`, vigente = data sentinela) | no máximo 1 linha vigente por chave; `from_date <= to_date`; sem sobreposição de períodos |
| Relacionamento implícito (sem FK) | 0 órfãos (`NOT EXISTS` na tabela-pai) |
| Coluna nullable que nunca é nula e que os consumidores usam em join ou filtro | `nullValues mustBe 0` |
| Total derivado de outra tabela | cabeçalho = soma das linhas (`SubTotal = SUM(LineTotal)`) |
| Coerência entre colunas | flags que se contradizem; pagamento do mesmo cliente do aluguel |
| Domínio documentado mas não declarado | valores permitidos citados na descrição da coluna |
| Volume | `rowCount mustBeGreaterThan 0` nas tabelas centrais |

**Teste cada regra antes de escrever.** Rode a consulta da regra pelo `tools/db.ps1`:
- **passou (0 violações):** entra no contrato, com o resultado observado na `description` e a data;
- **falhou:** **não entra como regra.** Registre em `description.limitations`, numa frase "PROBLEMAS CONHECIDOS NOS DADOS (data): …" com o número de violações, e pergunte ao humano se o problema é o dado ou a regra. Nunca afrouxe uma regra só para ela passar.

Formato da regra (SQL no dialeto do banco, nomes completos, devolve um número):

```yaml
quality:
  - id: salario_vigente_unico            # sem ponto, barra, espaço
    name: Um salário vigente por funcionário
    description: "Observado em 2026-12-02: 0 violações em 2,84 mi linhas."
    type: sql
    query: |
      SELECT COUNT(*) FROM (SELECT employee_id FROM employees.salary
       WHERE to_date = '9999-01-01' GROUP BY employee_id HAVING COUNT(*) > 1) x
    mustBe: 0
    dimension: consistency                # accuracy, completeness, conformity, consistency, coverage, timeliness, uniqueness
    severity: error                       # error = quebra consumidores; warning = suspeito
```

Regras de tabela ficam no `quality` do objeto; regras de uma coluna, no `quality` da propriedade. O padrão é "observado nos dados", sem marcação. Só o que **não** dá para verificar nos dados (relacionamento deduzido pelo nome, regra de negócio presumida) leva `customProperties: [{ property: origem, value: inferido }]`.

## 3. O que só o humano sabe (pendências)

Não invente. Deixe fora do YAML (no ODCS, campo não preenchido é campo ausente) e liste na resposta ao usuário:
- **dono e time** (`team`) e canais de suporte (`support`);
- **SLA** (`slaProperties`): frequência de atualização, latência, retenção. Sugira valores se os dados indicarem (ex.: `MAX(data)` recente), marcando como sugestão;
- **classificação** das colunas sensíveis. Marque `classification: restricted` nas que parecem PII (nome, e-mail, telefone, endereço, nascimento, salário, cartão) e peça confirmação;
- `domain`, quando não for óbvio;
- regras de negócio e semânticas que o dado não revela.

## 4. Escrever e validar

Arquivo: `contracts/<banco>/contract.odcs.yaml`. Esqueleto:

```yaml
apiVersion: v3.2.0
kind: DataContract
id: <banco>-<escopo>                # estável; sem pontos
version: 0.1.0                      # semver do CONTRATO
name: <nome legível>
status: draft                       # só o humano promove para active
description:
  purpose: <para que servem estas tabelas>
  usage: <quem consome: lista de queries/painéis>
  limitations: <o que o contrato não cobre + PROBLEMAS CONHECIDOS NOS DADOS>
servers:                            # um por schema
  - server: local-<engine>-<schema>
    type: postgresql | sqlserver
    environment: dev
    host: localhost
    port: 5432 | 1433
    database: <banco>
    schema: <schema>
schema:
  - name: <tabela>                  # nome curto, usado nas relationships
    physicalName: <schema>.<tabela>
    physicalType: table
    description: ...
    customProperties:
      - property: consumidoPor
        value: [<arquivos .sql que leem a tabela>]
    quality: [...]
    properties: [...]
```

Valide **sempre** contra o schema oficial guardado no projeto:

```powershell
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json contracts/<banco>/contract.odcs.yaml
```

Erro de validação: corrija o YAML. Não entregue contrato inválido.

## Camada ouro do lake (`contract-gold.odcs.yaml`)

O ouro não tem catálogo: cada tabela é o resultado de uma receita (`pipelines/gold/<banco>/<tabela>.sql`, rodada por `pipelines/gold_build.py`). O contrato do ouro promete o que a receita entrega. Os fatos vêm do Parquet e da receita, não do banco:
- **escopo:** uma entrada por receita do banco; `physicalName: gold.<tabela>`; `authoritativeDefinitions: [{type: transformationImplementation, url: <caminho do .sql>}]` e `customProperties`: `consumidoPor` (o consumidor do cabeçalho da query de origem);
- **colunas:** `DESCRIBE gold.<tabela>` pelo `tools/db.ps1 -Engine duckdb -Layer gold` (o `physicalType` é o tipo do DuckDB); `required: true` se a coluna não tem nulos; `description` a partir do que a receita calcula (fórmula e filtro), sem inventar além dela;
- **chave:** o grão da receita (as colunas do `GROUP BY`, ou a PK da tabela de origem) vira `primaryKey` **e** a regra `<tabela>_grao_unico` (`metric: duplicateValues`, `arguments.properties`): Parquet não garante chave;
- **regras:** `<tabela>_tem_linhas` (`metric: rowCount`, `mustBeGreaterThan: 0`) e pelo menos uma **reconciliação com a prata** (`type: sql`, `dimension: accuracy`): o que o **cabeçalho da receita promete** (a medida, o filtro, o período), calculado direto na prata, que o `db.ps1 -Layer gold` também monta. É ela que pega uma receita que multiplica linhas ou perde um filtro. Teste cada regra (passo 2), mas aqui a exceção é a regra: reconciliação que falha **fica** no contrato, com o valor medido na `description`, porque o defeito é da receita, não do dado (o `contract-check` aponta a falha e o `review.md` explica). Receita barrada pelo `gold_build.py` também entra, com as colunas do `DESCRIBE` da query. Arredondamento por linha justifica uma tolerância (`mustBeLessThan: 1`), nunca mais que isso;
- **servidor:** `type: local`, `format: parquet`, `path: lake/gold/<banco>/gold.*/load_date=*/data.parquet` (o compilador lê `local` como DuckDB);
- **`limitations`:** as ressalvas herdadas da origem que tocam o ouro e as decisões pendentes que a receita assumiu.

Arquivo: `contracts/<banco>/contract-gold.odcs.yaml`, `status: draft`, validado no `check-jsonschema` como o da origem.

## Saída

Só um arquivo, no padrão ODCS: `contracts/<banco>/contract.odcs.yaml` (no ouro, `contract-gold.odcs.yaml`), validado e com `status: draft`. Não crie relatórios ao lado dele.

Ao usuário, responda na conversa:
- **escopo:** N tabelas · M colunas · R regras · K relacionamentos · validação ODCS v3.2.0 OK;
- **regras que falham hoje** (as que foram para `limitations`), com o número de violações e a pergunta: corrigir o dado ou descartar a regra?;
- **pendências para promover a `active`:** dono/time, SLA (com sugestão, se os dados indicarem), confirmação das colunas `restricted`, `domain`;
- **fatos que pegam consumidores de surpresa:** FKs ausentes, colunas nullable usadas em join, semântica não óbvia.

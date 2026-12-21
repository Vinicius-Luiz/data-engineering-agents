---
name: contract-check
description: Verifica se um banco cumpre o seu contrato ODCS (contracts/<banco>/contract.odcs.yaml), rodando o SQL gerado por tools/contract_compile.py (PostgreSQL e SQL Server locais; outras plataformas via --dialect) - schema drift (tabelas, colunas, tipos, nulidade, chaves, FKs) e regras de qualidade - e responde com o veredito de conformidade. Também confere as camadas do lake local (bronze, prata e ouro em lake/<camada>/<banco>, via DuckDB): cada uma contra o seu contrato e contra a camada anterior (completude, onde nasceu a falha). Use quando o usuário pedir para validar, auditar ou monitorar um contrato, ou antes de promover um contrato a active.
---

# contract-check

O contrato diz o que se promete; este check mede se a promessa está sendo cumprida **agora**. O SQL de checagem **não é escrito pelo agente**: sai do compilador `tools/contract_compile.py`, que dá sempre o mesmo SQL para o mesmo contrato. O agente roda, interpreta e investiga.

## 1. Compile e rode

```powershell
.\.venv\Scripts\python tools/contract_compile.py contracts/<banco>/contract.odcs.yaml -o $env:TEMP\checks.sql
powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine <pg|mssql> -Database <banco> -File $env:TEMP\checks.sql -MaxRows 500
```

O dialeto sai de `servers[0].type`. Para outra plataforma (`duckdb`, `databricks`, `snowflake`, `bigquery`...), passe `--dialect` e rode o SQL lá. Volta dois resultados:
- **schema drift**: uma linha por coluna fora do contrato (`mudanca`, `severidade`, tipo e tamanho esperado e real). Vazio = colunas conformes;
- **qualidade**: uma linha por regra (`regra`, `severidade`, `medido`, `esperado`, `passou` 1/0).

Se o compilador recusar o contrato (`erro: ...`, código 2), reporte a regra e o motivo: **não** escreva o SQL à mão para contornar. Se a consulta de qualidade **quebra** porque o drift mostrou uma tabela ou coluna ausente (`does not exist`, `not found`), recompile com `--exclude <schema.tabela>` ou `--exclude <schema.tabela.coluna>` para cada objeto ausente: as regras que dependem dele saem como **"não medida"** (fora do Y/Z; o drift já dá o veredito) e as demais são medidas. Custo: regras sobre tabelas com mais de 10 milhões de linhas e sem índice podem levar minutos. Avise antes de rodar.

## 2. Chaves e relacionamentos (fora do compilador)

O `information_schema` não descreve chaves do mesmo jeito em toda plataforma, então isto continua pelo catálogo. Rode as consultas de PK/unique e FK do `db-explore-schema` (passo 2), filtradas pelas tabelas do contrato, e compare:
- **PK diferente** (colunas ou ordem) → `PK_DIFERENTE`, `error`;
- **`unique: true` sem unique no banco** → `warning`. Índice único também conta (`pg_index.indisunique`; no SQL Server, `sys.indexes.is_unique`);
- **relationship sem `origem: inferido` e sem FK no banco** → `FK_AUSENTE`, `error` (a FK foi removida);
- **relationship `inferido`** → não exige FK. Só mude o status se uma FK passar a existir (aí ela vira fato: sugira tirar o `inferido`);
- **FK nova no banco**, ainda fora do contrato → `info`.

Faixas e `enum` vindos de CHECK: confira se a CHECK continua existindo (consulta de CHECK do `contract-generate`). Se sumiu, a garantia passou a depender só dos dados → `warning`.

## 3. Diga quem é afetado

Para cada drift `error` ou regra com `passou = 0`, use o `consumidoPor` do contrato para dizer **quem é afetado**. A investigação da causa (desde quando, por quê, o que fazer) é da skill `contract-triage`: sugira rodá-la quando houver falha.

## Camadas do lake (`lake/<bronze|silver|gold>/<banco>/`)

Pedido sobre o lake ("a prata cumpre o contrato?", "o ouro bate?"): cada camada é conferida pelo DuckDB, contra o seu contrato e contra a camada anterior. O `tools/db.ps1 -Engine duckdb -Layer <camada>` mostra cada tabela com o nome da origem (`schema.tabela`; no ouro, `gold.<tabela>`), na carga mais recente, e a view `_lake.loads` (`table`, `load_date`, `rows`, `loaded_at`; na prata, `changes`). Com `-Layer gold`, a prata também é montada. Lake fora de `lake/` (ex.: fixture de eval): `-Lake <pasta>`.

| Camada | Contrato | Anterior | Job |
|---|---|---|---|
| bronze | `contract.odcs.yaml` | a origem | `bronze_load.py` |
| prata (`silver`) | `contract.odcs.yaml` | a bronze | `silver_transform.py` (pelo `docs/padrao-lake.md`) |
| ouro (`gold`) | `gold/<tabela>.odcs.yaml` (um por tabela) | a prata, pelas regras de reconciliação | `gold_build.py` + `pipelines/gold/<banco>/*.sql` |

1. **Contrato na camada** (no lugar dos passos 1 e 2):
   ```powershell
   .\.venv\Scripts\python tools/contract_compile.py contracts/<banco>/<contrato> --dialect duckdb --files -o $env:TEMP\lake.sql
   powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine duckdb -Layer <camada> -Database <banco> -File $env:TEMP\lake.sql -MaxRows 500
   ```
   Com `--files`, o drift compara só colunas e tipos (Parquet não guarda nulidade, tamanho nem chaves) e cada tabela ganha a regra `obrigatorias.<tabela>` (nulos em colunas `required`). Tabela ou coluna ausente: `--exclude`, como no passo 1. Tabela ausente aparece como uma `COLUNA_REMOVIDA` por coluna: é um achado só, `TABELA_AUSENTE`. Regra **"não portável"** (lê o catálogo da origem) → `info`, fora do Y/Z; sugira trocá-la por `metric: rowCount`.
2. **Completude** (contagem de linhas contra a anterior):
   - **bronze × origem:** `_lake.loads.rows` contra o `COUNT(*)` atual na origem (SQL Server acima de 1 milhão de linhas: `SELECT SUM(rows) FROM sys.partitions WHERE object_id = OBJECT_ID('<schema.tabela>') AND index_id IN (0, 1)`). Menor → `CARGA_INCOMPLETA`, salvo se houver prova de que a origem cresceu depois da carga: as linhas que faltam têm **data** (da própria linha ou do pai) posterior ao `loaded_at`. Id acima do máximo da bronze não basta: uma carga cortada no fim tem a mesma cara. Maior → `CARGA_DUPLICADA` (confira a PK). Igual → confira também `COUNT(*) = COUNT(DISTINCT <pk>)`: duplicatas podem compensar linhas que faltam;
   - **prata × bronze:** `rows` igual na mesma `load_date` (a prata nunca filtra). Diferente → `CARGA_INCOMPLETA`. O `changes` diz quantos valores cada regra do padrão mudou: reporte como `info`;
   - **ouro:** o grão e as reconciliações já são regras do contrato do ouro.
3. **Onde nasceu cada falha.** Rode o mesmo SQL compilado na camada anterior (na origem, sem `--dialect` e sem `--files`; o SQL da origem não tem `obrigatorias.*`: conte à mão os nulos das colunas `required`):

   | O que se vê | Culpa | O que dizer |
   |---|---|---|
   | A falha também está na anterior | herdado | Reporte uma vez, como herdado, sem culpar o job |
   | Só na bronze | `bronze_load.py` | A carga estragou o dado |
   | Só na prata | a limpeza | Qual regra do padrão, pelo `changes`. `changes` sem a coluna = defeito do `silver_transform.py`. O contrato não se afrouxa |
   | Tabela ausente na prata, com PK repetida na bronze | herdado | A regra 9 do padrão parou a task, de propósito |
   | Reconciliação do ouro falhando | a receita (`authoritativeDefinitions`) | Calcula diferente do que promete: sugira o `sql-review` na receita. Não a reescreva |
   | Tabela ausente no ouro | a receita | O `gold_build.py` a barrou no portão (achado `error` do `sql_rules.py`). `--exclude gold.<tabela>` para medir o resto |
   | Falha no ouro que a receita, rodada na prata, não reproduz | `gold_build.py` | A tabela gravada está velha ou o build errou: rodar a task de novo |

   Tabela ausente vira um achado só, `TABELA_AUSENTE` (`error`), que conta 1 no drift.
4. **Atualidade:** diga a `load_date` de cada tabela. Carga antiga não é erro (não há SLA), mas vai no relatório.

**Saída:** o formato de sempre, com título `# Conformidade da <bronze|prata|ouro>: <banco> · ...`, cabeçalho `drift: X · regras: Y/Z · completude: N/M tabelas` (tabela ausente conta como não completa; no ouro, sem completude) e uma coluna `anterior` (passa / falha = herdado) nas tabelas de drift e de regras. Acrescente `## Completude (<camada> × <anterior>)`, com `| tabela | load_date | <camada> | <anterior> | resultado |`; no ouro, `## Reconciliação com a prata`, uma linha por regra. Ao salvar, a camada vira uma seção `## <Origem|Bronze|Prata|Ouro>` do mesmo `check.md`.

## 4. Veredito

Severidade de cada tipo de drift:

| Mudança | Severidade | Por quê |
|---|---|---|
| `TABELA_AUSENTE`, `COLUNA_REMOVIDA`, `TIPO_MUDOU`, `FICOU_NULLABLE`, `PK_DIFERENTE`, `FK_AUSENTE`, `CARGA_INCOMPLETA`, `CARGA_DUPLICADA` | `error` | Quebra consumidores ou retira uma garantia |
| `TAMANHO_MUDOU`, `unique` ausente, CHECK sumiu | `warning` | Pode truncar ou deixar passar dado que antes era barrado |
| `COLUNA_NOVA`, `FICOU_NOT_NULL`, FK nova | `info` | Não quebra ninguém; o contrato só ficou desatualizado |

| Situação | Veredito |
|---|---|
| Nenhum drift `error` e nenhuma regra `severity: error` falhando | **CUMPRE** |
| Só `warning` (drift ou regras) | **CUMPRE COM RESSALVAS** |
| Qualquer drift `error` (coluna removida, tipo mudou, ficou nullable, PK ou FK sumiu) ou regra `error` falhando | **NÃO CUMPRE** |

`COLUNA_NOVA` é `info`: não quebra consumidores, mas o contrato está desatualizado (sugira um `contract-diff` e uma versão nova).

## Saída

Responda **na conversa**. Se o usuário pedir para salvar, grave em `reports/<banco>/check.md`, na seção da camada (`## Origem` para o banco).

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

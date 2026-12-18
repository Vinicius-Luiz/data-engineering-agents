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
- **PK diferente** (colunas ou ordem) → `error`;
- **`unique: true` sem unique no banco** → `warning`;
- **relationship sem `origem: inferido` e sem FK no banco** → `error` (a FK foi removida);
- **relationship `inferido`** → não exige FK. Só mude o status se uma FK passar a existir (aí ela vira fato: sugira tirar o `inferido`);
- **FK nova no banco**, ainda fora do contrato → `info`.

Faixas e `enum` vindos de CHECK: confira se a CHECK continua existindo (consulta de CHECK do `contract-generate`). Se sumiu, a garantia passou a depender só dos dados → `warning`.

## 3. Diga quem é afetado

Para cada drift `error` ou regra com `passou = 0`, use o `consumidoPor` do contrato para dizer **quem é afetado**. A investigação da causa (desde quando, por quê, o que fazer) é da skill `contract-triage`: sugira rodá-la quando houver falha.

## Camadas do lake (`lake/<bronze|silver|gold>/<banco>/`)

Quando o pedido é sobre o **lake** ("a bronze cumpre o contrato?", "a prata está certa?", "o ouro bate?"), cada camada em Parquet é conferida pelo DuckDB. O `tools/db.ps1 -Engine duckdb -Layer <bronze|silver|gold>` mostra cada tabela com o nome da origem (`schema.tabela`; no ouro, `gold.<tabela>`), na carga mais recente, e a view `_lake.loads` (uma linha por carga: `table`, `load_date`, `rows`, `loaded_at`). Com `-Layer gold`, a prata do banco também é montada.

| Camada | Contrato | Completude contra | Feita por |
|---|---|---|---|
| bronze | `contract.odcs.yaml` (o da origem) | a origem | `pipelines/bronze_load.py` |
| prata (`silver`) | `contract.odcs.yaml` (mesmos nomes; limpeza do `docs/padrao-lake.md`) | a bronze | `pipelines/silver_transform.py` |
| ouro (`gold`) | `contract-gold.odcs.yaml` (reconciliações com a prata são regras) | as regras de reconciliação | `pipelines/gold_build.py` + `pipelines/gold/<banco>/*.sql` |

1. **Contrato na camada** (no lugar do passo 1):
   ```powershell
   .\.venv\Scripts\python tools/contract_compile.py contracts/<banco>/<contrato> --dialect duckdb --files -o $env:TEMP\lake.sql
   powershell -NoProfile -ExecutionPolicy Bypass -File tools/db.ps1 -Engine duckdb -Layer <camada> -Database <banco> -File $env:TEMP\lake.sql -MaxRows 500
   ```
   Lake fora de `lake/` (ex.: um fixture de eval): acrescente `-Lake <pasta>`. Tabela ou coluna ausente quebra as regras: recompile com `--exclude` (passo 1), nunca edite o SQL à mão. `--files`: arquivo não guarda nulidade nem tamanho, então o drift compara só colunas e tipos, e cada tabela ganha a regra `obrigatorias.<tabela>` (nulos em colunas `required`). Regra marcada **"não portável"** lê o catálogo da origem: reporte como `info` (fora do Y/Z, não impede o CUMPRE) e sugira trocá-la por `metric: rowCount` no contrato.
2. **Completude** (no lugar do passo 2; chaves não existem em Parquet).
   - **Bronze × origem.** Compare `_lake.loads.rows` com a contagem **atual** na origem (`COUNT(*)` pelo `db.ps1 -Engine pg|mssql`; acima de 1 milhão de linhas no SQL Server, pelo catálogo: `SELECT SUM(rows) FROM sys.partitions WHERE object_id = OBJECT_ID('<schema.tabela>') AND index_id IN (0, 1)`). **Bronze < origem** → `error` (`CARGA_INCOMPLETA`), salvo se a origem cresceu depois do `loaded_at` e os dados mostram isso (as linhas que faltam têm id ou data acima do máximo da bronze e posteriores ao `loaded_at`). **Bronze > origem** → `error` (`CARGA_DUPLICADA` ou origem apagou linhas: confira duplicatas pela PK). **Iguais** → conforme, se a PK do contrato não se repete na bronze (`COUNT(*) = COUNT(DISTINCT <pk>)`); duplicatas podem compensar linhas faltando.
   - **Prata × bronze.** A prata nunca filtra linhas: `rows` igual ao da bronze da mesma `load_date` (rode `_lake.loads` nas duas camadas). Diferente → `error` (`CARGA_INCOMPLETA`). PK repetida não precisa de checagem: ela faz a task da prata falhar (regra 9 do padrão). O `changes` do `_load.json` da prata diz quantos valores cada regra do padrão mudou: reporte como `info`.
   - **Ouro.** O grão (`<tabela>_grao_unico`) e as reconciliações com a prata já são regras do contrato do ouro: a completude é o resultado delas.
3. **Onde nasceu cada falha** (drift e regras; a tabela de drift também ganha a coluna `anterior`). Compare com a camada anterior, rodando o mesmo SQL compilado nela (na origem, sem `--dialect` e sem `--files`; `obrigatorias.*` não existe na origem: conte os nulos das colunas `required` direto):
   - **tabela ausente** na camada (todas as colunas como `COLUNA_REMOVIDA`) → um achado só, `TABELA_AUSENTE` (`error`), que conta 1 no drift. Na prata, se a bronze da tabela tem PK repetida, é **herdado**: a regra 9 do padrão parou a task, de propósito;
   - falha **só na bronze** = a carga estragou o dado (`error`, culpa do pipeline);
   - falha **só na prata** = a limpeza quebrou uma promessa do contrato (`error`): diga qual regra do `docs/padrao-lake.md` causou, pelo `changes`. Se o `changes` não explica (vazio ou sem a coluna), o defeito é do `silver_transform.py`, não do padrão. O padrão muda com aprovação humana; o contrato não se afrouxa;
   - **reconciliação do ouro** falhando = a receita (o `.sql` em `authoritativeDefinitions`, tipo `transformationImplementation`) calcula diferente do que o cabeçalho promete (fan-out, filtro, granularidade): aponte o achado do `reports/<banco>/review.md` que explica, ou sugira `sql-review` na receita. Não reescreva a receita aqui: a correção é aprovação humana;
   - **tabela ausente no ouro** = o `gold_build.py` barrou a receita no portão de qualidade (achado `error` do `tools/sql_rules.py`, ex.: produto cartesiano): `TABELA_AUSENTE`, culpa da receita; recompile com `--exclude gold.<tabela>` para medir o resto;
   - **falha no ouro que a receita não explica** (rodar a receita sobre a prata dá a coluna, ou não repete o grão, mas a tabela gravada falha) = a tabela gravada está velha ou o build errou: culpe o `gold_build.py` e mande rodar de novo a task da tabela;
   - falha também na camada anterior = herdado: reporte uma vez, como "herdado", sem culpar o pipeline.
4. **Atualidade:** diga a `load_date` de cada tabela. Carga antiga não é erro (o contrato não tem SLA), mas vai no relatório.

Saída: mesmo formato, título `# Conformidade da <bronze|prata|ouro>: <banco> · ...` e cabeçalho `drift: X · regras: Y/Z (com obrigatorias.*) · completude: N/M tabelas` (no ouro, sem completude: as reconciliações estão nas regras). Acrescente `## Completude (<camada> × <anterior>)` com `| tabela | load_date | <camada> | <anterior> | resultado |` (no ouro, `## Reconciliação com a prata`, uma linha por regra de reconciliação) e, na tabela de regras, uma coluna `anterior` (passa / falha = herdado). Ao salvar: no mesmo `reports/<banco>/check.md`, uma seção `## <Origem|Bronze|Prata|Ouro>` por camada (substitua só a seção da camada conferida), com uma tabela de vereditos por camada no topo. Falhas vão para a `contract-triage` como qualquer outra.

## 4. Veredito

Severidade de cada tipo de drift:

| Mudança | Severidade | Por quê |
|---|---|---|
| `TABELA_AUSENTE`, `COLUNA_REMOVIDA`, `TIPO_MUDOU`, `FICOU_NULLABLE`, PK diferente, FK declarada ausente, `CARGA_INCOMPLETA`, `CARGA_DUPLICADA` | `error` | Quebra consumidores ou retira uma garantia |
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

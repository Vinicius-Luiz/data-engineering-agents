---
name: contract-check
description: Verifica se um banco cumpre o seu contrato ODCS (examples/<banco>/results/contract.odcs.yaml), rodando o SQL gerado por tools/contract_compile.py (PostgreSQL e SQL Server locais; outras plataformas via --dialect) - schema drift (tabelas, colunas, tipos, nulidade, chaves, FKs) e regras de qualidade - e responde com o veredito de conformidade. Use quando o usuário pedir para validar, auditar ou monitorar um contrato, ou antes de promover um contrato a active.
---

# contract-check

O contrato diz o que se promete; este check mede se a promessa está sendo cumprida **agora**. O SQL de checagem **não é escrito pelo agente**: sai do compilador `tools/contract_compile.py`, que dá sempre o mesmo SQL para o mesmo contrato. O agente roda, interpreta e investiga.

## 1. Compile e rode

```powershell
.\.venv\Scripts\python tools/contract_compile.py examples/<banco>/results/contract.odcs.yaml -o $env:TEMP\checks.sql
powershell -NoProfile -File tools/db.ps1 -Engine <pg|mssql> -Database <banco> -File $env:TEMP\checks.sql -MaxRows 500
```

O dialeto sai de `servers[0].type`. Para outra plataforma (`duckdb`, `databricks`, `snowflake`, `bigquery`...), passe `--dialect` e rode o SQL lá. Volta dois resultados:
- **schema drift**: uma linha por coluna fora do contrato (`mudanca`, `severidade`, tipo e tamanho esperado e real). Vazio = colunas conformes;
- **qualidade**: uma linha por regra (`regra`, `severidade`, `medido`, `esperado`, `passou` 1/0).

Se o compilador recusar o contrato (`erro: ...`, código 2), reporte a regra e o motivo: **não** escreva o SQL à mão para contornar. Custo: regras sobre tabelas com mais de 10 milhões de linhas e sem índice podem levar minutos. Avise antes de rodar.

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

## 4. Veredito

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

`COLUNA_NOVA` é `info`: não quebra consumidores, mas o contrato está desatualizado (sugira um `contract-diff` e uma versão nova).

## Saída

Responda **na conversa**. Se o usuário pedir para salvar, grave em `examples/<banco>/results/check.md`.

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

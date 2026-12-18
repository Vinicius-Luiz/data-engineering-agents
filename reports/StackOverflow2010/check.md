# Conformidade: StackOverflow2010

Gerado pelo `contract-check`. Uma seção por camada, da origem ao ouro; cada uma é conferida contra o seu contrato e contra a camada anterior. Descartável: rodar o agente de novo reescreve este arquivo.

| camada | contrato | veredito |
|---|---|---|
| origem (banco) | [contract.odcs.yaml](../../contracts/StackOverflow2010/contract.odcs.yaml) | CUMPRE |
| bronze (`lake/bronze`) | o mesmo | CUMPRE |
| prata (`lake/silver`) | o mesmo | CUMPRE |
| ouro (`lake/gold`) | [contract-gold.odcs.yaml](../../contracts/StackOverflow2010/contract-gold.odcs.yaml) | NÃO CUMPRE |

## Origem · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 4/4 passando

Nenhum drift: 40 colunas (Users 14, Posts 20, Comments 6), 3 chaves primárias (`Users.Id`, `Posts.Id`, `Comments.Id`, conferidas em `sys.indexes`) e 6 relacionamentos conferem. Os 6 relacionamentos são `origem: inferido` e o banco continua sem nenhuma FK (`sys.foreign_keys` vazio), então nada a cobrar. Não há `unique: true` nem faixas/`enum` vindos de CHECK no contrato (o banco não tem CHECK).

### Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| users_volume | > 0 | 299.398 | passou |
| users_ultimo_acesso_apos_criacao | = 0 | 0 | passou |
| posts_volume (catálogo) | > 0 | 3.729.195 | passou |
| comments_volume (catálogo) | > 0 | 3.875.183 | passou |

### Ressalvas (não mudam o veredito)
- O contrato é fino de propósito: as regras de órfãos e de nulos de `Posts` (6,7 GB) e `Comments` (1,3 GB) não foram escritas porque testá-las exige varrer essas tabelas, que não têm índice nas colunas de join, e não houve autorização para isso. O veredito vale só para o que o contrato promete.
- Problema conhecido em `limitations`, fora das regras: pela estatística de `Posts.OwnerUserId` (amostra de 1,8%), ~101,9 mil posts têm `OwnerUserId = 0`, que não existe em `Users.Id`. Afeta `top_users_2009.sql` e `top_users_2009_fixed.sql` (esses posts somem do ranking, o que é aceitável para um ranking de usuários, mas não confirmado nos dados).

### O que fazer
- Antes de promover a `active`: dono/time, SLA (dados estáticos até 2010-12-31: sugestão "sem atualização"), confirmação das colunas `restricted` de `Users` e decisão sobre `OwnerUserId = 0`.
- Se autorizarem a varredura (fora do horário de uso), testar e acrescentar `Comments.PostId -> Posts.Id` sem órfãos e `Posts.OwnerUserId` sem NULL.

## Bronze · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 5/7 passando (2 não portáveis, `info`) · completude: 3/3 tabelas iguais à origem

Bronze em `lake/bronze/StackOverflow2010/`, carga de 2026-12-18 (`pipelines/bronze_load.py`), lida pelo `tools/db.ps1 -Engine duckdb` com o SQL de `tools/contract_compile.py --dialect duckdb --files`.

### Schema drift
Nenhum: 40 colunas em 3 tabelas conferem em nome e tipo (Parquet não guarda nulidade nem tamanho; a nulidade foi medida pelas regras `obrigatorias.<tabela>`, todas com 0 nulos). Chaves e FKs não existem em Parquet: a completude abaixo substitui essa parte.

### Regras de qualidade
Todas as regras portáveis passam na bronze, incluindo as `obrigatorias.<tabela>` (3). Nenhuma falha, então não há o que separar entre "só na bronze" e "herdado da origem".

| regra | esperado | obtido | resultado |
|---|---|---|---|
| `posts_volume` | > 0 | não portável: lê `sys.partitions` da origem | `info` |
| `comments_volume` | > 0 | não portável: lê `sys.partitions` da origem | `info` |

Na própria bronze as duas tabelas têm linhas (`dbo.Posts` 3.729.195, `dbo.Comments` 3.875.183), então a promessa "não está vazia" vale; só a forma da regra não roda em arquivo.

### Completude (bronze × origem)
Origem contada em 2026-12-18: `dbo.Users` por COUNT(*); `dbo.Posts` e `dbo.Comments` pelo catálogo (`sys.partitions`, index_id 0/1), sem varrer as tabelas. Bronze = `_lake.loads.rows` da carga mais recente.

| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| dbo.Comments | 2026-12-18 | 3.875.183 | 3.875.183 | conforme |
| dbo.Posts | 2026-12-18 | 3.729.195 | 3.729.195 | conforme |
| dbo.Users | 2026-12-18 | 299.398 | 299.398 | conforme |

Conferência extra (barata, no DuckDB): nenhuma PK do contrato repete na bronze, então contagens iguais não escondem duplicata compensando falta.

### O que fazer
- Trocar `posts_volume` e `comments_volume` por `metric: rowCount` (`mustBeGreaterThan: 0`) no contrato, para valerem também na bronze; mudança de regra passa pelo `contract-diff` e é decisão do humano.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Prata · 2026-12-18 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 5/7 passando (2 não portáveis, `info`) · completude: 3/3 tabelas iguais à bronze

Prata em `lake/silver/StackOverflow2010/`, gerada por `pipelines/silver_transform.py` pelo padrão do lake (`docs/padrao-lake.md`) a partir da bronze de 2026-12-18; conferida com o contrato da origem (`--dialect duckdb --files`, `tools/db.ps1 -Engine duckdb -Layer silver`).

### Schema drift
Nenhum: 40 colunas em 3 tabelas conferem em nome e tipo com o contrato da origem (a limpeza não renomeia nem muda tipos; o fuso e os inteiros sem sinal mudam o tipo físico, não o lógico).

### Regras de qualidade
Todas as regras portáveis passam na prata, incluindo as `obrigatorias.<tabela>` (3). Nenhuma falha nova em relação à bronze.

| regra | esperado | obtido | resultado |
|---|---|---|---|
| `posts_volume` | > 0 | não portável: lê o catálogo da origem | `info` |
| `comments_volume` | > 0 | não portável: lê o catálogo da origem | `info` |

### Completude (prata × bronze)
A prata nunca filtra linhas: comparação com `_lake.loads.rows` da bronze na mesma `load_date`.

| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| dbo.Comments | 2026-12-18 | 3.875.183 | 3.875.183 | conforme |
| dbo.Posts | 2026-12-18 | 3.729.195 | 3.729.195 | conforme |
| dbo.Users | 2026-12-18 | 299.398 | 299.398 | conforme |

### O que o padrão mudou (`info`)
| tabela | valores alterados (regra do padrão) |
|---|---|
| dbo.Posts | `Body` espacos nas pontas: 68; `LastEditorDisplayName` espacos nas pontas: 234; `LastEditorDisplayName` vazio para nulo: 3; `Title` espacos nas pontas: 1.531 |
| dbo.Users | `AboutMe` espacos nas pontas: 593; `AboutMe` vazio para nulo: 96.423; `DisplayName` espacos nas pontas: 882; `Location` espacos nas pontas: 8; `Location` vazio para nulo: 15.820; `WebsiteUrl` vazio para nulo: 60.262 |

### O que fazer
- Sugestão (já feita na bronze): trocar `posts_volume` e `comments_volume` por `metric: rowCount` no contrato, para valerem em qualquer camada.
- Histórico desta conferência: na primeira execução, `obrigatorias.Posts` falhou só na prata (10 nulos). A regra 2 do padrão tinha transformado em nulo os 10 `Posts.Body` vazios, e o contrato promete `Body` não nulo. O padrão foi emendado (o vazio fica vazio em coluna `required`) e a prata, refeita. Emenda pendente de confirmação humana.
- Nada na transformação. Atualidade: todas as tabelas são da bronze de 2026-12-18.
- "Cumpre" vale só para o que o contrato `draft` promete: os PROBLEMAS CONHECIDOS do `limitations` seguem com o humano.

## Ouro · 2026-12-18 · contrato `stackoverflow2010-ouro` v0.1.0 (draft)
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 3/4 passando · tabelas ausentes: 0

Ouro em `lake/gold/StackOverflow2010/`, gerado por `pipelines/gold_build.py` com as receitas **originais** de `pipelines/gold/StackOverflow2010/`, conferido com `contracts/StackOverflow2010/contract-gold.odcs.yaml` (`tools/db.ps1 -Engine duckdb -Layer gold`, que monta também a prata). As reconciliações são a promessa do cabeçalho de cada receita, medida contra a prata.

### Tabelas
| tabela | linhas | prata usada | consumidor |
|---|---|---|---|
| gold.top_users_2009 | 20 | `dbo.Comments`, `dbo.Posts`, `dbo.Users` | ranking de usuários mais engajados em 2009 |

### Reconciliação com a prata
| tabela | regra | medido | esperado | resultado |
|---|---|---|---|---|
| gold.top_users_2009 | `pontuacao_2009_por_usuario`: Pontuação de cada linha = soma do Score dos posts de 2009 desses usuários na prata | 20 | = 0 | **FALHA** |

Grão, volume e `obrigatorias.<tabela>`: passam em todas as tabelas geradas.

### Onde nasceu e o que fazer
A prata cumpre o contrato da origem (seção anterior), então cada falha abaixo nasceu na **receita**. A correção é decisão humana: o `sql-review` já descreveu cada defeito e a correção sugerida em [review.md](review.md).

- `pontuacao_2009_por_usuario` (medido 20): ver `top_users_2009.sql:14 e :12` no review.
- Ressalvas herdadas, que o ouro não corrige (do `limitations`): Posts com OwnerUserId = 0 (sem dono em Users) ficam fora. DisplayName não é único: a tabela é conferida por (DisplayName, Reputation).

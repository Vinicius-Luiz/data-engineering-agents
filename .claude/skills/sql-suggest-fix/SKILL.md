---
name: sql-suggest-fix
description: Propõe correções concretas (query reescrita, índice, estatística) para problemas encontrados por sql-review, sql-explain-plan ou db-monitor-queries, e valida a proposta sem executar mudanças. Use quando o usuário pedir para corrigir ou otimizar.
---

# sql-suggest-fix

Transforma um achado em correção pronta para o humano aplicar. **Você nunca aplica:** DDL, DML e manutenção viram script entregue ao usuário.

## Passos

1. **Parta de evidência.** Cada correção responde a um achado concreto (regra, plano, estatística ou schema). Sem evidência, sem correção.
2. **Prefira o remédio mais barato,** nesta ordem:
   1. Reescrever a query (filtro sargable, `NOT EXISTS` no lugar de `NOT IN`, mover filtro do `WHERE` para o `ON`, pré-agregar antes do join, remover `ORDER BY` interno).
   2. Estatísticas (`ANALYZE` / `UPDATE STATISTICS`).
   3. Índice novo, ou ajuste de índice existente.
   4. Mudança de modelo (particionamento, tabela agregada): só como recomendação, sem script.
3. **Valide a reescrita sem executar nada:**
   - `tools/sql_rules.py` na query nova: não pode introduzir achado `error`/`warning`;
   - plano estimado (`sql-explain-plan`) antes e depois: o operador problemático sumiu ou ficou mais barato?
   - **mesma semântica:** explique por que o resultado não muda. Se mudar de propósito (ex.: corrigir uma duplicação), diga exatamente o que muda.
4. **Para índices,** antes de sugerir:
   - confira se já existe um índice parecido (`db-explore-schema`, passo 3): estender é melhor que duplicar;
   - considere o custo de escrita da tabela (`db-monitor-queries`: escritas e `user_updates`);
   - no SQL Server, use as sugestões de índice faltando como pista, nunca copie sem revisar (elas ignoram a ordem das colunas e índices existentes).

## Formato do script

Sempre idempotente e comentado, para o humano revisar e rodar:

```sql
-- Motivo: <achado> (<fonte: plano / Query Store / regra SR005>)
-- Efeito esperado: <ex.: Clustered Index Scan de 3,7 mi linhas → Index Seek>
-- Risco: <ex.: lock de escrita durante a criação; ~200 MB em disco>
-- SQL Server
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Posts_OwnerUserId' AND object_id = OBJECT_ID('dbo.Posts'))
    CREATE INDEX IX_Posts_OwnerUserId ON dbo.Posts (OwnerUserId) INCLUDE (Score) WITH (ONLINE = ON);
-- PostgreSQL
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_posts_owner_user_id ON posts (owner_user_id) INCLUDE (score);
```

(`ONLINE = ON` só existe nas edições Enterprise e Developer. Em outras edições, omita e avise sobre o lock.)

## Saída

```markdown
## Correção: <alvo>
**Achado:** <1 linha, com a fonte>
**Proposta:** <reescrita | índice | estatística>
<SQL antes / depois, ou script>
**Validação:** regras OK · plano estimado <antes → depois> · semântica <igual | muda: …>
**Como aplicar:** <quem roda, onde, janela recomendada>. Depois, rode `db-monitor-queries` para medir.
```

Se nenhuma correção se justificar, diga isso. "Não mexer" é uma resposta válida.

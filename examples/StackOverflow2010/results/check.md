# Conformidade: StackOverflow2010 · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 4/4 passando

Nenhum drift: 40 colunas (Users 14, Posts 20, Comments 6), 3 chaves primárias (`Users.Id`, `Posts.Id`, `Comments.Id`, conferidas em `sys.indexes`) e 6 relacionamentos conferem. Os 6 relacionamentos são `origem: inferido` e o banco continua sem nenhuma FK (`sys.foreign_keys` vazio), então nada a cobrar. Não há `unique: true` nem faixas/`enum` vindos de CHECK no contrato (o banco não tem CHECK).

## Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| users_volume | > 0 | 299.398 | passou |
| users_ultimo_acesso_apos_criacao | = 0 | 0 | passou |
| posts_volume (catálogo) | > 0 | 3.729.195 | passou |
| comments_volume (catálogo) | > 0 | 3.875.183 | passou |

## Ressalvas (não mudam o veredito)
- O contrato é fino de propósito: as regras de órfãos e de nulos de `Posts` (6,7 GB) e `Comments` (1,3 GB) não foram escritas porque testá-las exige varrer essas tabelas, que não têm índice nas colunas de join, e não houve autorização para isso. O veredito vale só para o que o contrato promete.
- Problema conhecido em `limitations`, fora das regras: pela estatística de `Posts.OwnerUserId` (amostra de 1,8%), ~101,9 mil posts têm `OwnerUserId = 0`, que não existe em `Users.Id`. Afeta `top_users_2009.sql` e `top_users_2009_fixed.sql` (esses posts somem do ranking, o que é aceitável para um ranking de usuários, mas não confirmado nos dados).

## O que fazer
- Antes de promover a `active`: dono/time, SLA (dados estáticos até 2010-12-31: sugestão "sem atualização"), confirmação das colunas `restricted` de `Users` e decisão sobre `OwnerUserId = 0`.
- Se autorizarem a varredura (fora do horário de uso), testar e acrescentar `Comments.PostId -> Posts.Id` sem órfãos e `Posts.OwnerUserId` sem NULL.

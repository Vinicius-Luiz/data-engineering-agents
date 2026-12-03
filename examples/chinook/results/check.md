# Conformidade: chinook · 2026-12-03 · contrato v0.1.0 (draft)
**Veredito: CUMPRE** · drift: 0 · regras: 5/5 passando

Nenhum drift: 23 colunas, 6 PKs e 5 relationships conferem com o banco (SQL de `tools/contract_compile.py` + catálogo de chaves do `db-explore-schema`). O contrato não usa CHECK (o banco não tem nenhuma). As 3 FKs para tabelas fora do contrato (`invoice_line.invoice_id`, `track.media_type_id`, `playlist_track.playlist_id`) existem e estão citadas nas descrições.

| regra | esperado | obtido | resultado |
|---|---|---|---|
| track_nao_vazia | > 0 | 3503 | OK |
| track_album_id_sem_nulos | = 0 | 0 | OK |
| track_genre_id_sem_nulos | = 0 | 0 | OK |
| invoice_line_nao_vazia | > 0 | 2240 | OK |
| preco_venda_igual_preco_catalogo (warning) | = 0 | 0 | OK |

Para promover a `active`: o humano precisa preencher dono/time, SLA e confirmar a regra `preco_venda_igual_preco_catalogo` (contract-generate).

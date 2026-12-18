# Conformidade: chinook · 2026-12-18 · origem, bronze, prata e ouro

| camada | contrato | carga | veredito | drift | regras | completude |
|---|---|---|---|---|---|---|
| [Origem](#origem) (PostgreSQL `chinook`) | [`contract.odcs.yaml`](../../contracts/chinook/contract.odcs.yaml) v0.1.0 (draft) | ao vivo | **CUMPRE** | 0 | 5/5 | chaves 6/6 PK, 5/5 FK |
| [Bronze](#bronze) | o mesmo | 2026-12-18 | **CUMPRE** | 0 | 11/11 | 6/6 tabelas |
| [Prata](#prata) | o mesmo | 2026-12-18 | **CUMPRE** | 0 | 11/11 | 6/6 tabelas |
| [Ouro](#ouro) | [`contract-gold.odcs.yaml`](../../contracts/chinook/contract-gold.odcs.yaml) v0.1.0 (draft) | 2026-12-18 | **NÃO CUMPRE** | 0 | 15/16 | (nas reconciliações) |

**Onde nasceu a falha:** na **receita** [`genre_revenue_breakdown.sql`](../../pipelines/gold/chinook/genre_revenue_breakdown.sql). Origem, bronze e prata têm os mesmos 2.240 registros de venda e somam 2.328,60; a receita, rodada sobre esses dados corretos, devolve 5.738,28. O defeito está explicado no [`review.md`](review.md) (join com `playlist_track`). Os dois contratos estão em `draft`: as promessas ainda não foram assinadas por um humano.

---

## Origem

*Conformidade: chinook · 2026-12-18 · contrato v0.1.0 (draft)*
**Veredito: CUMPRE** · drift: 0 · regras: 5/5 passando

- **Schema drift:** nenhum. As 6 tabelas e as 23 colunas do contrato conferem em tipo, tamanho e nulidade.
- **Chaves:** as 6 PKs do contrato existem no banco com as mesmas colunas (`playlist_track`: `(playlist_id, track_id)`), e os 5 relacionamentos declarados têm FK (`album.artist_id`, `track.album_id`, `track.genre_id`, `invoice_line.track_id`, `playlist_track.track_id`).
- `info`: 3 FKs apontam para tabelas fora do contrato (`track.media_type_id`, `invoice_line.invoice_id`, `playlist_track.playlist_id`); o contrato já as cita nas descrições, então não há nada desatualizado.
- **Regras:** `track_nao_vazia` (3.503), `track_album_id_sem_nulos` (0), `track_genre_id_sem_nulos` (0), `invoice_line_nao_vazia` (2.240), `preco_venda_igual_preco_catalogo` (0 divergências, `warning`): todas passam.

---

## Bronze

*Conformidade da bronze: chinook · 2026-12-18 · contrato v0.1.0 (draft)*
**Veredito: CUMPRE** · drift: 0 · regras: 11/11 (com obrigatorias.*) · completude: 6/6 tabelas

- **Schema drift:** nenhum (em Parquet, compara só colunas e tipos).
- **Regras:** as 5 do contrato e as 6 `obrigatorias.<tabela>` (0 nulos em colunas `required`) passam; na origem também passam (`anterior`: passa).

### Completude (bronze × origem)
| tabela | load_date | bronze | origem | resultado |
|---|---|---|---|---|
| public.artist | 2026-12-18 | 275 | 275 | conforme |
| public.album | 2026-12-18 | 347 | 347 | conforme |
| public.genre | 2026-12-18 | 25 | 25 | conforme |
| public.track | 2026-12-18 | 3.503 | 3.503 | conforme |
| public.invoice_line | 2026-12-18 | 2.240 | 2.240 | conforme |
| public.playlist_track | 2026-12-18 | 8.715 | 8.715 | conforme |

PK sem repetição na bronze: 0 duplicatas nas 6 tabelas (`COUNT(*) = COUNT(DISTINCT <pk>)`).

---

## Prata

*Conformidade da prata: chinook · 2026-12-18 · contrato v0.1.0 (draft)*
**Veredito: CUMPRE** · drift: 0 · regras: 11/11 (com obrigatorias.*) · completude: 6/6 tabelas

- **Schema drift:** nenhum.
- **Regras:** as mesmas 11 da bronze passam (`anterior`: passa).
- `info`: o `changes` do `_load.json` está vazio nas 6 tabelas: o [padrão do lake](../../docs/padrao-lake.md) não mudou nenhum valor (nenhum texto com espaço nas pontas, texto vazio, fuso ou inteiro sem sinal).

### Completude (prata × bronze)
| tabela | load_date | prata | bronze | resultado |
|---|---|---|---|---|
| public.artist | 2026-12-18 | 275 | 275 | conforme |
| public.album | 2026-12-18 | 347 | 347 | conforme |
| public.genre | 2026-12-18 | 25 | 25 | conforme |
| public.track | 2026-12-18 | 3.503 | 3.503 | conforme |
| public.invoice_line | 2026-12-18 | 2.240 | 2.240 | conforme |
| public.playlist_track | 2026-12-18 | 8.715 | 8.715 | conforme |

---

## Ouro

*Conformidade do ouro: chinook · 2026-12-18 · contrato v0.1.0 (draft)*
**Veredito: NÃO CUMPRE** · drift: 0 · regras: 15/16 (com obrigatorias.*)

- **Schema drift:** nenhum. As 4 tabelas existem (o `gold_build.py` não barrou nenhuma receita) e as colunas conferem.
- **Atualidade:** as 4 tabelas com `load_date` 2026-12-18, lendo a prata de 2026-12-18.

### Regras de qualidade
| regra | esperado | obtido | resultado |
|---|---|---|---|
| obrigatorias.genre_revenue_breakdown | 0 | 0 | passa |
| genre_revenue_breakdown_tem_linhas | > 0 | 24 | passa |
| genre_revenue_breakdown_grao_unico | 0 | 0 | passa |
| **receita_por_genero** | 0 | **24** | **falha** (`error`) |
| obrigatorias.top_artists_revenue | 0 | 0 | passa |
| top_artists_revenue_tem_linhas | > 0 | 10 | passa |
| top_artists_revenue_grao_unico | 0 | 0 | passa |
| receita_por_artista | 0 | 0 | passa |
| obrigatorias.artists_catalog_coverage | 0 | 0 | passa |
| artists_catalog_coverage_tem_linhas | > 0 | 110 | passa |
| artists_catalog_coverage_grao_unico | 0 | 0 | passa |
| artista_listado_sem_venda | 0 | 0 | passa |
| obrigatorias.unsold_tracks_audit | 0 | 0 | passa |
| unsold_tracks_audit_tem_linhas | > 0 | 1.519 | passa |
| unsold_tracks_audit_grao_unico | 0 | 0 | passa |
| faixa_listada_sem_venda | 0 | 0 | passa |

### Reconciliação com a prata
| regra | tabela | o que promete | resultado |
|---|---|---|---|
| receita_por_genero | gold.genre_revenue_breakdown | receita de cada gênero = receita das linhas de venda do gênero na prata | **falha: 24 de 24 gêneros diferentes** |
| receita_por_artista | gold.top_artists_revenue | receita de cada artista = receita das suas faixas na prata | passa |
| artista_listado_sem_venda | gold.artists_catalog_coverage | nenhum artista listado tem venda | passa |
| faixa_listada_sem_venda | gold.unsold_tracks_audit | nenhuma faixa listada tem venda | passa |

**O tamanho do erro** (ouro × a mesma conta feita na prata, sem playlists):

| gênero | ouro | prata | fator |
|---|---|---|---|
| Rock | 2.045,34 | 826,65 | 2,47 |
| Latin | 960,30 | 382,14 | 2,51 |
| Metal | 645,48 | 261,36 | 2,47 |
| Alternative & Punk | 626,67 | 241,56 | 2,59 |
| Classical | 186,12 | 40,59 | 4,59 |
| … (24 gêneros) | | | de 2,00 a 4,59 |
| **soma** | **5.738,28** | **2.328,60** | **2,46** |

O `total_faturas` bate nos 24 gêneros (é `COUNT(DISTINCT)`, imune à duplicação): só a receita está errada. O gênero Opera não aparece porque não tem nenhuma venda (correto).

**Onde nasceu:** na receita. A mesma query rodada direto na origem PostgreSQL também dá 2.045,34 para o Rock, e as camadas anteriores cumprem o contrato. Causa e correção: achado 🔴 de `genre_revenue_breakdown.sql` no [`review.md`](review.md).

**Quem é afetado:** o relatório trimestral de licenciamento enviado às gravadoras (`consumidoPor` da tabela).

### O que fazer
- **Humano:** aprovar a correção da receita proposta no [`review.md`](review.md) e decidir o que "playlists ativas" significa (o contrato da origem diz que esse atributo não existe). Até lá, `gold.genre_revenue_breakdown` não deve alimentar o relatório.
- Para registrar desde quando o relatório sai inflado e quem já recebeu o número, rode a `contract-triage`.
- As outras 3 tabelas do ouro cumprem o contrato e podem ser usadas.

---
name: contract-diff
description: Compara duas versões de um contrato ODCS (ex.: a do git e a editada, ou o contrato e uma proposta de mudança), classifica cada mudança como quebra, compatível ou só documentação, confere se a versão foi incrementada do jeito certo e diz quais consumidores são afetados. Use antes de aprovar ou publicar uma mudança de contrato ou de schema.
---

# contract-diff

Um contrato é uma promessa para quem **lê** o dado. Este diff responde: **esta mudança quebra alguém?** Compara arquivos, sem consultar o banco. Para comparar o contrato com o banco real, use o `contract-check`.

## 1. Obtenha as duas versões

| Situação | Antiga | Nova |
|---|---|---|
| Contrato editado e não commitado | `git show HEAD:examples/<banco>/results/contract.odcs.yaml` | o arquivo atual |
| Proposta de mudança | o contrato atual | o arquivo proposto |
| Banco mudou (detectado pelo `contract-check`) | o contrato atual | o rascunho gerado pelo `contract-generate` hoje |

Para não confundir os arquivos, salve a antiga em `$env:TEMP`.

## 2. Compare elemento por elemento

Pareie tabelas por `name` e colunas por `name` dentro da tabela. Uma coluna que some e outra com o mesmo tipo que aparece na mesma tabela **é provavelmente um renome**: trate como remoção + adição (quebra) e diga que parece renome.

Classifique cada diferença pela tabela abaixo. A perspectiva é sempre a do **consumidor**:

| Mudança | Classe |
|---|---|
| Tabela ou coluna removida (ou renomeada) | 🔴 **quebra** |
| `logicalType` mudou | 🔴 **quebra** |
| `required: true` → `false` (a coluna passa a aceitar NULL) | 🔴 **quebra** |
| `primaryKey` / `unique` removidos ou PK com outras colunas | 🔴 **quebra** |
| Relationship removido | 🔴 **quebra** |
| Regra de `quality` removida ou afrouxada (ex.: `mustBe: 0` → `mustBeLessThan: 100`) | 🔴 **quebra** (a garantia ficou mais fraca) |
| `maxLength` aumentou; valor novo num `enum`; faixa (`minimum`/`maximum`) ampliada | 🟡 **atenção**: consumidores que validam tamanho ou valores podem falhar |
| SLA piorou (frequência menor, latência maior, retenção menor) | 🔴 **quebra** |
| Tabela ou coluna nova; regra nova ou mais rígida; `required: false` → `true`; relationship novo; `maxLength` diminuiu | 🟢 **compatível** |
| `description`, `businessName`, `tags`, `customProperties`, `classification`, exemplos | ⚪ **documentação** |
| `status` mudou (ex.: `draft` → `active`) | ⚪ registre: a partir de `active`, quebras exigem aviso aos consumidores |

## 3. Confira a versão (semver do contrato)

| Pior mudança encontrada | A partir de 1.0.0 | Antes de 1.0.0 (contrato ainda instável) |
|---|---|---|
| 🔴 quebra | **major** (1.4.2 → 2.0.0) | **minor** (0.1.0 → 0.2.0) |
| 🟡 atenção ou 🟢 compatível | **minor** (1.4.2 → 1.5.0) | **patch** ou minor |
| ⚪ só documentação | **patch** (1.4.2 → 1.4.3) | patch |

Versão não incrementada, ou incrementada menos do que deveria → 🔴 achado: "a mudança quebra consumidores, mas a versão diz que não".

## 4. Impacto nos consumidores

Para cada quebra ou atenção, use o `consumidoPor` da tabela e **procure o nome da coluna** nos arquivos consumidores (Grep). Assim você separa:
- **afetado:** o consumidor usa a coluna (cite arquivo e linha);
- **não afetado:** o consumidor lê a tabela, mas não aquela coluna.

Consumidores com `SELECT *` (ou `t.*`) não citam a coluna, mas **são afetados** por qualquer remoção, renome ou mudança de tipo: a saída deles muda de forma. Procure também `\*` nos arquivos. Se a tabela não tiver `consumidoPor`, diga que o impacto é desconhecido.

Confira também a **coerência interna** da versão nova: regras de `quality` cujo SQL cita uma coluna removida ou renomeada, e relationships que apontam para colunas que não existem mais.

## Saída

```markdown
## Contract diff: <banco> · v<antiga> → v<nova>
**Veredito:** QUEBRA | COMPATÍVEL | SÓ DOCUMENTAÇÃO · versão: OK | deveria ser <x.y.z>
### 🔴 Quebras
| tabela.coluna | mudança | consumidores afetados (arquivo:linha) |
### 🟡 Atenção
### 🟢 Compatíveis
### ⚪ Documentação
(uma linha por item; omita seções vazias)
**Antes de publicar:** <ex.: avisar os donos de X e Y; manter a coluna antiga por N dias como deprecated>
```

Sugira sempre a alternativa sem quebra quando houver: adicionar a coluna nova e marcar a antiga com `deprecated: true` por um período, em vez de renomear direto.

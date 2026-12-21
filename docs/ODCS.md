# Como ler um contrato ODCS

## O que é o ODCS

Um **contrato de dados** é a promessa de quem produz um dado para quem o usa: quais tabelas existem, o que cada coluna significa, quais regras o dado cumpre e quem responde por ele.

Sem um padrão, cada time escreve essa promessa do seu jeito: uma página de wiki, uma planilha, um YAML inventado. Nenhuma ferramenta consegue ler todas. O **ODCS** (Open Data Contract Standard) resolve isso com **um único formato**: um arquivo YAML, conferido por um JSON Schema oficial. Assim, editor, validação, catálogo e agentes de IA leem o mesmo arquivo.

```mermaid
flowchart LR
  subgraph S["Sem padrão"]
    W[wiki] ~~~ P[planilha] ~~~ Y["YAML próprio"]
  end
  subgraph O["Com ODCS"]
    C["contrato.odcs.yaml"] --> E[editor]
    C --> V["validação e CI"]
    C --> K[catálogo]
    C --> A["agentes de IA"]
  end
```

**De onde veio.** O formato nasceu no PayPal, como modelo interno de contrato. Desde 2023 ele é mantido pelo **Bitol**, um projeto da Linux Foundation. A versão 3 abriu o padrão para a comunidade, e o Data Contract Specification foi incorporado a ele.

## O que cabe num contrato

O padrão tem seções para três assuntos. Este projeto usa as do primeiro grupo e deixa o resto para o humano preencher quando houver dono e SLA:

```mermaid
flowchart TB
  C["contrato ODCS"] --> D["Descrever o dado"]
  C --> R["Quem responde"]
  C --> U["Como usar"]
  D --> D1["fundamentos: id, nome, versão, status"]
  D --> D2["schema: tabelas e colunas"]
  D --> D3["qualidade: regras"]
  R --> R1["time e suporte"]
  U --> U1["servidores"]
  U --> U2["SLA, papéis, preço, termos"]
  U --> U3["contexto para IA"]
  classDef usado fill:#d6f5d6,stroke:#2e7d32
  class D1,D2,D3,U1 usado
```

Em verde, o que os contratos daqui já trazem.

---

## Os contratos deste projeto

Os contratos do projeto ficam em `contracts/<banco>/` e seguem o padrão [ODCS v3.2.0](https://bitol-io.github.io/open-data-contract-standard/latest/). Cada banco tem:

- `contract.odcs.yaml`: a **origem**. O mesmo contrato confere o banco, a bronze e a prata, porque as camadas mantêm os nomes.
- `gold/<tabela>.odcs.yaml`: o **ouro**, **um contrato por tabela**. Cada tabela é um produto de dados, gerado por uma query de `pipelines/gold/<banco>/`, com dono, status e problemas conhecidos próprios.

Um contrato por tabela mantém cada arquivo pequeno (~1 mil tokens): o agente lê só o que a pergunta precisa, em vez do banco inteiro. Para achar a tabela, ele começa pelo [contracts/INDEX.md](../contracts/INDEX.md), uma linha por contrato, gerado por `tools/contract_index.py` (o CI falha se ele estiver desatualizado).

Os dois tipos têm os mesmos 4 blocos. O que muda é o servidor e o tipo de regra. Os exemplos abaixo são do db_employees.

## 1. Cabeçalho: quem é o contrato

| Parâmetro | Exemplo | Para que serve |
|---|---|---|
| `apiVersion` | `v3.2.0` | Versão do padrão ODCS |
| `kind` | `DataContract` | Tipo do documento |
| `id` | `db_employees-rh` | Identificador fixo |
| `version` | `0.2.0` | Versão do contrato. Sobe a cada mudança |
| `name` | nome legível | — |
| `status` | `draft` | Vira `active` só quando o humano assina |

São **duas versões** diferentes: `apiVersion` é a versão do padrão (muda quando o ODCS muda); `version` é a do contrato (muda quando a promessa muda). O `status` segue um ciclo de vida:

```mermaid
flowchart LR
  proposed --> draft --> active --> deprecated --> retired
```

Aqui, o agente escreve `draft`; só o humano promove para `active`.

## 2. `description`: o que o dado significa

| Parâmetro | O que diz |
|---|---|
| `purpose` | Para que os dados existem |
| `usage` | Como usar corretamente. Ex.: "vigente = `to_date = '9999-01-01'`", "lotação de um dia é válida" |
| `limitations` | O que está fora do contrato e os **problemas conhecidos** que esperam decisão humana |

## 3. `servers`: onde o dado está

| Origem | Ouro |
|---|---|
| `type: postgresql`, `host`, `port`, `database`, `schema` | `type: local`, `path` (os Parquet do lake), `format: parquet` |

## 4. `schema`: uma entrada por tabela

### Nível da tabela

| Parâmetro | O que é |
|---|---|
| `name` / `physicalName` | Nome lógico e nome real (`employees.salary`, `gold.department_salary_benchmark`) |
| `physicalType` | `table` |
| `description` | O que a tabela guarda |
| `dataGranularityDescription` | O grão: "uma linha por funcionário e período". Só na origem |
| `customProperties` → `consumidoPor` | Quem usa a tabela (queries ou áreas). O `contract-diff` e a triagem leem isso para saber quem é afetado |
| `authoritativeDefinitions` | Só no ouro: aponta a query que gera a tabela (`type: transformationImplementation`, `url: pipelines/gold/...sql`) |

### `properties`: uma entrada por coluna

| Parâmetro | O que é |
|---|---|
| `name` | Nome da coluna |
| `physicalType` | Tipo real no banco (`integer`, `character varying(40)`, `bigint`) |
| `logicalType` | Tipo neutro (`string`, `integer`, `number`, `date`), para pessoas e ferramentas. É o que permite comparar plataformas diferentes: o mesmo `integer` é `int4` no PostgreSQL e `int` no SQL Server |
| `logicalTypeOptions` | Restrições do tipo: `maxLength`, `enum` (ex.: M/F), `multipleOf` (ex.: centavos exatos) |
| `required` | Não aceita nulo |
| `primaryKey` / `primaryKeyPosition` | Faz parte da chave, e em que posição |
| `unique` | Valor único (ex.: `dept_name`) |
| `relationships` → `to` | Chave estrangeira. Só na origem |
| `classification` | Sensibilidade (`restricted` em nome, nascimento, salário). Só na origem |
| `description` | Significado da coluna |

### `quality`: as regras

| Parâmetro | O que é |
|---|---|
| `id` / `name` / `description` | Identificador, nome legível e o valor observado quando a regra foi testada |
| `type: sql` + `query` | Regra escrita em SQL, que devolve um número |
| `metric` + `arguments` | Regra pronta do ODCS, sem SQL: `rowCount`, `duplicateValues` (com as colunas em `arguments`) |
| `mustBe` / `mustBeGreaterThan` | O resultado esperado (`= 0`, `> 0`) |
| `dimension` | O que a regra mede: `consistency`, `completeness`, `uniqueness`, `accuracy` |
| `severity` | `error` ou `warning` |

Exemplo de regra do ouro:

```yaml
quality:
  - id: department_salary_benchmark_grao_unico
    name: Uma linha por departamento
    metric: duplicateValues
    arguments:
      properties: [departamento]
    mustBe: 0
    dimension: uniqueness
    severity: error
```

## A diferença que importa

- **Origem:** as regras são **invariantes do dado**. Ex.: "um salário vigente por pessoa", "períodos sem sobreposição". Uma regra que falha no dado real não entra no contrato: vai para `limitations`, e o humano decide se o erro é do dado ou da regra.
- **Ouro:** cada tabela tem três tipos de regra:
  1. `_tem_linhas`: a tabela não está vazia (`rowCount`);
  2. `_grao_unico`: o grão prometido (`duplicateValues`);
  3. uma **reconciliação**: um SQL que recalcula na prata o que a query promete e conta as diferenças.

  A reconciliação **continua no contrato mesmo falhando**, porque o defeito é da query, não da promessa. Ex.: `headcount_atual_por_departamento` falha nos 7 departamentos porque a query conta lotações antigas.

## Contexto para IA (ODCS v3.2)

A versão 3.2 trouxe um bloco feito para agentes de IA. Ele resolve um problema comum: o agente não sabe que existe uma tabela pronta e escreve a consulta direto na camada crua. Este projeto ainda não usa o bloco; o exemplo abaixo é válido no schema e usa números reais do ouro do db_employees:

```yaml
- name: department_salary_benchmark
  synonyms:                           # termos de negócio que apontam para esta tabela
    - synonym: headcount por departamento
    - synonym: quadro de funcionários
  context:
    instructions: >-                  # como o agente deve usar a tabela
      Use esta tabela para headcount e salário médio atuais por departamento.
      Não recalcule a partir da bronze ou da origem.
    verifiedStatements:               # perguntas que a tabela responde, com a resposta conferida
      - question: Quantos funcionários Sales tem hoje?
        answer: "37.701 (soma de total_funcionarios onde departamento = 'Sales')"
    constraints:                      # o que o agente NÃO pode fazer
      - constraint: "Não mostre salário de uma pessoa: só agregados por departamento."
```

| Campo | Para que serve |
|---|---|
| `synonyms` | Liga o vocabulário do negócio ("headcount") à tabela certa |
| `context.instructions` | A instrução de uso, como um prompt restrito àquela tabela |
| `context.verifiedStatements` | Perguntas canônicas e respostas conferidas, que servem de teste para o agente |
| `context.constraints` | O que o agente não pode fazer com o dado |

O bloco é opcional e pode ficar no contrato inteiro ou em cada tabela.

## Como conferir

```powershell
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json contracts/*/*.odcs.yaml   # o YAML é ODCS válido?
.\.venv\Scripts\python tools/contract_compile.py contracts/db_employees/contract.odcs.yaml               # o SQL que confere o contrato
```

Para saber se o dado cumpre o contrato, peça à IA: "o db_employees cumpre o contrato?".

---

## Referências

- Simon Harrer, [The Open Data Contract Standard from Bitol](https://www.entropy-data.com/learn/entropy-explains-odcs) (Entropy Explains, episódio 14, Entropy Data, 19/11/2026): explicação em slides e vídeo, base das seções "O que é o ODCS" e "Contexto para IA".
- [Especificação oficial do ODCS](https://bitol-io.github.io/open-data-contract-standard/latest/) (Bitol, Linux Foundation).
- `tools/odcs-json-schema-v3.2.0.json`: o JSON Schema oficial, de onde saem os nomes dos campos e os valores de `status`.

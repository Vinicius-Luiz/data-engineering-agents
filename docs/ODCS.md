# Como ler um contrato ODCS

Os contratos do projeto ficam em `contracts/<banco>/` e seguem o padrão [ODCS v3.2.0](https://bitol-io.github.io/open-data-contract-standard/latest/). Cada banco tem dois:

- `contract.odcs.yaml`: a **origem**. O mesmo contrato confere o banco, a bronze e a prata, porque as camadas mantêm os nomes.
- `contract-gold.odcs.yaml`: o **ouro**, as tabelas geradas pelas queries de `pipelines/gold/<banco>/`.

Os dois têm os mesmos 4 blocos. O que muda é o servidor e o tipo de regra. Os exemplos abaixo são do db_employees.

## 1. Cabeçalho: quem é o contrato

| Parâmetro | Exemplo | Para que serve |
|---|---|---|
| `apiVersion` | `v3.2.0` | Versão do padrão ODCS |
| `kind` | `DataContract` | Tipo do documento |
| `id` | `db_employees-rh` | Identificador fixo |
| `version` | `0.2.0` | Versão do contrato. Sobe a cada mudança |
| `name` | nome legível | — |
| `status` | `draft` | Vira `active` só quando o humano assina |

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
| `logicalType` | Tipo neutro (`string`, `integer`, `number`, `date`). É o que permite comparar plataformas diferentes |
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

## Como conferir

```powershell
.\.venv\Scripts\check-jsonschema --schemafile tools/odcs-json-schema-v3.2.0.json contracts/*/*.odcs.yaml   # o YAML é ODCS válido?
.\.venv\Scripts\python tools/contract_compile.py contracts/db_employees/contract.odcs.yaml               # o SQL que confere o contrato
```

Para saber se o dado cumpre o contrato, peça à IA: "o db_employees cumpre o contrato?".

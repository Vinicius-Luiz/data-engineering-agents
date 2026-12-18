# Padrão do lake: o que a camada prata garante

**Status: aprovado** em 2026-12-18 (proposto pelo agente a partir das 6 bronzes, aprovado pelo humano). Este documento é a especificação do `pipelines/silver_transform.py`: o código aplica exatamente estas regras, igual em toda tabela, e uma regra nova só entra aqui primeiro.

## O que a prata é

A bronze é uma cópia fiel da origem. A prata é a mesma tabela **limpa por regras fixas**, que não dependem do significado de negócio. Nomes de tabelas e colunas continuam os do contrato, para que **o mesmo contrato confira origem, bronze e prata**. Regra de negócio (o que é "vigente", o que conta como receita) não entra na prata: fica no ouro.

## Regras

| # | Regra | Por quê (evidência nas bronzes de 2026-12-18) |
|---|---|---|
| 1 | **Texto: tira espaços das pontas** | `nchar` do SQL Server chega com preenchimento (`'CM '` em 176 produtos do AdventureWorks); 1.531 títulos e 882 nomes de usuário do StackOverflow têm espaços sobrando |
| 2 | **Texto vazio vira nulo, exceto em coluna `required` do contrato** | "sem valor" está escrito de dois jeitos: 96.423 `AboutMe` vazios e 132.779 nulos no StackOverflow. Contar nulos dá número errado se os dois convivem. Em coluna que o contrato promete não nula, o vazio fica vazio: o padrão não pode quebrar uma promessa do contrato (emenda de 2026-12-18: o check da prata pegou 10 `Posts.Body` vazios virando nulo) |
| 3 | **Texto `'NULL'`, `'None'`, `'N/A'` é mantido** | são valores reais: 45 usuários do StackOverflow se chamam `none`, `Null`, `NULL`... Trocar por nulo apagaria nomes |
| 4 | **Timestamp com fuso vira UTC, sem fuso** | o pagila guarda `timestamptz`; o padrão do lake é um instante só, em UTC, para comparar bancos diferentes |
| 5 | **Timestamp sem fuso fica como veio** | SQL Server (`datetime`) e as datas do db_employees não dizem o fuso: converter seria inventar (decisão humana de 2026-12-18) |
| 6 | **Datas-sentinela são mantidas** | `9999-01-01` é a convenção de "vigente" do db_employees (207.114 lotações, 240.124 salários e cargos), documentada no contrato e usada pelas queries |
| 7 | **Inteiro sem sinal vira inteiro com sinal maior** | `tinyint` do SQL Server chega como `UTINYINT`; Spark e outras plataformas não têm tipo sem sinal |
| 8 | **Os demais tipos são mantidos** | `DECIMAL`, `FLOAT`, `DATE`, `BOOLEAN`, listas e binários passam sem conversão: mudar precisão é decisão de negócio (a regra 11 é a exceção decidida) |
| 9 | **PK duplicada faz a task falhar** | hoje há 0 duplicatas nas 35 tabelas. Se aparecer, escolher uma linha esconderia um defeito da carga: a task para e a triagem investiga |
| 10 | **Só a carga mais recente da bronze** | a prata é reconstruída da última `load_date`, no mesmo particionamento (`lake/silver/<banco>/<schema.tabela>/load_date=.../`) |
| 11 | **Ponto flutuante com casas exatas no contrato vira `DECIMAL`** | `FLOAT` guarda valor aproximado: o frete 32,38 do pedido 10248 do northwind fica 32.380001068115234, e os 830 fretes somam 64942.690048318356. Quando o contrato declara `logicalTypeOptions.multipleOf` (0.01 = centavos), a prata grava `DECIMAL(18,2)`, arredondado nessas casas. Decisão humana de 2026-12-18 para o dinheiro do northwind (`unit_price` e `freight`; `discount` é percentual e fica) |

## Pendências humanas (não entram como regra até alguém decidir)

- [ ] **`OwnerUserId = 0`** no StackOverflow e os **3 cadastros de teste** do db_employees: são problemas de negócio já levantados pela triagem; a prata não os corrige.

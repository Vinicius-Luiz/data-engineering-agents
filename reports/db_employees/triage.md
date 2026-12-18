# Triagem: db_employees · 2026-12-18 · contrato v0.1.0
**4 falhas triadas:** 2 DADO · 1 REGRA · 0 SCHEMA · 1 INDEFINIDO

Entrada: os três PROBLEMAS CONHECIDOS de `description.limitations` em [contract.odcs.yaml](../../contracts/db_employees/contract.odcs.yaml) (contrato em `draft`). O problema (1) tem dois grupos com perfis diferentes e virou duas entradas; os 3 cadastros sem lotação que ele conta (29.923 = 29.920 + 3) estão só na entrada do problema (3).

Janela dos dados (origem, PostgreSQL, hoje): `salary`, `title` e `department_employee` têm `from_date` de 1985-01-01 a 2002-08-01; `employee.hire_date` vai de 1985-01-01 a 2025-04-04, mas só por causa dos 3 cadastros de teste (o maior `hire_date` dos demais é 2000-01-28). A data mais recente do banco é 2002-08-01.

## (1a) Departamentos d008, d009 e d010 vazios e 29.920 funcionários nunca lotados · DADO (confiança média)
- **O que:** d008 (Logistic), d009 (Customers Relationship) e d010 (Architecture) têm 0 linhas em `department_employee` (os outros 7 têm de 17.346 a 85.707). 29.920 funcionários reais nunca tiveram lotação; 24.023 deles têm salário e cargo vigentes, ou seja, estão ativos e não aparecem em nenhum departamento.
- **Desde quando:** desde o começo da janela. Os nunca lotados são cerca de 10% dos admitidos em **todo** ano de 1985 a 1999 (de 9,7% a 10,7%), sem pico nem degrau.
- **Causa provável:** um bloco inteiro faltando na carga das lotações. Sustentam: (i) a proporção é constante por ano de admissão; (ii) o perfil é próprio: o cargo vigente dos 24.023 ativos é só Senior Staff (18.286), Staff (5.735) e Manager (2), nenhum engenheiro, enquanto os lotados têm todos os 7 cargos; (iii) consulta cruzada: os mesmos três departamentos também não têm nenhuma linha em `employees.department_manager` (tabela fora do contrato, lida só como evidência), que tem gerentes para d001 a d007. Nada liga uma pessoa a d008-d010, então não dá para afirmar que os 29.920 pertencem a esses departamentos: daí a confiança média.
- **Quem é afetado:**
  - `department_salary_benchmark.sql` (filtra o vigente): afetado. Omite os 24.023 ativos e os 3 departamentos; com o grupo (1b), o total da tabela é 207.114 de 240.124 pessoas com salário vigente (13,7% a menos). A média de quem está fora (67.579,06) é menor que a de quem está dentro (72.718,80).
  - `department_headcount_salary.sql`: afetado do mesmo jeito (só 7 departamentos). Além disso a receita não filtra a lotação vigente, e a regra `headcount_atual_por_departamento` do ouro falha nos 7 departamentos (soma 229.450 contra 207.114 lotações vigentes); esse defeito é da receita, não deste problema.
  - `active_engineers_headcount.sql`, `employee_total_compensation.sql`, `salary_full_extract.sql`, `salary_trend_2000_2009.sql`: não afetados (não leem lotação).
- **Próximo passo:** o time dono da carga confere na fonte se existem lotações (e gerentes) de d008-d010 e recarrega `department_employee`. Dado faltante se corrige na carga, sem script.

## (1b) 8.987 ativos com a última lotação encerrada · INDEFINIDO (confiança baixa)
- **O que:** 8.987 funcionários têm salário e cargo vigentes, já tiveram lotação, mas a última terminou (`to_date` diferente de 9999-01-01) e nenhuma nova começou. Somados aos 24.023 de (1a), dão os 33.010 ativos sem lotação vigente do contrato (240.124 − 207.114 = 33.010).
- **Desde quando:** o fim da última lotação cresce ano a ano: 7 em 1985, 282 em 1991, 1.028 em 1999, 1.176 em 2001 e 670 em 2002 (até 2002-08-01, fim da janela). É a forma de uma série normal de transferências, não um bloco.
- **Causa provável:** não separável com os dados. O perfil é diferente de (1a): os cargos vigentes são variados (Senior Engineer 4.040, Senior Staff 2.074, Engineer 1.457, Staff 709, Technique Leader 562, Assistant Engineer 145). Duas leituras: a pessoa foi transferida para um departamento cujas linhas faltam (DADO, mesma carga de 1a), ou o negócio aceita alguém ativo sem departamento (REGRA). Só 4 dos 8.987 começam um cargo novo no dia em que a lotação acaba, então a troca de cargo não explica.
- **Quem é afetado:** `department_salary_benchmark.sql` omite essas 8.987 pessoas; `department_headcount_salary.sql` as conta no departamento antigo, porque não filtra a lotação vigente.
- **Próximo passo:** pergunta para quem conhece o RH: "alguém com salário e cargo vigentes pode ficar sem departamento?" Sim = REGRA: o headcount por departamento nunca vai fechar com o total e isso vira convenção do contrato. Não = DADO: falta a lotação nova, e o time da carga procura junto com (1a).

## (2) Sobreposição de períodos em department_employee · REGRA (confiança alta)
- **O que:** não há sobreposição de períodos com duração: nenhum par de lotações do mesmo funcionário se cruza com `a.from_date < b.to_date AND b.from_date < a.to_date`. O que existe são 47 lotações de dia único (`from_date = to_date`); 13 delas começam no mesmo dia de outra lotação do mesmo funcionário e ficam "dentro" dela se as pontas contam (ex.: employee_id 91899, d005, 1999-12-19, com d004 começando no mesmo dia).
- **Desde quando:** espalhadas de 1986-07-14 a 1999-12-19, poucas por ano. Nenhuma é vigente.
- **Causa provável:** a regra tem defeito. A versão com `LAG(to_date) OVER (PARTITION BY employee_id ORDER BY from_date)`, igual à usada em `salary` e `title`, não é determinística quando duas lotações começam no mesmo dia: hoje deu **9** sem desempate, **0** desempatando por `to_date` crescente e **13** por `to_date` decrescente. O "9" do contrato é um desses sorteios.
- **Quem é afetado:** quem filtra a lotação vigente não lê essas linhas (`department_salary_benchmark.sql`: não afetado). `department_headcount_salary.sql` lê o histórico: 9 das 47 linhas são de pessoas com salário vigente (6 das 13 sobrepostas), então ela pode contar até 9 pessoas num departamento a mais: afetado, desprezível (menos de 0,01% de 229.450).
- **Próximo passo:** o dono do contrato reescreve a regra de forma determinística (comparação de pares em vez de `LAG`) e decide se lotação de dia único é válida: pela comparação estrita a regra passa (0); contando as pontas, falham 13 linhas. Nova versão do contrato passa pelo `contract-diff`.

## (3) Três cadastros sem salário, cargo nem lotação (ids 500000 a 500002) · DADO (confiança alta)
- **O que:** 3 de 300.027 funcionários. Não têm nenhuma linha em `salary`, `title` nem `department_employee`. São os únicos funcionários sem salário ou cargo algum.
- **Desde quando:** admitidos em 2024-04-01, 2024-06-01 e 2025-04-04, mais de 20 anos depois do fim da janela (2002-08-01) e do maior `hire_date` dos demais (2000-01-28). Os ids vêm logo depois do maior id do resto (499.999).
- **Causa provável:** cadastros de teste ou inserção manual: fora da janela, ids isolados e ausentes de todas as tabelas filhas (consulta cruzada por id nas três tabelas).
- **Quem é afetado:** nenhuma tabela do ouro tem esses ids (0 linhas em `active_engineers_headcount`, `employee_total_compensation` e `salary_full_extract`): todas as receitas que leem `employee` fazem `JOIN` com salário ou cargo. Afeta só quem conta o cadastro direto (`COUNT(*)` de `employee` dá 300.027 em vez de 300.024).
- **Próximo passo:** o time dono do cadastro confirma que são teste e os remove na fonte. Script para o humano revisar e rodar (não foi executado):

```sql
-- db_employees: remover 3 cadastros de teste (ids 500000-500002).
-- 1) Confira antes: deve voltar 3 linhas, todas com sal = tit = lot = 0.
-- SELECT e.id, e.hire_date,
--   (SELECT COUNT(*) FROM employees.salary s WHERE s.employee_id = e.id) AS sal,
--   (SELECT COUNT(*) FROM employees.title t WHERE t.employee_id = e.id) AS tit,
--   (SELECT COUNT(*) FROM employees.department_employee d WHERE d.employee_id = e.id) AS lot
-- FROM employees.employee e WHERE e.id BETWEEN 500000 AND 500002;
-- 2) Só se o passo 1 confirmar, numa transação:
-- BEGIN;
-- DELETE FROM employees.employee WHERE id BETWEEN 500000 AND 500002
--   AND hire_date >= DATE '2024-01-01';   -- deve apagar 3 linhas
-- COMMIT;   -- ou ROLLBACK se o número for outro
```

## Decisões para o humano
- [ ] (1a) Time da carga: conferir na fonte as lotações e gerentes de d008, d009 e d010 e recarregar `department_employee`. Até lá, todo headcount por departamento omite 24.023 ativos.
- [ ] (1b) RH: alguém ativo pode ficar sem departamento? A resposta decide se os 8.987 são DADO (junto com 1a) ou convenção do contrato.
- [ ] (3) Dono do cadastro: confirmar que os ids 500000-500002 são teste e rodar o script acima (ou excluí-los na carga).
- [x] (2) Regra reescrita no contrato v0.2.0 (`lotacao_sem_sobreposicao`, desempate por `to_date`, passa com 0). Lotação de dia único é válida (decisão humana).
- [ ] O contrato não tem dono: as decisões acima precisam de um antes de o contrato ir para `active`.

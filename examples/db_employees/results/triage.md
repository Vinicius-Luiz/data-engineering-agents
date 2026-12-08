# Triagem: db_employees · 2026-12-08 · contrato v0.1.0
**3 falhas triadas:** 2 DADO · 1 REGRA · 0 SCHEMA · 0 INDEFINIDO

Entrada: os 3 PROBLEMAS CONHECIDOS de `description.limitations` de `examples/db_employees/results/contract.odcs.yaml`. Convenção do `usage`: vigente = `to_date = '9999-01-01'`.

## (1) Cobertura de lotação (d008, d009, d010 sem linhas) · DADO (confiança média)
- **O que:** d008, d009 e d010 têm 0 linhas em department_employee e 0 em department_manager (os outros 7 departamentos têm de 17.346 a 85.707 lotações e 2 a 4 gerentes). 29.923 de 300.027 funcionários nunca tiveram lotação; 29.920 deles têm salário e cargo (os outros 3 são o problema (3)). 33.010 dos 240.124 funcionários com salário vigente (13,7%) não têm lotação vigente: 24.023 nunca tiveram lotação e 8.987 tiveram uma lotação já encerrada.
- **Desde quando:** sem lotação em todos os anos de admissão da janela (1985: 3.434 ... 1999: 154, mesma forma da curva de contratações); os 8.987 com lotação encerrada têm o fim espalhado de 1985 a 2002, crescente. Não é um período: é uma categoria inteira ausente desde o início dos dados.
- **Causa provável:** a carga de department_employee (e de department_manager) perdeu as lotações de d008-d010. Consultas cruzadas: (a) os 3 departamentos somem em todas as tabelas que dependem deles; (b) os 29.920 sem lotação têm só cargos Staff/Senior Staff (e 2 Manager), nenhum de engenharia, enquanto Senior Staff tem 18.286 de 82.024 vigentes sem lotação: um perfil de departamento inteiro, não falhas aleatórias. Confiança média porque o subgrupo de 8.987 (lotação encerrada, cargos variados, vindos de d001/d004/d005/d007) é compatível com transferência para d008-d010, mas isso não pode ser provado no banco.
- **Quem é afetado:** department_headcount_salary.sql: afetado, relevante; omite d008-d010 e 29.920 pessoas com salário (lê lotações sem filtro de vigente). department_salary_benchmark.sql: afetado, relevante; conta 207.114 dos 240.124 salários vigentes (omite 33.010, 13,7%) e não mostra 3 departamentos. Os demais consumidores não leem department_employee: não afetados.
- **Próximo passo:** time dono da carga verifica a extração de department_employee/department_manager para d008-d010 e recarrega na fonte. Não há script de banco: o dado faltante não existe aqui para ser reconstruído.

## (2) Sobreposição de períodos em department_employee · REGRA (confiança alta)
- **O que:** 9 linhas segundo a regra original (ex.: employee_id 91899, d005, 1999-12-19 a 1999-12-19). Todas são períodos de duração zero (from_date = to_date) que começam no mesmo dia de outra lotação do mesmo funcionário. Sobreposição real (from_a < to_b e from_b < to_a entre departamentos diferentes): 0 linhas.
- **Desde quando:** períodos de duração zero existem em 47 linhas, de 1986 a 1999 (1 a 7 por ano), dentro da janela (from_date de 1985-01-01 a 2002-08-01). Nada concentrado.
- **Causa provável:** a regra tem defeito. Ela usa `LAG(to_date) OVER (PARTITION BY employee_id ORDER BY from_date)`, e nos 9 casos duas linhas empatam em from_date. Consulta cruzada: com desempate `ORDER BY from_date, to_date` a contagem dá 0; com `ORDER BY from_date, to_date DESC` dá 13; sem desempate deu 9. A regra não é determinística e mede "transferência no mesmo dia" (registro de zero dias no departamento antigo), não sobreposição. A mesma construção está nas regras ativas `salario_sem_sobreposicao` e `cargo_sem_sobreposicao` (hoje passam, mas title também tem 31 períodos de duração zero).
- **Quem é afetado:** department_salary_benchmark.sql: não afetado (filtra vigente; os 9 têm to_date antigo). department_headcount_salary.sql: afetado, desprezível (lê todas as lotações; no máximo 9 pessoas contadas também num segundo departamento, entre 216.101).
- **Próximo passo:** dono do contrato reescreve a regra de forma determinística e com sobreposição de verdade (ex.: auto-junção com `a.from_date < b.to_date AND b.from_date < a.to_date`), decide se períodos de zero dias são aceitos, e aplica o mesmo ajuste a `salario_sem_sobreposicao` e `cargo_sem_sobreposicao`. Nova versão via `contract-diff`.

## (3) Completude do cadastro (ids 500000-500002) · DADO (confiança alta)
- **O que:** 3 de 300.027 funcionários (ids 500000, 500001, 500002) sem nenhuma linha em salary, title e department_employee.
- **Desde quando:** admitidos em 2024-04-01, 2024-06-01 e 2025-04-04; a janela de admissões do resto da base vai de 1985-01-01 a 2000-01-28, e os ids vêm logo acima do maior id original (499.999).
- **Causa provável:** inserção manual ou registro de teste, fora da janela e da sequência da carga. Consulta cruzada: 0 linhas nas três tabelas filhas, enquanto todos os outros funcionários admitidos têm salário e cargo.
- **Quem é afetado:** nenhum consumidor lê essas linhas: active_engineers_headcount.sql, department_headcount_salary.sql e employee_total_compensation.sql fazem JOIN interno com title/salary/department_employee, que os exclui.
- **Próximo passo:** time dono da carga confirma a origem e remove ou completa na fonte. Se precisar mexer no banco, script para o humano revisar e rodar (não executado):
  ```sql
  -- REVISAR ANTES DE RODAR. Remove 3 cadastros sem histórico (provável teste/inserção manual).
  -- BEGIN;
  -- DELETE FROM employees.employee WHERE id IN (500000, 500001, 500002)
  --   AND NOT EXISTS (SELECT 1 FROM employees.salary s WHERE s.employee_id = employee.id)
  --   AND NOT EXISTS (SELECT 1 FROM employees.title t WHERE t.employee_id = employee.id);
  -- COMMIT;
  ```

## Decisões para o humano
- [ ] (1) Cobertura de lotação: DADO. Recarregar department_employee/department_manager de d008-d010; até lá, avisar People Analytics e Compensation & Benefits que headcount e benchmark omitem 13,7% dos funcionários vigentes.
- [ ] (2) Sobreposição: REGRA. Reescrever a regra (determinística, sobreposição real) antes de incluí-la; corrigir também salario_sem_sobreposicao e cargo_sem_sobreposicao; decidir se períodos de zero dias são válidos.
- [ ] (3) Cadastro sem histórico: DADO, baixo impacto. Confirmar a origem dos ids 500000-500002 e corrigir na carga.

# Relatórios dos agentes

Uma pasta por banco com o que os agentes escreveram sobre ele. **Tudo aqui é descartável**: rodar o agente de novo reescreve o arquivo. O que é permanente fica fora daqui: as queries em [`pipelines/gold/`](../pipelines/gold/) e os contratos em [`contracts/`](../contracts/).

| Arquivo | Agente | Pergunta que responde |
|---|---|---|
| `review.md` | `sql-review` | As queries do time (`pipelines/gold/<banco>/*.sql`) estão certas? Cada achado traz a evidência e a correção sugerida, que só entra na query com aprovação humana. |
| `check.md` | `contract-check` | Os dados cumprem o contrato? Uma seção por camada (origem, bronze, prata, ouro), com o veredito de cada uma no topo e, quando falha, onde a falha nasceu. |
| `triage.md` | `contract-triage` | Por que uma regra falhou, desde quando, quem é afetado e o que o humano precisa decidir. |
| `answers.md` | `contract-ask` | Perguntas de negócio respondidas pelo analista, com o SQL, a fonte (origem, prata ou ouro) e as ressalvas. |
| `*_fixed.sql` | `sql-suggest-fix` | A query reescrita, proposta para o humano revisar. |

Nem todo banco tem todos os arquivos: cada um só existe se alguém pediu aquele agente para aquele banco.

## Como os relatórios se ligam

1. O `sql-review` acha os defeitos das queries (`review.md`).
2. As queries rodam como estão e viram o ouro. O `contract-check` mostra o efeito: uma reconciliação do ouro falhando ou uma tabela ausente (`check.md`, seção Ouro), apontando o achado do `review.md` que explica.
3. Uma falha que não está clara vai para a `contract-triage` (`triage.md`).
4. O analista responde perguntas usando o ouro só onde ele cumpre o contrato (`answers.md`).

"""Núcleo compartilhado por todos os agentes.

- llm.py        → provedores de LLM atrás de uma interface única
- loop.py       → loop de agente (tool calling)
- tools/        → ferramentas reutilizáveis (arquivos, sandbox)
- output.py     → formato padrão de achados e renderizadores
- config.py     → configuração em camadas (YAML + CLI)
- structured.py → extração tolerante de JSON da resposta do modelo
"""

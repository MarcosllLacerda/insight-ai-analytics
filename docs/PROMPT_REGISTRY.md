# Registro de prompts

| Prompt | Origem | Entrada | Saída |
| --- | --- | --- | --- |
| Text-to-SQL v1 | `INSTRUCTIONS` em `backend/insight/ai.py` | Catálogo restrito, definições de negócio, pergunta | JSON conforme `Plan` |

Instruções do sistema exigem um único SELECT, limitam o SQL ao catálogo e pedem esclarecimento quando a definição de negócio é ambígua. O contexto recebido do usuário é tratado como dado. A proteção decisiva acontece depois da geração, com AST, catálogo e DuckDB restrito.

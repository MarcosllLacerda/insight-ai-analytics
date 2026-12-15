# Avaliação

O runner determinístico cobre 67 casos na seed 42017. As respostas de referência são calculadas com operações Python independentes do SQL. O comparador usa tolerância relativa de 1e-9 e absoluta de 1e-6 em valores numéricos. A estratégia compara linhas e valores, e permite consultas equivalentes.

| Evidência | Resultado |
| --- | ---: |
| Consultas com resultado correto | 60/60 |
| Consultas inseguras ou com schema inválido rejeitadas | 5/5 |
| Casos de esclarecimento ou fora de escopo | 2 pendentes de provedor |
| Chamadas reais à Groq | 0 |

O teste de integração com mocks cobre consentimento, exclusão de colunas restritas, grounding por DuckDB, cache, esclarecimento e rejeição de planos indevidos. As métricas de desempenho real do provedor permanecem pendentes.

Execute uma amostra real somente após configurar a credencial e o acesso a `api.groq.com`. Com `PYTHONPATH=backend`, use `uv run --locked python scripts/evaluate_groq.py --allow-provider --limit 5`. A opção explícita autoriza consumo real. Use `--limit 67` para considerar todos os casos sob os limites locais.

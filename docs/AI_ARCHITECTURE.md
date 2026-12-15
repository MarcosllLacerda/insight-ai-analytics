# IA analítica

1. A pergunta autorizada recebe contexto tipado de esquema e definições semânticas.
2. O SDK Groq solicita um JSON com intenção, SQL opcional, hipóteses e indicação de esclarecimento.
3. Pydantic valida o plano e SQLGlot resolve as colunas contra o esquema autorizado.
4. DuckDB executa a consulta sob a mesma política local do SQL Studio.
5. A interface renderiza resultados e anexos de evidência diretamente a partir da execução.

O cache guarda planos validados por workspace, modelo, pergunta, esquema e hash de origem. Uma consulta de cache sempre reexecuta o SQL. Planejamento via provedor é medido com as contagens que o SDK relata. Reservas conservadoras evitam iniciar chamadas que ultrapassariam a cota e ficam contabilizadas quando uma falha não devolve consumo.

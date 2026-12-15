# Arquitetura

```mermaid
flowchart LR
    UI[React e Monaco] --> API[FastAPI]
    API --> Meta[(SQLite)]
    API --> Ingest[Ingestão e Polars]
    Ingest --> Local[(Parquet)]
    API --> Policy[SQLGlot]
    Policy --> Worker[Processo DuckDB]
    Local --> Worker
    Worker --> Evidence[Evidências e resultados]
    Evidence --> UI
    API --> Context[Contexto autorizado]
    Context --> Groq[Groq opcional]
    Groq --> Policy
```

A API valida escopo e entradas. O catálogo guarda UUID, hash, schema, origem, versão e tamanho. A importação publica um Parquet com nome derivado de UUID. Polars produz derivados após validação e persiste as operações e referências de origem. A prévia faz projeções e fatias em uma leitura lazy.

O motor cria uma conexão DuckDB e um processo descartáveis por consulta. Carrega via Arrow apenas as tabelas autorizadas pela AST, com threads, tempo, memória DuckDB e volume registrado limitados. SQLite em WAL persiste artefatos, preferências e histórico. Métricas e tabelas do frontend vêm de operações tipadas da API.

O servidor embutido pode servir os assets compilados. Em desenvolvimento, Vite redireciona `/api` à API local. Consulte [DECISIONS.md](DECISIONS.md).

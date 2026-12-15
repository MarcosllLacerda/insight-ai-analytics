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

A API valida escopo e entradas. O catálogo guarda UUID, hash, schema, origem, versão e tamanho. A API recebe multipart em arquivos temporários e copia cada original para o diretório do lote em blocos. SQLite registra a fila e a conclusão de cada arquivo. O importador determina um esquema global, escreve Parquet em grupos de linhas e publica os metadados do dataset e o resultado do arquivo na mesma transação. Após reiniciar, os jobs enfileirados retomam no primeiro arquivo pendente. Quando a opção de retenção está ativa, o original é associado ao dataset com hash de conteúdo e pode ser baixado ou removido separadamente. Polars produz derivados após validação e persiste as operações e referências de origem. A prévia faz projeções e fatias em uma leitura lazy.

O motor cria uma conexão DuckDB e um processo descartáveis por consulta. Carrega via Arrow apenas as tabelas autorizadas pela AST, com threads, tempo, memória DuckDB e volume registrado limitados. SQLite em WAL persiste artefatos, preferências e histórico. Métricas e tabelas do frontend vêm de operações tipadas da API.

O catálogo confirma relações muitos-para-um conferindo tipos, unicidade do lado de destino e a existência de todas as referências preenchidas na origem. A camada semântica executa métricas por agregações tipadas. Quando o contexto remoto é autorizado, relacionamentos verificados podem ser incluídos no contexto respeitando as colunas restritas.

O cache SQL é acionado no Studio e usa workspace, consulta validada, versões, hashes e página. Resultados materializados expiram após cinco minutos. Relatórios, gráficos e conversas com fontes registradas marcam quando o catálogo deixa de conter a versão usada.

O servidor embutido pode servir os assets compilados. Em desenvolvimento, Vite redireciona `/api` à API local. Consulte [DECISIONS.md](DECISIONS.md).

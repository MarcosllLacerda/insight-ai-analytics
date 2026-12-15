# Relatório de entrega

## Estado e arquitetura

O Insight executa o fluxo Demo e Local com onze módulos em português. FastAPI organiza operações e artefatos, Polars e Arrow processam dados colunares, SQLite guarda metadados e Parquet guarda tabelas imutáveis. DuckDB executa SQL em workers restritos. React, Recharts e Monaco formam a aplicação web. Groq pode ser habilitado separadamente. [Arquitetura](../ARCHITECTURE.md)

## Dados e análises

- Três conjuntos sintéticos, oito tabelas e 4.588 registros gerados com a seed 42017. [Contagens por tabela](DATA_SOURCES.md)
- Sete formatos importados em testes. A interface oferece prévia, conversão explícita de tipos, progresso por arquivo e cancelamento cooperativo. Arquivos já persistidos permanecem no catálogo. [Relatório de ingestão](../reports/DATA_INGESTION.md)
- Derivações registram origem, versão, hash, parâmetros e fontes adicionais. Foram exercitados deduplicação, join seguro e preservação do original. [Governança](DATA_GOVERNANCE.md)
- O varejo contém 12 colunas, quatro células ausentes, completude de 99,99% e duas duplicatas. A regra de região obrigatória contou quatro violações. [Qualidade](../reports/DATA_QUALITY.md)
- O modo exploratório oferece correlações, testes estatísticos selecionáveis, séries temporais e extremos. O teste IQR encontrou os três valores rotulados de operações. [Anomalias](../reports/ANOMALY_DETECTION.md)

## SQL, inteligência artificial e segurança

- SQL Studio executou agregações, CTEs, joins, janelas, consultas temporais e reconciliação. O benchmark passou 60/60 casos de resultado e rejeitou 5/5 casos de política, com dois casos de esclarecimento pendentes. [Consultas](../sql/reference.sql) · [Benchmark](sql-benchmark.json)
- Text-to-SQL valida JSON com Pydantic, restringe o catálogo e executa em DuckDB. Evidências incluem SQL, ID, tabelas, hashes, versões e linhas retornadas. Mocks validaram a cadeia e tentativas de injeção e acesso a coluna restrita. [Avaliação de IA](EVALUATION.md)
- O cache de planos é separado por workspace, modelo, contexto e versões, e reexecuta o SQL. O perfil usa cache em memória. Os limites locais de tokens e solicitações são configuráveis. [Consumo](../reports/TOKEN_USAGE.md)
- Nenhuma chamada real à Groq. A credencial e o acesso ao provedor são pré-requisitos de validação externa. O modo Demo executa operações determinísticas localmente. [Privacidade](PRIVACY.md)
- Testes exercitaram arquivos inválidos, limite de lote, isolamento lógico, cancelamento real do worker, SQL de escrita, consultas múltiplas, tabelas e colunas desconhecidas e leitura externa dentro de consultas. [Auditoria](TECHNICAL_AUDIT.md)

## Performance, testes e capturas

- Benchmark SQL observado: p50 de 6,73 ms, p95 de 10,36 ms e pico de 10,69 MiB de alocações Python medidas via tracemalloc. A medição não inclui a memória nativa do DuckDB. [Resultado SQL](sql-benchmark.json)
- Em 1 milhão de linhas sintéticas, a medição em processo registrou RSS de pico de 576,86 MiB e perfil frio de 902,90 ms. Há medições adicionais para 10 mil e 100 mil linhas. [Resultado colunar](performance-benchmark.json)
- 43 testes Python, lint, build e smoke passaram na instância Linux. Os sete testes Playwright, incluindo a rotina de captura, passaram. Os testes verificaram importação, exploração, qualidade, SQL e exportação, visualização, relatório e evidência local. Os dez notebooks foram executados em kernels reais.
- Os onze módulos têm capturas em viewport de 1440 px. A página inicial também tem captura em 390 px, com verificação de largura nos onze módulos. [Início](screenshots/01-home.png) · [Início móvel](screenshots/01-home-mobile.png) · [Demais capturas](screenshots)
- No Docker, o proxy exigiu a autoridade certificadora da nuvem. O build foi repetido com o certificado gerenciado como segredo temporário e validação TLS ativa. O contêiner não privilegiado iniciou, respondeu ao health check, serviu o frontend e retornou 2.602 linhas em uma contagem via SQL.

## Limites e execução

O ambiente é local e de usuário único. O acesso por workspace é lógico. Ingestão integralmente incremental, jobs persistentes, conectores adicionais, relatórios com seções reordenáveis, cobertura ampla de gráficos e testes estatísticos adicionais permanecem pendentes. A referência visual em imagem não foi fornecida. [Pendências](../TASKS.md)

Use `uv sync --locked`, `npm --prefix frontend ci` e `uv run --locked python scripts/dev.py`. As instruções incluem Windows, Linux e Docker. [README](../README.md)

Os arquivos de aplicação estão em `backend/insight` e `frontend/src`. Os demais entregáveis estão em `backend/tests`, `frontend/tests`, `scripts`, `sql`, `notebooks`, `docs`, `reports`, `learning` e `.github/workflows`. Os manifestos, lockfiles e arquivos Docker ficam nas raízes do projeto e do frontend.

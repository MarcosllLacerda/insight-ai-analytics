# Decisões de arquitetura

| Decisão | Motivo e limite |
| --- | --- |
| SQLite com WAL | Metadados operacionais duráveis sem serviço externo. A topologia suportada é um processo de API. |
| Parquet imutável | DuckDB e Polars compartilham o formato, e consultas podem registrar hash e versão. O arquivo original enviado deixa de existir após o processamento. |
| Um derivado por aplicação | A origem permanece no catálogo e a reversão consiste em reabrir a origem. As operações registram fontes adicionais de joins. |
| Worker DuckDB descartável | Requisições paralelas têm conexões separadas. Cancelamento termina o processo de consulta. |
| Groq sob consentimento | A execução local permanece útil sem credenciais. O modelo gera plano estruturado e o motor calcula o resultado. |
| Recharts | Suporta os gráficos exigidos no fluxo implementado e funciona com React. |
| Monaco empacotado localmente | O editor e seu worker ficam no bundle do SQL Studio e funcionam sem CDN. |

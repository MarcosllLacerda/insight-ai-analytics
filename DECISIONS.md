# Decisões de arquitetura

| Decisão | Motivo e limite |
| --- | --- |
| SQLite com WAL | Metadados operacionais duráveis sem serviço externo. A topologia suportada é um processo de API. |
| Parquet imutável | DuckDB e Polars compartilham o formato, e consultas podem registrar hash e versão. O original pode ser guardado separadamente por opção do usuário. |
| Um derivado por aplicação | A origem permanece no catálogo e a reversão consiste em reabrir a origem. As operações registram fontes adicionais de joins. |
| Worker DuckDB descartável | Requisições paralelas têm conexões separadas. Cancelamento termina o processo de consulta. |
| Groq sob consentimento | A execução local permanece útil sem credenciais. O modelo gera plano estruturado e o motor calcula o resultado. |
| Recharts | Suporta os gráficos exigidos no fluxo implementado e funciona com React. |
| Monaco empacotado localmente | O editor e seu worker ficam no bundle do SQL Studio e funcionam sem CDN. |
| Jobs locais duráveis | SQLite registra lotes e resultados por arquivo. A publicação do dataset e o resultado do arquivo compartilham a transação, e a execução interrompida reprocessa o arquivo pendente. |
| Esquema global por lote de linhas | CSV, JSON, JSON Lines e XLSX usam duas passagens para detectar tipos em todo o arquivo sem conservar todas as linhas na memória. Parquet já carrega o esquema no arquivo. O leitor XLS legado ainda materializa a planilha. |
| Cache SQL opt-in | O cache grava apenas respostas elegíveis, limitadas e com prazo. A AST e o catálogo são conferidos antes de cada busca, inclusive em reexecuções. |
| Mascaramento de prévias | A preferência limita a resposta, a busca e a ordenação das prévias do catálogo e do explorador. SQL Studio, análise local e download de originais conservam seu escopo de usuário local. |

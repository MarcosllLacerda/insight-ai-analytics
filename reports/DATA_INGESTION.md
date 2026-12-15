# Ingestão

Os testes importaram CSV, TSV, XLSX, XLS, JSON, JSON Lines e Parquet. Cada fixture contém dois registros e preserva o identificador `001`. Playwright importou três registros, retirou uma duplicata em uma derivação e filtrou o resultado pelo navegador.

Arquivos vazios, extensões inválidas, delimitadores e larguras inconsistentes, encoding inválido e estruturas corrompidas foram exercitados nos testes. O lote distingue registros aceitos de arquivos cuja contagem rejeitada não pode ser determinada.

Lotes em processamento podem ser cancelados. CSV e planilhas checam o sinal durante a leitura de linhas. Os demais formatos checam antes de publicar o resultado. O teste confirma que o arquivo em processamento foi descartado e o catálogo permaneceu íntegro.

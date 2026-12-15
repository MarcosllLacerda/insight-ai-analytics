# Controles de segurança

- Importação limita upload, tamanho da planilha, tamanho descompactado e dimensões. A API ignora nomes de arquivo como caminhos e usa UUID para persistência. Excel é lido em modo de dados.
- A AST permite uma consulta SELECT ou operação de conjunto e resolve tabelas e colunas contra o catálogo. A allowlist de funções vale também dentro de CTEs e subconsultas.
- A conexão DuckDB parte sem acesso externo, instalações automáticas ou extensões não assinadas. O worker tem um thread e limites configurados. O cancelamento encerra o processo.
- Resultados SQL são paginados. Exportação CSV prefixa valores textuais que possam iniciar fórmulas.
- A API bloqueia mutações marcadas pelo navegador como cross-site. O isolamento de workspaces controla namespace local. Consulte [THREAT_MODEL.md](THREAT_MODEL.md) sobre exposição.
- Os testes incluem arquivos inválidos, nomes inexistentes, acesso externo, schemas internos, CTEs, comandos de escrita, escopo e planos injetados.

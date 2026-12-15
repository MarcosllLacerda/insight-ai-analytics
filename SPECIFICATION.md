# Especificação de produto V1.0

O Insight é um workspace de investigação analítica. O fluxo cobre importação, catálogo, análise, transformação, consulta, visualização e publicação local de relatórios. O provedor de IA sugere operações e DuckDB calcula os resultados.

| Área | Contrato |
| --- | --- |
| Dados | Três conjuntos sintéticos com seed fixa. Ingestão CSV, TSV, XLSX, XLS, JSON, JSON Lines e Parquet com prévia, revisão de tipos, histórico e retenção opcional de originais. |
| Workspace | Catálogo e artefatos com escopo de workspace e recuperação de importações pendentes. Persistência operacional em SQLite e dados em Parquet. |
| Engenharia | Dados de origem imutáveis, derivados reproduzíveis, linhagem, perfil por coluna, regras de qualidade e análise estatística. |
| SQL | Editor com histórico, autocomplete, paginação e exportação. Operações analíticas de leitura validadas por AST e motor restrito. |
| IA | Groq opcional, contexto autorizado, plano tipado, SQL validado, vínculos confirmados, evidências e métricas de uso. |
| Apresentação | Onze módulos em português. Tema escuro, navegação recolhível e layout responsivo. |
| Entrega | Instalação reproduzível, CI, notebooks, consultas de referência, auditoria e capturas reais. |

A referência visual em imagem indicada no pedido não acompanhou o anexo textual. A composição segue a paleta e a direção descritas no texto. Consulte [TASKS.md](TASKS.md) para requisitos pendentes e [docs/DELIVERY.md](docs/DELIVERY.md) para resultados observados.

# Estado da especificação V1.0

## Implementado e validado no modo local

- [x] Três conjuntos determinísticos com oito tabelas, manifesto e consultas de referência.
- [x] Workspaces, sete leitores de arquivo, catálogo, Parquet, perfil e qualidade.
- [x] Derivações e linhagem, incluindo combinação, join com chave única, agregação e limpeza.
- [x] Estatística descritiva, testes selecionáveis, séries temporais e três métodos de anomalias.
- [x] SQL Studio, política estrutural, workers, cancelamento, paginação, histórico, exportação e evidências.
- [x] Onze módulos, relatórios, preferências e visualizações com dados reais.
- [x] Groq opcional com contrato tipado e testes com mocks, contexto autorizado e cotas locais.
- [x] Testes Python e Playwright, build, notebooks, benchmark SQL e benchmark colunar.
- [x] Documentação, auditoria, trilha de aprendizado e capturas reais.

## Pendências para completar a visão V1.0

- [ ] Provedor Groq real e métricas de avaliação com credencial e rede configuradas.
- [ ] Fidelidade à referência em imagem após receber o arquivo.
- [ ] Ingestão em streaming integral, persistência de jobs após reinício e gestão de originais. O processamento atual oferece progresso por arquivo e cancelamento cooperativo.
- [ ] Sugestão e confirmação de relacionamentos arbitrários e de métricas mais estruturadas. A demo publica relações conhecidas.
- [ ] Mais tipos de gráfico, relatórios com seções rearranjáveis, e conectores para bancos locais externos.
- [ ] Políticas avançadas de qualidade, mascaramento na visualização e controles de exportação por usuário.
- [ ] Cache analítico persistente de resultados e controles de validade para artefatos históricos. O cache atual cobre perfil e planos de IA.
- [ ] Métodos estatísticos adicionais, ajuste de múltiplas comparações e validação em dados reais.

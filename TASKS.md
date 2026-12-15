# Estado da especificação V1.0

## Base já verificada

- [x] Três conjuntos determinísticos, oito tabelas de demonstração e consultas de referência.
- [x] Workspaces locais, sete formatos de importação, catálogo Parquet, perfil e qualidade.
- [x] Derivações e linhagem, incluindo combinação, join com chave única, agregação e limpeza.
- [x] Estatística descritiva, testes selecionáveis, séries temporais e três métodos de anomalias.
- [x] SQL Studio com política estrutural, worker restrito, cancelamento, histórico, paginação e exportação.
- [x] Onze módulos, visualizações, relatórios, preferências e documentação.
- [x] Text-to-SQL opcional com plano tipado, escopo, evidências, testes com mocks e cotas locais.

## Continuação implementada

- [x] Ingestão em lotes para CSV, TSV, JSON, JSON Lines, XLSX e Parquet, com esquema conferido sobre o arquivo inteiro.
- [x] Histórico de importações em SQLite, retomada a partir do último arquivo terminado e cancelamento cooperativo.
- [x] Retenção opcional, download e exclusão de originais, com hash e escopo por dataset e workspace.
- [x] Sugestão de relacionamentos a partir de nomes e tipos e confirmação com evidência de unicidade e integridade referencial.
- [x] Métricas de negócio estruturadas com agregações locais executáveis e evidências.
- [x] Regras de padrão e valores permitidos, denominador de valores avaliados e mascaramento opcional das prévias.
- [x] Cache persistente e opt-in para consultas SQL elegíveis e aviso de fontes desatualizadas.
- [x] Seções de texto rearranjáveis nos relatórios com exportação da ordem salva.
- [x] Validação com fonte pública Iris, testes da API e da interface e repetição dos benchmarks e notebooks.

## Pendências para completar a visão V1.0

- [ ] Provedor Groq real e métricas de avaliação com credencial e rede configuradas.
- [ ] Fidelidade à referência em imagem após receber o arquivo.
- [ ] Reduzir a memória usada pelo leitor XLS legado e retomar um único arquivo no ponto de linha interrompido. Hoje a retomada reprocessa somente o arquivo que estava em andamento.
- [ ] Mais tipos de gráfico, rearranjo de blocos analíticos nos relatórios e conectores para bancos locais externos.
- [ ] Autenticação, autorização e controles de exportação por usuário. O escopo atual é de usuário único.
- [ ] Métodos estatísticos adicionais, ajuste de múltiplas comparações e avaliação estatística ampliada em dados reais.

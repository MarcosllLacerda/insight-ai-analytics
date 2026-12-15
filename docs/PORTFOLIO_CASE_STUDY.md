# Estudo de caso profissional

O problema é investigar arquivos heterogêneos com rastreabilidade e métricas que possam ser reproduzidas. A solução reúne ingestão, catálogo, perfil, qualidade, SQL e visualização no mesmo ambiente.

| Eixo | Implementação e evidência |
| --- | --- |
| Engenharia de dados | Leitores para sete formatos, Polars e PyArrow. O catálogo liga tabelas Parquet imutáveis a metadados SQLite. |
| Qualidade e linhagem | Varejo e operações têm falhas conhecidas. Regras checam ausências e unicidade. Derivações registram operações, versões e fontes. |
| Estatística | Correlação, comparações, séries e valores extremos com parâmetros explícitos. Consulte o notebook 06. |
| Analytics engineering | Consultas reconciliam pagamentos e itens no grão de pedido. O benchmark compara resultados independentes. |
| IA e segurança | Text-to-SQL opcional com escopo por dataset, consentimento, plano tipado, evidências e execução restrita. Avaliação real do provedor pendente. |
| LLMOps e performance | Orçamento local, cache de planos, latência e consumo registrados. Os tempos reportados são da instância de desenvolvimento. |
| Produto | Interface em português, relatórios, visualizações e módulo de IA integrado ao SQL Studio. |

O projeto demonstra competências técnicas com dados sintéticos. A validação local não mede impacto comercial, uso de produção ou economia financeira.

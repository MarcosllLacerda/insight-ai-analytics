# Auditoria técnica

| Severidade | Achado | Evidência ou correção |
| --- | --- | --- |
| Alta | O escopo lógico por workspace é insuficiente para uso multiusuário | A API local não implementa login. O launcher e Compose usam loopback por padrão. |
| Alta | Arquivos e consultas podem consumir recursos do host | Limites de lote, formato, dimensão e expansão. SQL roda em processos canceláveis com limite de concorrência, memória, tempo e resposta. Importações ainda materializam tabelas e competem por recursos. |
| Alta | SQL gerado pode incluir operações fora do catálogo | SQLGlot resolve identificadores e aplica allowlist antes de DuckDB. A conexão também desabilita acesso externo. Testes de rejeição incluem CTE, subconsulta, funções externas, schemas internos e múltiplas instruções. |
| Média | Junções podem multiplicar medidas | Derivações exigem relação muitos-para-um. As consultas de conciliação preagregam itens. SQL livre exige que o autor revise o grão. |
| Média | Contexto pode vazar dados ou induzir plano inadequado | Consentimento, esquema mínimo, colunas restritas e potencialmente sensíveis excluídas, SQL validado e números calculados no motor. Mocks exercitam injeção e acesso indevido. |
| Média | Artefatos dependem da existência da fonte | Evidências guardam versão e hash. Exclusões podem desatualizar consultas e artefatos salvos. |
| Média | A confiança TLS do host não é herdada pelo build Docker | O build com proxy usou a CA gerenciada por segredo temporário de BuildKit. A verificação TLS continuou ativa. |
| Média | Arquivos copiados para o contêiner podiam pertencer ao root e ter leitura restrita | O build passou a copiar código e frontend com o usuário do contêiner como proprietário. O smoke verificou a inicialização e uma consulta real. |
| Baixa | O encerramento da CI falhou ao salvar o cache do setup-uv após os testes | O workflow desabilita esse cache. A instalação continua reproduzível a partir do lockfile. |
| Baixa | O editor Monaco aumenta o tamanho do build | A rota carrega seu chunk sob demanda. O gráfico inicial foi ajustado para renderizar sem animação pendente. |
| Baixa | Textos e resultados persistidos localmente podem conter informações sensíveis | Volume fora do Git e fluxo de privacidade documentado. Chaves são lidas do ambiente. |

Testes de referência: `uv run --locked pytest -q`, `npm --prefix frontend test`, `scripts/evaluate.py`, `scripts/performance.py` e `scripts/run_notebooks.py`. Os resultados observados constam no [relatório de entrega](DELIVERY.md). A revisão cobre o modo local em uma instância de desenvolvimento.

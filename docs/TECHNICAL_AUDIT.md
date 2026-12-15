# Auditoria técnica

| Severidade | Achado | Evidência ou correção |
| --- | --- | --- |
| Alta | O escopo lógico por workspace é insuficiente para uso multiusuário | A API local não implementa login. O launcher e Compose usam loopback por padrão. |
| Alta | Arquivos e consultas podem consumir recursos do host | Limites de lote, formato, dimensão e expansão. SQL roda em processos canceláveis com limite de concorrência, memória, tempo e resposta. Seis leitores operam em lotes. O leitor XLS legado ainda materializa a planilha, e consultas e perfis mantêm seus próprios limites. |
| Alta | SQL gerado pode incluir operações fora do catálogo | SQLGlot resolve identificadores e aplica allowlist antes de DuckDB. A conexão também desabilita acesso externo. Testes de rejeição incluem CTE, subconsulta, funções externas, schemas internos e múltiplas instruções. |
| Média | Junções podem multiplicar medidas | Derivações exigem relação muitos-para-um. As consultas de conciliação preagregam itens. SQL livre exige que o autor revise o grão. |
| Média | Contexto pode vazar dados ou induzir plano inadequado | Consentimento, esquema mínimo, colunas restritas e potencialmente sensíveis excluídas, SQL validado e números calculados no motor. Mocks exercitam injeção e acesso indevido. |
| Média | Artefatos dependem da existência da fonte | Evidências guardam versão e hash. O catálogo marca referências históricas quando a versão desaparece. Testes excluem uma fonte, criam outra com o mesmo nome e confirmam que o relatório permanece marcado como histórico. |
| Média | A confiança TLS do host não é herdada pelo build Docker | O build com proxy usou a CA gerenciada por segredo temporário de BuildKit. A verificação TLS continuou ativa. |
| Média | Arquivos copiados para o contêiner podiam pertencer ao root e ter leitura restrita | O build passou a copiar código e frontend com o usuário do contêiner como proprietário. O smoke verificou a inicialização e uma consulta real. |
| Baixa | O encerramento da CI falhou ao salvar o cache do setup-uv após os testes | O workflow desabilita esse cache. A instalação continua reproduzível a partir do lockfile. |
| Baixa | O editor Monaco aumenta o tamanho do build | A rota carrega seu chunk sob demanda. O gráfico inicial foi ajustado para renderizar sem animação pendente. |
| Baixa | Textos e resultados persistidos localmente podem conter informações sensíveis | Volume fora do Git e fluxo de privacidade documentado. Chaves são lidas do ambiente. |

Testes de referência: `uv run --locked pytest -q`, `npm --prefix frontend test`, `scripts/evaluate.py`, `scripts/performance.py` e `scripts/run_notebooks.py`. Os resultados observados constam no [relatório de entrega](DELIVERY.md). A revisão cobre o modo local em uma instância de desenvolvimento.

## Continuação

| Área revisada | Evidência e limite |
| --- | --- |
| Recuperação de importações | Os jobs persistem o resultado por arquivo. Na retomada, apenas os arquivos sem resultado são processados. Um envio ainda incompleto exige nova seleção de arquivos. |
| Isolamento de originais | Download e remoção exigem o dataset do workspace solicitado. A tentativa entre workspaces recebeu 404. O escopo continua sendo lógico para usuário único. |
| Relacionamentos e métricas | A confirmação verifica valores e chaves e registra as versões. Fórmulas estruturadas geram SQL por operadores predefinidos e passam pela política central. |
| Cache e privacidade | O cache SQL está desativado por padrão, isola workspaces e usa chaves versionadas. SQL temporal e páginas sem ordenação elegível não são reutilizados. A opção de mascaramento de prévias limita busca e ordenação de colunas ocultas. |
| Compatibilidade SQL | DuckDB exigia pytz para materializar timestamps com fuso pelo retorno Python. A conversão Arrow para esse tipo preserva o fuso e mantém inteiros de 128 bits como números na resposta. |
| Provedor | Os testes de plano e injeção usam substitutos em teste. A aceitação externa da API e a métrica de qualidade de planos reais continuam pendentes. |

# Modelo de ameaças

Aplicação para um usuário confiável com processador de entradas não confiáveis. Arquivos, SQL, rótulos e respostas do provedor cruzam fronteiras de confiança. A API usa escopo por workspace e o worker SQL recebe somente as tabelas autorizadas. Um usuário que acesse diretamente a API local pode escolher qualquer workspace.

| Ameaça | Controle | Risco residual |
| --- | --- | --- |
| Arquivo malformado ou comprimido | Limites e leitores especializados | Os parsers rodam no processo da API. Use apenas na topologia local. |
| Leitura externa via consulta | AST, catálogo, extensões desativadas e DuckDB sem acesso externo | A superfície das bibliotecas nativas continua exigindo atualizações. |
| Consumo de recursos | Limites de linhas, bytes, tempo e dois workers SQL | Análises locais grandes podem competir por memória fora do limite nativo do DuckDB. |
| Instruções em dados ou SQL sugerido | Sem linhas no contexto, plano tipado e validação independente | Um plano permitido ainda pode responder a uma pergunta diferente. Revise evidências. |
| Exposição de API local | Bind em loopback por padrão | Autenticação e autorização multiusuário de produção ainda não foram implementadas. |

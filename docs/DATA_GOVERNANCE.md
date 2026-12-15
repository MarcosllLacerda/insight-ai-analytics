# Governança de dados

O catálogo registra origem, data, esquema físico, papel inferido, hash, tamanho, versão, descrição e tags. Uma derivação aponta para as versões e hashes das fontes e armazena parâmetros e ID de execução. Workspaces têm namespaces SQL separados. Relações demonstrativas pertencem ao manifesto e aparecem como validadas no conjunto sintético.

A exclusão de um dataset importado ou derivado remove metadados e o Parquet do dataset. Relatórios e históricos podem conservar consultas que referenciam tabelas excluídas. Faça backup consistente do diretório de dados completo com a aplicação parada.

Completude é a porcentagem de células preenchidas. A unicidade geral usa linhas distintas divididas pelo total de linhas. Validade só é avaliada por regras aplicáveis. Em resultados limitados, a interface mostra linhas retornadas e disponibilidade da próxima página.

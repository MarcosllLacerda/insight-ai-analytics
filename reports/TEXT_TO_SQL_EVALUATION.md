# Text-to-SQL

Em teste com Groq substituído, a saída JSON continha uma consulta que somava `revenue` na tabela de varejo. A AST validou a consulta, DuckDB retornou o total da seed e a API incluiu dataset, versão, hash e ID da consulta. A repetição da pergunta reutilizou o plano e reexecutou o cálculo. Saídas com função de leitura externa ou coluna restrita foram rejeitadas.

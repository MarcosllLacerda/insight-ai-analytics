# Benchmark de SQL

O benchmark determinístico executou 60 consultas com resultado de referência e rejeitou cinco entradas fora da política. A coleção SQL também é executada nos testes contra o endpoint, incluindo ranking, LAG, LEAD, percentis, conciliação e cohorts. Os dois casos de esclarecimento ficam pendentes de provedor.

Na medição registrada, p50 de 6,73 ms e p95 de 10,36 ms incluem validação, execução e leitura em processo sobre tabelas já registradas. [Resultado bruto](../docs/sql-benchmark.json)

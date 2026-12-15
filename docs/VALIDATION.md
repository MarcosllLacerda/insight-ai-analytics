# Validação da continuação

O checkout inicial em `3a423e4` repetiu 43 testes Python aprovados. A continuação reaproveitou a base local e adicionou regressões para os novos caminhos.

| Verificação | Resultado observado |
| --- | --- |
| Instalação | `uv sync --locked --group notebooks` e `npm --prefix frontend ci` passaram. |
| Backend | 52 testes Python. Cobertura de formatos, rejeição tardia de CSV, inferência entre lotes, retomada, originais e escopo, relações, métricas, cache, mascaramento e persistência de relatórios. |
| Navegador | Oito testes Playwright, incluindo a captura dos onze módulos e checagem a 390 px. O novo cenário recarregou a página e baixou os mesmos bytes do original. |
| Notebooks | Dez notebooks executados novamente em kernels reais. |
| SQL determinístico | 60 consultas corretas e cinco rejeições esperadas. Dois casos dependentes de esclarecimento do provedor permaneceram pendentes. Nesta execução, p50 de 8,28 ms e p95 de 14,33 ms. |
| Performance colunar | Execuções de 10 mil, 100 mil e um milhão de linhas. No maior volume, perfil frio de 711,99 ms e RSS máximo do processo de 615,21 MiB. A medição é local e não representa latência de upload. |
| Groq real | Pendente. Não há credencial configurada na instância. A infraestrutura de avaliação permanece disponível sob autorização explícita. |

## Dataset público Iris

O endpoint importou 150 linhas e cinco colunas no modo em segundo plano. O perfil encontrou zero valores ausentes e uma linha duplicada. DuckDB contou 50 registros para cada espécie. O download do original devolveu os 3.858 bytes enviados e o SHA-256 `9cc1c345c71bcc9b486b74cbf6063fa66f4bb5e0f603a4b3c3471ec2e5e8e355`. A tentativa pelo workspace Demo recebeu 404. A consulta repetida devolveu as mesmas três linhas e registrou acerto no cache. [Fonte pública do CSV](https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv)

## Recuperação do processo

Um servidor Uvicorn isolado recebeu um lote de dois CSVs. O processo foi interrompido enquanto lia o segundo arquivo, de 3.631.006 bytes. Após reiniciar sobre o mesmo diretório, o job retomou, preservou o identificador do primeiro dataset e terminou com 2 e 300.000 linhas nos dois datasets. A conclusão ocorreu 3,99 segundos após o comando de reinício nesta execução única.

## Repetição

Use `uv run --locked pytest -q`, `npm --prefix frontend run build` e `npm --prefix frontend test` com o servidor iniciado. Em Bash, defina `INSIGHT_CAPTURE=1` para incluir a captura e `INSIGHT_CAPTURE_DIR` para direcioná-la a outro diretório. Os benchmarks usam `PYTHONPATH=backend` e os scripts `scripts/evaluate.py` e `scripts/performance.py`. Os notebooks são executados com `uv run --locked --group notebooks python scripts/run_notebooks.py`.

Consulte também as evidências da primeira versão em [DELIVERY.md](DELIVERY.md) e as limitações em [TECHNICAL_AUDIT.md](TECHNICAL_AUDIT.md).

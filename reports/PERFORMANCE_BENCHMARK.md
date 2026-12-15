# Performance colunar

| Linhas | Escrita Parquet | Perfil frio | Filtro SQL | Agregação SQL | RSS de pico |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10.000 | 6,59 ms | 21,72 ms | 2,79 ms | 10,59 ms | 281,25 MiB |
| 100.000 | 29,60 ms | 262,13 ms | 18,09 ms | 71,02 ms | 311,67 MiB |
| 1.000.000 | 59,24 ms | 902,90 ms | 6,55 ms | 22,56 ms | 576,86 MiB |

Medição única por volume, processos separados, Linux x86_64, Python 3.12.14, Polars 1.44.2 e DuckDB 1.5.6 com um thread. Os tempos variam com a instância. As leituras de perfil em cache ficaram abaixo da resolução de 0,01 ms. A amostra de um milhão de linhas foi escrita diretamente em Parquet e não passa pelo limite de upload do aplicativo. [Resultado bruto](../docs/performance-benchmark.json)

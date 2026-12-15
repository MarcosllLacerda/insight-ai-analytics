# Fontes demonstrativas

A seed 42017 gera dados inteiramente sintéticos com Python e Polars. O gerador grava CSV, Parquet e manifesto. O manifesto também está acessível em `GET /api/workspaces/demo/artifacts/manifest`.

| Conjunto | Tabela | Registros |
| --- | --- | ---: |
| Retail Analytics | retail_sales | 2.602 |
| Operations Analytics | operations | 721 |
| Relational Commerce | customers | 90 |
| Relational Commerce | products | 8 |
| Relational Commerce | orders | 260 |
| Relational Commerce | order_items | 643 |
| Relational Commerce | payments | 260 |
| Relational Commerce | suppliers | 4 |
| | Total | 4.588 |

Varejo inclui sazonalidade no último trimestre, quatro regiões ausentes e duas duplicatas. Operações inclui uma duplicata e três tempos rotulados de 230 minutos. Consulte [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

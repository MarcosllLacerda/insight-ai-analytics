# Dicionário demonstrativo

| Tabela | Grão | Atributos |
| --- | --- | --- |
| retail_sales | Venda simulada | `order_id`, `date`, `product`, `category`, `customer_id`, `region`, `quantity`, `unit_price`, `discount`, `cost`, `channel`, `revenue` |
| operations | Execução operacional | `run_id`, `date`, `unit`, `process`, `duration_minutes`, `units_processed`, `cost`, `defects`, `quality` |
| customers | Cliente | `customer_id`, `customer`, `region` |
| products | Produto | `product_id`, `product`, `category`, `unit_price`, `supplier_id` |
| orders | Pedido | `order_id`, `customer_id`, `date` |
| order_items | Produto no pedido | `order_id`, `product_id`, `quantity`, `unit_price` |
| payments | Pagamento do pedido | `order_id`, `amount`, `method` |
| suppliers | Fornecedor | `supplier_id`, `supplier` |

No varejo, receita sintética é quantidade × preço × (1 − desconto), arredondada para centavos. Preço e receita aparecem em BRL na demonstração. Registros duplicados fazem parte do material de qualidade e contam nas consultas sobre a versão de origem. No comércio relacional, itens e pedidos têm relação N:1. Pagamentos e pedidos são 1:1. Consulte [as consultas de referência](../sql/reference.sql) para reconciliar valores sem multiplicar linhas.

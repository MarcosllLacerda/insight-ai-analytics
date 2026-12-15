-- Receita por categoria. Grão: categoria. Inclui as duas duplicatas sintéticas de origem.
SELECT category, COUNT(*) AS records, ROUND(SUM(revenue), 2) AS revenue
FROM retail_sales GROUP BY category ORDER BY revenue DESC;

-- Variação mensal. Grão: mês observado. O primeiro mês não tem comparação.
WITH months AS (
  SELECT DATE_TRUNC('month', date) AS month, SUM(revenue) AS revenue
  FROM retail_sales GROUP BY 1
)
SELECT month, revenue, LAG(revenue) OVER (ORDER BY month) AS previous_revenue,
       LEAD(revenue) OVER (ORDER BY month) AS next_revenue,
       ROUND(100.0 * (revenue / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) - 1), 2) AS change_percent
FROM months ORDER BY month;

-- Ranking e desempate. Grão: produto. O ID preserva uma ordenação estável.
WITH products_totals AS (
  SELECT p.product_id, p.product, SUM(i.quantity) AS units
  FROM order_items i JOIN products p USING (product_id) GROUP BY p.product_id, p.product
)
SELECT product, units, RANK() OVER (ORDER BY units DESC) AS ranking,
       DENSE_RANK() OVER (ORDER BY units DESC) AS dense_ranking,
       ROW_NUMBER() OVER (ORDER BY units DESC, product_id) AS row_index
FROM products_totals ORDER BY row_index;

-- Conciliação. Itens são agregados antes de juntar pagamentos no grão de pedido.
WITH billed AS (
  SELECT order_id, SUM(quantity * unit_price) AS amount FROM order_items GROUP BY order_id
)
SELECT COUNT(*) AS orders, SUM(p.amount) AS paid, SUM(b.amount) AS billed,
       SUM(CASE WHEN p.amount <> b.amount THEN 1 ELSE 0 END) AS mismatches
FROM billed b JOIN payments p USING (order_id);

-- Primeira compra por cliente. Contabiliza compradores com pelo menos um pedido.
WITH first_orders AS (
  SELECT customer_id, MIN(date) AS first_order FROM orders GROUP BY customer_id
)
SELECT DATE_TRUNC('month', first_order) AS cohort, COUNT(*) AS customers
FROM first_orders GROUP BY 1 ORDER BY 1;

-- Extremos de duração por processo. Percentis são medidas descritivas.
SELECT process, QUANTILE_CONT(duration_minutes, 0.50) AS median,
       QUANTILE_CONT(duration_minutes, 0.95) AS p95
FROM operations GROUP BY process ORDER BY process;

-- Completude regional. Valores nulos são contabilizados sem imputação.
SELECT COUNT(*) AS records, COUNT(*) - COUNT(region) AS missing_region
FROM retail_sales;

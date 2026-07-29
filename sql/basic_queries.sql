-- Consultas básicas (10)
-- Compatibilidade: DuckDB.

-- Consulta B01
-- Pergunta de negócio: quantos pedidos existem em cada status?
-- Conceito SQL: SELECT, JOIN, GROUP BY, COUNT e ORDER BY.
-- Interpretação esperada: mostra o volume do fluxo por status e ajuda a localizar
-- concentrações em estados finais ou pendentes.
SELECT
    s.order_status,
    COUNT(*) AS orders
FROM fact_orders AS o
JOIN dim_order_status AS s
    ON s.order_status_key = o.order_status_key
GROUP BY s.order_status
ORDER BY orders DESC;

-- Consulta B02
-- Pergunta de negócio: qual foi a receita líquida por mês?
-- Conceito SQL: agregação, DATE_TRUNC, SUM e filtro WHERE.
-- Interpretação esperada: evidencia a evolução mensal das vendas válidas; pedidos
-- cancelados são excluídos para não inflar a receita comercial.
SELECT
    CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS month_start,
    ROUND(SUM(net_revenue), 2) AS net_revenue
FROM fact_orders
WHERE NOT is_canceled
GROUP BY CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE)
ORDER BY month_start;

-- Consulta B03
-- Pergunta de negócio: quais categorias geraram mais receita líquida?
-- Conceito SQL: JOIN entre fato e dimensões, GROUP BY, SUM e LIMIT.
-- Interpretação esperada: ranqueia categorias pela contribuição comercial no
-- período completo da demonstração.
SELECT
    c.category_name,
    ROUND(SUM(i.item_net_value), 2) AS net_revenue
FROM fact_order_items AS i
JOIN fact_orders AS o
    ON o.order_key = i.order_key
JOIN dim_product AS p
    ON p.product_key = i.product_key
JOIN dim_category AS c
    ON c.category_key = p.category_key
WHERE NOT o.is_canceled
GROUP BY c.category_name
ORDER BY net_revenue DESC
LIMIT 10;

-- Consulta B04
-- Pergunta de negócio: qual a proporção de entregas no prazo e atrasadas?
-- Conceito SQL: CASE WHEN, GROUP BY e cálculo percentual.
-- Interpretação esperada: compara o cumprimento do prazo somente entre pedidos
-- efetivamente entregues.
SELECT
    CASE WHEN is_late THEN 'Atrasado' ELSE 'No prazo' END AS delivery_status,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS delivered_order_share_pct
FROM fact_orders
WHERE is_delivered
GROUP BY CASE WHEN is_late THEN 'Atrasado' ELSE 'No prazo' END
ORDER BY delivered_orders DESC;

-- Consulta B05
-- Pergunta de negócio: quais meios de pagamento concentram maior valor?
-- Conceito SQL: JOIN, SUM, COUNT DISTINCT e ORDER BY.
-- Interpretação esperada: compara preferência e valor transacionado por forma de
-- pagamento após remover duplicidades controladas.
SELECT
    t.payment_type,
    COUNT(DISTINCT p.order_key) AS paid_orders,
    ROUND(SUM(p.payment_value), 2) AS payment_amount
FROM fact_payments AS p
JOIN dim_payment_type AS t
    ON t.payment_type_key = p.payment_type_key
GROUP BY t.payment_type
ORDER BY payment_amount DESC;

-- Consulta B06
-- Pergunta de negócio: quais estados têm mais pedidos e receita?
-- Conceito SQL: JOIN, GROUP BY e múltiplas funções de agregação.
-- Interpretação esperada: permite comparar escala e monetização por UF sintética,
-- sem representar clientes reais.
SELECT
    g.state_code,
    COUNT(DISTINCT o.order_key) AS orders,
    COUNT(DISTINCT o.customer_key) AS customers,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue
FROM fact_orders AS o
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
WHERE NOT o.is_canceled
GROUP BY g.state_code
ORDER BY net_revenue DESC;

-- Consulta B07
-- Pergunta de negócio: como as notas de avaliação estão distribuídas?
-- Conceito SQL: GROUP BY, COUNT e AVG.
-- Interpretação esperada: mostra a composição das notas de 1 a 5 e a participação
-- de cada faixa no volume de avaliações válidas.
SELECT
    review_score,
    COUNT(*) AS reviews,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS review_share_pct
FROM fact_reviews
GROUP BY review_score
ORDER BY review_score;

-- Consulta B08
-- Pergunta de negócio: quais vendedores têm pelo menos 50 pedidos?
-- Conceito SQL: GROUP BY, HAVING e COUNT DISTINCT.
-- Interpretação esperada: filtra vendedores com volume suficiente para uma
-- comparação inicial de desempenho.
SELECT
    s.seller_id,
    s.seller_name,
    COUNT(DISTINCT i.order_key) AS orders
FROM fact_order_items AS i
JOIN dim_seller AS s
    ON s.seller_key = i.seller_key
GROUP BY s.seller_id, s.seller_name
HAVING COUNT(DISTINCT i.order_key) >= 50
ORDER BY orders DESC;

-- Consulta B09
-- Pergunta de negócio: quais produtos tiveram menor saída entre os itens vendidos?
-- Conceito SQL: WHERE, GROUP BY, SUM e ORDER BY ascendente.
-- Interpretação esperada: destaca candidatos a revisão de sortimento; não prova
-- excesso de estoque porque o conjunto não modela inventário disponível.
SELECT
    p.product_id,
    p.product_name,
    SUM(i.quantity) AS quantity_sold,
    ROUND(SUM(i.item_net_value), 2) AS net_revenue
FROM fact_order_items AS i
JOIN fact_orders AS o
    ON o.order_key = i.order_key
JOIN dim_product AS p
    ON p.product_key = i.product_key
WHERE NOT o.is_canceled
GROUP BY p.product_id, p.product_name
ORDER BY quantity_sold, net_revenue
LIMIT 20;

-- Consulta B10
-- Pergunta de negócio: quantos problemas de qualidade foram detectados por severidade?
-- Conceito SQL: GROUP BY, SUM, COUNT e ORDER BY customizado.
-- Interpretação esperada: resume o risco técnico; occurrence_count mede ocorrências e
-- rules_executed mede regras, portanto os dois números não devem ser confundidos.
SELECT
    severity,
    COUNT(*) AS rules_executed,
    SUM(occurrence_count) AS issues,
    ROUND(AVG(affected_pct), 4) AS avg_affected_pct
FROM fact_data_quality
GROUP BY severity
ORDER BY CASE severity
    WHEN 'critical' THEN 1
    WHEN 'error' THEN 2
    WHEN 'warning' THEN 3
    ELSE 4
END;

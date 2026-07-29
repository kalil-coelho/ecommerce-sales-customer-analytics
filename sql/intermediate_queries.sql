-- Consultas intermediárias (10)
-- Compatibilidade: DuckDB.

-- Consulta I01
-- Pergunta de negócio: qual o ticket médio e a margem por região?
-- Conceito SQL: JOIN em modelo estrela, agregações e NULLIF.
-- Interpretação esperada: compara monetização regional; diferenças são próprias da
-- simulação e não representam o mercado brasileiro real.
SELECT
    g.region,
    COUNT(DISTINCT o.order_key) AS orders,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue,
    ROUND(SUM(o.net_revenue) / NULLIF(COUNT(DISTINCT o.order_key), 0), 2) AS avg_ticket,
    ROUND(100.0 * SUM(o.margin_value) / NULLIF(SUM(o.net_revenue), 0), 2) AS margin_pct
FROM fact_orders AS o
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
WHERE NOT o.is_canceled
GROUP BY g.region
ORDER BY net_revenue DESC;

-- Consulta I02
-- Pergunta de negócio: quanto da receita mensal veio de clientes novos e recorrentes?
-- Conceito SQL: CASE WHEN, JOIN e agregação condicional.
-- Interpretação esperada: decompõe a receita pela relação entre a data do pedido e
-- a primeira compra conhecida do cliente.
SELECT
    CAST(DATE_TRUNC('month', o.purchase_timestamp) AS DATE) AS month_start,
    ROUND(SUM(CASE
        WHEN o.customer_order_type = 'new'
            THEN o.net_revenue ELSE 0
    END), 2) AS new_customer_revenue,
    ROUND(SUM(CASE
        WHEN o.customer_order_type = 'recurring'
            THEN o.net_revenue ELSE 0
    END), 2) AS recurring_customer_revenue
FROM fact_orders AS o
WHERE NOT o.is_canceled
GROUP BY CAST(DATE_TRUNC('month', o.purchase_timestamp) AS DATE)
ORDER BY month_start;

-- Consulta I03
-- Pergunta de negócio: quais meses cresceram ou recuaram em relação ao mês anterior?
-- Conceito SQL: CTE, tratamento de datas e auto-join entre períodos.
-- Interpretação esperada: calcula variação mês contra mês; o primeiro mês não tem
-- base comparável e retorna nulo.
WITH monthly AS (
    SELECT
        CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS month_start,
        SUM(net_revenue) AS net_revenue
    FROM fact_orders
    WHERE NOT is_canceled
    GROUP BY CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE)
)
SELECT
    current_month.month_start,
    ROUND(current_month.net_revenue, 2) AS net_revenue,
    ROUND(previous_month.net_revenue, 2) AS previous_month_revenue,
    ROUND(
        100.0 * (current_month.net_revenue - previous_month.net_revenue)
        / NULLIF(previous_month.net_revenue, 0),
        2
    ) AS mom_growth_pct
FROM monthly AS current_month
LEFT JOIN monthly AS previous_month
    ON previous_month.month_start = current_month.month_start - INTERVAL '1 month'
ORDER BY current_month.month_start;

-- Consulta I04
-- Pergunta de negócio: quais clientes gastaram acima da média da base?
-- Conceito SQL: subquery, CTE, HAVING e comparação com média.
-- Interpretação esperada: identifica clientes com valor histórico acima do padrão
-- médio; não representa previsão de lifetime value.
WITH customer_revenue AS (
    SELECT
        c.customer_id,
        SUM(o.net_revenue) AS revenue
    FROM fact_orders AS o
    JOIN dim_customer AS c
        ON c.customer_key = o.customer_key
    WHERE NOT o.is_canceled
    GROUP BY c.customer_id
)
SELECT
    customer_id,
    ROUND(revenue, 2) AS revenue
FROM customer_revenue
WHERE revenue > (SELECT AVG(revenue) FROM customer_revenue)
ORDER BY revenue DESC;

-- Consulta I05
-- Pergunta de negócio: qual o desempenho de entrega por mês?
-- Conceito SQL: agregações condicionais com FILTER e proteção de denominador.
-- Interpretação esperada: separa entregas no prazo, atrasos e tempo médio; pedidos
-- não entregues não entram no denominador da taxa de prazo.
SELECT
    CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS month_start,
    COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
    COUNT(*) FILTER (WHERE is_late) AS late_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_delivered AND NOT is_late)
        / NULLIF(COUNT(*) FILTER (WHERE is_delivered), 0),
        2
    ) AS on_time_rate_pct,
    ROUND(AVG(delivery_days) FILTER (WHERE is_delivered), 2) AS avg_delivery_days
FROM fact_orders
GROUP BY CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE)
ORDER BY month_start;

-- Consulta I06
-- Pergunta de negócio: quais dias da semana concentram pedidos?
-- Conceito SQL: JOIN com dimensão de data, CASE e agrupamento.
-- Interpretação esperada: revela sazonalidade semanal da simulação e permite
-- comparar dias úteis com fins de semana.
SELECT
    d.day_of_week,
    CASE d.day_of_week
        WHEN 1 THEN 'Segunda-feira'
        WHEN 2 THEN 'Terça-feira'
        WHEN 3 THEN 'Quarta-feira'
        WHEN 4 THEN 'Quinta-feira'
        WHEN 5 THEN 'Sexta-feira'
        WHEN 6 THEN 'Sábado'
        ELSE 'Domingo'
    END AS day_name,
    CASE WHEN d.is_weekend THEN 'Fim de semana' ELSE 'Dia útil' END AS day_type,
    COUNT(*) AS orders,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue
FROM fact_orders AS o
JOIN dim_date AS d
    ON d.date_key = o.order_date_key
WHERE NOT o.is_canceled
GROUP BY d.day_of_week, d.is_weekend
ORDER BY d.day_of_week;

-- Consulta I07
-- Pergunta de negócio: como o parcelamento varia por meio de pagamento?
-- Conceito SQL: JOIN, CASE para faixas e agregações.
-- Interpretação esperada: mostra a distribuição de transações à vista e parceladas
-- sem contar pagamentos marcados como duplicados.
SELECT
    t.payment_type,
    CASE
        WHEN p.installments <= 1 THEN 'À vista'
        WHEN p.installments <= 3 THEN '2–3 parcelas'
        WHEN p.installments <= 6 THEN '4–6 parcelas'
        ELSE '7+ parcelas'
    END AS installment_band,
    COUNT(*) AS payments,
    ROUND(AVG(p.payment_value), 2) AS avg_payment_amount
FROM fact_payments AS p
JOIN dim_payment_type AS t
    ON t.payment_type_key = p.payment_type_key
GROUP BY
    t.payment_type,
    CASE
        WHEN p.installments <= 1 THEN 'À vista'
        WHEN p.installments <= 3 THEN '2–3 parcelas'
        WHEN p.installments <= 6 THEN '4–6 parcelas'
        ELSE '7+ parcelas'
    END
ORDER BY payment_type, installment_band;

-- Consulta I08
-- Pergunta de negócio: atrasos estão associados a avaliações piores?
-- Conceito SQL: CTE para consolidar avaliações, JOIN e CASE.
-- Interpretação esperada: compara médias e proporção de notas negativas; associação
-- observada não demonstra causalidade.
WITH review_by_order AS (
    SELECT
        order_key,
        AVG(review_score) AS review_score
    FROM fact_reviews
    GROUP BY order_key
)
SELECT
    CASE WHEN o.is_late THEN 'Atrasado' ELSE 'No prazo' END AS delivery_status,
    COUNT(*) AS reviewed_orders,
    ROUND(AVG(r.review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE r.review_score <= 2)
        / NULLIF(COUNT(*), 0),
        2
    ) AS negative_review_rate_pct
FROM fact_orders AS o
JOIN review_by_order AS r
    ON r.order_key = o.order_key
WHERE o.is_delivered
GROUP BY CASE WHEN o.is_late THEN 'Atrasado' ELSE 'No prazo' END;

-- Consulta I09
-- Pergunta de negócio: quais vendedores têm taxa de cancelamento acima da média?
-- Conceito SQL: CTE, agregação condicional, HAVING e subquery.
-- Interpretação esperada: prioriza vendedores para investigação, mas não controla
-- diferenças de mix de produtos, região ou volume.
WITH seller_order AS (
    SELECT DISTINCT seller_key, order_key
    FROM fact_order_items
),
seller_rates AS (
    SELECT
        so.seller_key,
        COUNT(*) AS orders,
        100.0 * COUNT(*) FILTER (WHERE o.is_canceled)
            / NULLIF(COUNT(*), 0) AS cancellation_rate
    FROM seller_order AS so
    JOIN fact_orders AS o
        ON o.order_key = so.order_key
    GROUP BY so.seller_key
)
SELECT
    s.seller_id,
    r.orders,
    ROUND(r.cancellation_rate, 2) AS cancellation_rate_pct
FROM seller_rates AS r
JOIN dim_seller AS s
    ON s.seller_key = r.seller_key
WHERE r.cancellation_rate > (
    SELECT SUM(orders * cancellation_rate) / NULLIF(SUM(orders), 0)
    FROM seller_rates
)
ORDER BY cancellation_rate_pct DESC, orders DESC;

-- Consulta I10
-- Pergunta de negócio: onde o funil operacional perde mais pedidos?
-- Conceito SQL: consulta a agregado Gold, JOIN de dimensões e filtros opcionais.
-- Interpretação esperada: mostra conversão e perda por etapa no consolidado geral
-- (chaves 0); recortes detalhados podem ser feitos retirando esse filtro.
SELECT
    analysis_month,
    category_name,
    state_name,
    region,
    stage_order,
    stage_name,
    reached_orders,
    lost_orders,
    ROUND(conversion_from_previous_pct, 2) AS conversion_from_previous_pct,
    ROUND(conversion_from_start_pct, 2) AS conversion_from_start_pct,
    ROUND(avg_hours_from_previous, 2) AS avg_hours_from_previous
FROM vw_operational_funnel
ORDER BY lost_orders DESC, analysis_month, category_name, state_name, stage_order;

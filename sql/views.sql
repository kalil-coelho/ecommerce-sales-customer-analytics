-- Views analíticas compatíveis com as colunas físicas produzidas pelo pipeline.
--
-- Taxas são razões entre 0 e 1. Medidas comerciais de pedidos cancelados são
-- neutralizadas, mas a linha do pedido permanece disponível para denominadores
-- operacionais.

CREATE OR REPLACE VIEW vw_sales_overview AS
WITH primary_item AS (
    SELECT
        i.order_key,
        c.category_name,
        s.seller_id,
        s.seller_name
    FROM fact_order_items AS i
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    JOIN dim_category AS c
        ON c.category_key = p.category_key
    JOIN dim_seller AS s
        ON s.seller_key = i.seller_key
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY i.order_key
        ORDER BY i.item_net_value DESC, i.order_item_key
    ) = 1
),
primary_payment AS (
    SELECT
        p.order_key,
        p.payment_type,
        p.installments AS payment_installments
    FROM fact_payments AS p
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY p.order_key
        ORDER BY p.payment_value DESC, p.payment_key
    ) = 1
),
payment_by_order AS (
    SELECT
        order_key,
        SUM(payment_value) AS total_payment_value
    FROM fact_payments
    GROUP BY order_key
)
SELECT
    o.order_id,
    CAST(o.purchase_timestamp AS DATE) AS purchase_date,
    d.year_month,
    o.customer_id,
    CASE
        WHEN o.customer_order_type = 'new' THEN 'Novo'
        ELSE 'Recorrente'
    END AS customer_type,
    o.customer_order_type,
    g.state_code,
    g.region,
    o.order_status,
    o.sales_channel,
    pi.category_name,
    pi.seller_id,
    pi.seller_name,
    pp.payment_type,
    pp.payment_installments,
    o.is_canceled AS is_cancelled,
    o.is_delivered,
    o.is_late,
    1 AS created_order_count,
    CASE WHEN NOT o.is_canceled THEN 1 ELSE 0 END AS valid_order_count,
    CASE WHEN NOT o.is_canceled THEN o.item_count ELSE 0 END AS item_line_count,
    CASE WHEN NOT o.is_canceled THEN o.total_quantity ELSE 0 END AS item_count,
    CASE WHEN NOT o.is_canceled THEN o.gross_revenue ELSE 0 END AS gross_revenue,
    CASE
        WHEN NOT o.is_canceled
            THEN o.item_discount_value + o.coupon_discount
        ELSE 0
    END AS discount_amount,
    CASE WHEN NOT o.is_canceled THEN o.freight_value ELSE 0 END AS freight_amount,
    CASE WHEN NOT o.is_canceled THEN o.net_revenue ELSE 0 END AS net_revenue,
    CASE WHEN NOT o.is_canceled THEN o.refund_amount ELSE 0 END AS refund_amount,
    CASE WHEN NOT o.is_canceled THEN o.recognized_revenue ELSE 0 END
        AS recognized_revenue,
    CASE WHEN NOT o.is_canceled THEN o.cost_value ELSE 0 END AS cost_amount,
    CASE WHEN NOT o.is_canceled THEN o.margin_value ELSE 0 END AS margin_amount,
    CASE WHEN NOT o.is_canceled THEN o.recognized_margin_value ELSE 0 END
        AS recognized_margin_amount,
    CASE WHEN NOT o.is_canceled THEN o.margin_pct END AS margin_pct,
    o.return_rate,
    o.has_return,
    CASE
        WHEN o.is_canceled THEN COALESCE(pb.total_payment_value, 0)
        ELSE 0
    END AS cancelled_order_value,
    o.delivery_days,
    o.delay_days
FROM fact_orders AS o
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
JOIN dim_date AS d
    ON d.date_key = o.order_date_key
LEFT JOIN primary_item AS pi
    ON pi.order_key = o.order_key
LEFT JOIN primary_payment AS pp
    ON pp.order_key = o.order_key
LEFT JOIN payment_by_order AS pb
    ON pb.order_key = o.order_key;

CREATE OR REPLACE VIEW vw_monthly_revenue AS
WITH customer_mix AS (
    SELECT
        d.year_month,
        COUNT(DISTINCT o.customer_key)
            FILTER (WHERE o.customer_order_type = 'new') AS new_customers,
        COUNT(DISTINCT o.customer_key)
            FILTER (WHERE o.customer_order_type = 'recurring') AS recurring_customers
    FROM fact_orders AS o
    JOIN dim_date AS d
        ON d.date_key = o.order_date_key
    WHERE NOT o.is_canceled
    GROUP BY d.year_month
),
monthly AS (
    SELECT
        CAST(STRPTIME(k.year_month || '-01', '%Y-%m-%d') AS DATE) AS month_start,
        k.*,
        COALESCE(m.new_customers, 0) AS distinct_new_customers,
        COALESCE(m.recurring_customers, 0) AS distinct_recurring_customers,
        LAG(k.recognized_revenue) OVER (ORDER BY k.year_month)
            AS prior_recognized_revenue,
        LAG(k.recognized_margin_value) OVER (ORDER BY k.year_month)
            AS prior_recognized_margin_value,
        LAG(k.recognized_margin_pct) OVER (ORDER BY k.year_month)
            AS prior_recognized_margin_pct,
        LAG(k.net_revenue, 12) OVER (ORDER BY k.year_month) AS prior_year_revenue
    FROM gold_monthly_kpis AS k
    LEFT JOIN customer_mix AS m
        ON m.year_month = k.year_month
)
SELECT
    month_start,
    year_month,
    gross_revenue,
    net_revenue,
    recognized_revenue,
    refunds AS refund_amount,
    cost_value AS cost_amount,
    recognized_cost_value AS recognized_cost_amount,
    margin_value AS margin_amount,
    recognized_margin_value AS recognized_margin_amount,
    margin_pct,
    recognized_margin_pct,
    return_rate,
    refund_rate,
    orders,
    items,
    average_ticket AS avg_ticket,
    unique_customers,
    distinct_new_customers AS new_customers,
    distinct_recurring_customers AS recurring_customers,
    distinct_recurring_customers / NULLIF(unique_customers, 0)
        AS repeat_customer_rate,
    average_delivery_days,
    on_time_rate AS on_time_delivery_rate,
    late_rate AS late_delivery_rate,
    cancellation_rate,
    average_review AS avg_review_score,
    negative_review_rate,
    monthly_growth AS mom_revenue_growth,
    (recognized_revenue / NULLIF(prior_recognized_revenue, 0)) - 1
        AS mom_recognized_revenue_growth,
    (recognized_margin_value / NULLIF(prior_recognized_margin_value, 0)) - 1
        AS mom_profit_growth,
    recognized_margin_pct - prior_recognized_margin_pct AS mom_margin_pp,
    annualized_growth,
    (net_revenue / NULLIF(prior_year_revenue, 0)) - 1 AS yoy_revenue_growth,
    cumulative_revenue
FROM monthly;

CREATE OR REPLACE VIEW vw_customer_summary AS
WITH order_metrics AS (
    SELECT
        customer_key,
        SUM(total_quantity) FILTER (WHERE NOT is_canceled) AS items,
        SUM(gross_revenue) FILTER (WHERE NOT is_canceled) AS gross_revenue,
        COUNT(DISTINCT order_key) FILTER (WHERE is_delivered) AS delivered_orders,
        COUNT(DISTINCT order_key) FILTER (WHERE is_canceled) AS cancelled_orders,
        COUNT(DISTINCT order_key) FILTER (WHERE is_late) AS late_orders
    FROM fact_orders
    GROUP BY customer_key
),
review_metrics AS (
    SELECT
        customer_key,
        AVG(review_score) AS avg_review_score
    FROM fact_reviews
    GROUP BY customer_key
)
SELECT
    s.customer_key,
    s.customer_id,
    c.customer_state AS state_code,
    g.region,
    CAST(s.first_purchase AS DATE) AS first_order_date,
    CAST(s.last_purchase AS DATE) AS last_order_date,
    s.orders,
    COALESCE(o.items, 0) AS items,
    COALESCE(o.gross_revenue, 0) AS gross_revenue,
    s.historical_revenue AS net_revenue,
    s.historical_margin AS margin_amount,
    s.average_ticket AS avg_ticket,
    s.average_days_between_purchases AS avg_days_between_orders,
    COALESCE(o.delivered_orders, 0) AS delivered_orders,
    COALESCE(o.cancelled_orders, 0) AS cancelled_orders,
    COALESCE(o.late_orders, 0) AS late_orders,
    r.avg_review_score,
    CASE WHEN s.is_repeat_customer THEN 'Recorrente' ELSE 'Compra única' END
        AS customer_type,
    s.historical_ltv_demo,
    s.recency_days,
    s.frequency AS frequency_orders,
    s.rfm_segment
FROM gold_customer_summary AS s
JOIN dim_customer AS c
    ON c.customer_key = s.customer_key
LEFT JOIN dim_geography AS g
    ON g.geography_key = c.geography_key
LEFT JOIN order_metrics AS o
    ON o.customer_key = s.customer_key
LEFT JOIN review_metrics AS r
    ON r.customer_key = s.customer_key;

CREATE OR REPLACE VIEW vw_product_performance AS
WITH review_by_order AS (
    SELECT order_key, AVG(review_score) AS review_score
    FROM fact_reviews
    GROUP BY order_key
),
product_metrics AS (
    SELECT
        i.product_key,
        COUNT(DISTINCT i.order_key) AS orders,
        SUM(i.quantity) AS quantity_sold,
        SUM(i.item_gross_value) AS gross_revenue,
        SUM(i.item_net_value) AS net_revenue,
        SUM(i.refund_amount) AS refund_amount,
        SUM(i.recognized_revenue) AS recognized_revenue,
        SUM(i.item_cost_value) AS cost_amount,
        SUM(i.item_margin_value) AS margin_amount,
        SUM(i.recognized_margin_value) AS recognized_margin_amount,
        SUM(i.returned_quantity) AS returned_quantity,
        AVG(i.unit_price) AS avg_unit_price,
        AVG(r.review_score) AS avg_review_score
    FROM fact_order_items AS i
    JOIN fact_orders AS o
        ON o.order_key = i.order_key
    LEFT JOIN review_by_order AS r
        ON r.order_key = i.order_key
    WHERE NOT o.is_canceled
    GROUP BY i.product_key
)
SELECT
    p.product_key,
    p.product_id,
    p.product_name,
    c.category_name,
    m.orders,
    m.quantity_sold,
    m.gross_revenue,
    m.net_revenue,
    m.refund_amount,
    m.recognized_revenue,
    m.cost_amount,
    m.margin_amount,
    m.recognized_margin_amount,
    m.margin_amount / NULLIF(m.net_revenue, 0) AS margin_pct,
    m.returned_quantity / NULLIF(m.quantity_sold, 0) AS return_rate,
    m.avg_unit_price,
    m.avg_review_score,
    COALESCE(a.abc_class, 'Sem classe') AS abc_class
FROM product_metrics AS m
JOIN dim_product AS p
    ON p.product_key = m.product_key
JOIN dim_category AS c
    ON c.category_key = p.category_key
LEFT JOIN gold_abc_products AS a
    ON a.product_key = m.product_key;

CREATE OR REPLACE VIEW vw_category_performance AS
WITH review_by_order AS (
    SELECT order_key, AVG(review_score) AS review_score
    FROM fact_reviews
    GROUP BY order_key
),
category_metrics AS (
    SELECT
        p.category_key,
        COUNT(DISTINCT i.product_key) AS products_sold,
        COUNT(DISTINCT i.order_key) AS orders,
        SUM(i.quantity) AS quantity_sold,
        SUM(i.item_gross_value) AS gross_revenue,
        SUM(i.item_net_value) AS net_revenue,
        SUM(i.refund_amount) AS refund_amount,
        SUM(i.recognized_revenue) AS recognized_revenue,
        SUM(i.item_margin_value) AS margin_amount,
        SUM(i.recognized_margin_value) AS recognized_margin_amount,
        SUM(i.returned_quantity) AS returned_quantity,
        AVG(r.review_score) AS avg_review_score
    FROM fact_order_items AS i
    JOIN fact_orders AS o
        ON o.order_key = i.order_key
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    LEFT JOIN review_by_order AS r
        ON r.order_key = i.order_key
    WHERE NOT o.is_canceled
    GROUP BY p.category_key
)
SELECT
    c.category_key,
    c.category_name,
    m.products_sold,
    m.orders,
    m.quantity_sold,
    m.gross_revenue,
    m.net_revenue,
    m.refund_amount,
    m.recognized_revenue,
    m.margin_amount,
    m.recognized_margin_amount,
    m.margin_amount / NULLIF(m.net_revenue, 0) AS margin_pct,
    m.returned_quantity / NULLIF(m.quantity_sold, 0) AS return_rate,
    m.avg_review_score,
    COALESCE(a.abc_class, 'Sem classe') AS abc_class
FROM category_metrics AS m
JOIN dim_category AS c
    ON c.category_key = m.category_key
LEFT JOIN gold_abc_categories AS a
    ON a.category_key = m.category_key;

CREATE OR REPLACE VIEW vw_seller_performance AS
WITH review_by_order AS (
    SELECT order_key, AVG(review_score) AS review_score
    FROM fact_reviews
    GROUP BY order_key
),
seller_order AS (
    SELECT
        seller_key,
        order_key,
        SUM(quantity) AS items,
        SUM(item_net_value) AS net_revenue,
        SUM(item_margin_value) AS margin_amount
    FROM fact_order_items
    GROUP BY seller_key, order_key
)
SELECT
    s.seller_key,
    s.seller_id,
    s.seller_name,
    s.seller_state AS state_code,
    g.region,
    COUNT(DISTINCT so.order_key) AS orders,
    SUM(so.items) FILTER (WHERE NOT o.is_canceled) AS items,
    SUM(so.net_revenue) FILTER (WHERE NOT o.is_canceled) AS net_revenue,
    SUM(so.margin_amount) FILTER (WHERE NOT o.is_canceled) AS margin_amount,
    AVG(o.delivery_days) FILTER (WHERE o.is_delivered) AS avg_delivery_days,
    COUNT(DISTINCT so.order_key) FILTER (WHERE o.is_late)
        / NULLIF(COUNT(DISTINCT so.order_key) FILTER (WHERE o.is_delivered), 0)
        AS late_delivery_rate,
    COUNT(DISTINCT so.order_key) FILTER (WHERE o.is_canceled)
        / NULLIF(COUNT(DISTINCT so.order_key), 0) AS cancellation_rate,
    AVG(r.review_score) AS avg_review_score
FROM seller_order AS so
JOIN dim_seller AS s
    ON s.seller_key = so.seller_key
LEFT JOIN dim_geography AS g
    ON g.geography_key = s.geography_key
JOIN fact_orders AS o
    ON o.order_key = so.order_key
LEFT JOIN review_by_order AS r
    ON r.order_key = so.order_key
GROUP BY
    s.seller_key,
    s.seller_id,
    s.seller_name,
    s.seller_state,
    g.region;

CREATE OR REPLACE VIEW vw_delivery_performance AS
WITH order_scope AS (
    SELECT DISTINCT
        i.order_key,
        i.seller_key,
        p.category_key
    FROM fact_order_items AS i
    JOIN dim_product AS p
        ON p.product_key = i.product_key
),
review_by_order AS (
    SELECT order_key, AVG(review_score) AS review_score
    FROM fact_reviews
    GROUP BY order_key
)
SELECT
    o.order_id,
    CAST(o.purchase_timestamp AS DATE) AS purchase_date,
    o.delivered_at,
    o.estimated_delivery_date AS estimated_delivery_at,
    s.seller_id,
    c.category_name,
    g.state_code,
    g.region,
    o.delivery_days,
    o.delay_days,
    o.is_late,
    o.freight_value AS freight_amount,
    o.net_revenue,
    r.review_score
FROM fact_orders AS o
JOIN order_scope AS os
    ON os.order_key = o.order_key
JOIN dim_seller AS s
    ON s.seller_key = os.seller_key
JOIN dim_category AS c
    ON c.category_key = os.category_key
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
LEFT JOIN review_by_order AS r
    ON r.order_key = o.order_key
WHERE o.is_delivered;

CREATE OR REPLACE VIEW vw_customer_retention AS
SELECT
    CAST(cohort_month AS DATE) AS cohort_month,
    CAST(cohort_month + cohort_index * INTERVAL '1 month' AS DATE) AS activity_month,
    cohort_index AS month_number,
    cohort_size,
    active_customers,
    retention_rate,
    cohort_revenue,
    SUM(cohort_revenue) OVER (
        PARTITION BY cohort_month
        ORDER BY cohort_index
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_cohort_revenue,
    cumulative_returned_customers,
    cumulative_return_rate
FROM gold_cohort_retention;

CREATE OR REPLACE VIEW vw_rfm_segments AS
SELECT
    customer_key,
    customer_id,
    CAST(reference_date AS DATE) AS reference_date,
    recency_days,
    frequency AS frequency_orders,
    monetary_value,
    r_score,
    f_score,
    m_score,
    rfm_score,
    rfm_segment AS segment,
    RANK() OVER (ORDER BY monetary_value DESC, customer_key) AS revenue_rank,
    customer_state AS state_code,
    customer_city
FROM gold_rfm;

CREATE OR REPLACE VIEW vw_cohort_retention AS
SELECT
    CAST(cohort_month AS DATE) AS cohort_month,
    CAST(cohort_month + cohort_index * INTERVAL '1 month' AS DATE) AS activity_month,
    cohort_index AS month_number,
    cohort_size,
    active_customers,
    retention_rate,
    cohort_revenue,
    SUM(cohort_revenue) OVER (
        PARTITION BY cohort_month
        ORDER BY cohort_index
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_cohort_revenue,
    cumulative_returned_customers,
    cumulative_return_rate,
    NOT is_incomplete_month AS is_complete_month
FROM gold_cohort_retention;

-- Grão: um pedido. Categoria e vendedor seguem o item principal usado por
-- vw_sales_overview, evitando que pedidos multitema sejam contados mais de uma vez.
CREATE OR REPLACE VIEW vw_cancellation_analysis AS
SELECT
    order_id,
    purchase_date,
    CAST(DATE_TRUNC('month', purchase_date) AS DATE) AS month_start,
    category_name,
    seller_id,
    seller_name,
    state_code,
    region,
    order_status,
    payment_type,
    is_cancelled,
    created_order_count AS orders,
    CAST(is_cancelled AS INTEGER) AS cancelled_orders,
    CAST(is_cancelled AS DOUBLE) AS cancellation_rate,
    cancelled_order_value
FROM vw_sales_overview;

CREATE OR REPLACE VIEW vw_review_analysis AS
WITH order_scope AS (
    SELECT DISTINCT
        i.order_key,
        i.seller_key,
        p.category_key
    FROM fact_order_items AS i
    JOIN dim_product AS p
        ON p.product_key = i.product_key
)
SELECT
    r.review_score,
    CASE
        WHEN r.review_score <= 2 THEN 'Negativa'
        WHEN r.review_score = 3 THEN 'Neutra'
        ELSE 'Positiva'
    END AS review_bucket,
    o.is_late,
    c.category_name,
    s.seller_id,
    COUNT(DISTINCT r.review_key) AS reviews,
    AVG(o.delivery_days) AS avg_delivery_days,
    AVG(o.delay_days) AS avg_delay_days,
    AVG(o.freight_value) AS avg_freight_amount,
    AVG(o.net_revenue) AS avg_order_value
FROM fact_reviews AS r
JOIN fact_orders AS o
    ON o.order_key = r.order_key
JOIN order_scope AS os
    ON os.order_key = o.order_key
JOIN dim_category AS c
    ON c.category_key = os.category_key
JOIN dim_seller AS s
    ON s.seller_key = os.seller_key
GROUP BY
    r.review_score,
    CASE
        WHEN r.review_score <= 2 THEN 'Negativa'
        WHEN r.review_score = 3 THEN 'Neutra'
        ELSE 'Positiva'
    END,
    o.is_late,
    c.category_name,
    s.seller_id;

-- Grão: exatamente uma linha por review válida. Categoria, vendedor e pagamento
-- são atributos principais do pedido, escolhidos deterministicamente pelo maior
-- valor líquido/pago; isso impede que pedidos multitem multipliquem avaliações.
CREATE OR REPLACE VIEW vw_customer_experience_reviews AS
WITH category_value AS (
    SELECT
        i.order_key,
        p.category_key,
        SUM(i.item_net_value) AS category_net_value
    FROM fact_order_items AS i
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    GROUP BY i.order_key, p.category_key
),
primary_category AS (
    SELECT order_key, category_key
    FROM category_value
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY order_key
        ORDER BY category_net_value DESC, category_key
    ) = 1
),
seller_value AS (
    SELECT
        order_key,
        seller_key,
        SUM(item_net_value) AS seller_net_value
    FROM fact_order_items
    GROUP BY order_key, seller_key
),
primary_seller AS (
    SELECT order_key, seller_key
    FROM seller_value
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY order_key
        ORDER BY seller_net_value DESC, seller_key
    ) = 1
),
primary_payment AS (
    SELECT order_key, payment_type
    FROM fact_payments
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY order_key
        ORDER BY payment_value DESC NULLS LAST, payment_key
    ) = 1
)
SELECT
    r.review_key,
    r.review_id,
    r.order_id,
    CAST(o.purchase_timestamp AS DATE) AS purchase_date,
    r.review_created_at,
    r.review_score,
    r.is_negative_review,
    o.is_late,
    o.delivery_days,
    o.delay_days,
    o.order_status,
    o.sales_channel,
    COALESCE(c.category_name, 'Sem categoria') AS category_name,
    s.seller_id,
    s.seller_name,
    g.state_code,
    g.region,
    pp.payment_type,
    cs.rfm_segment
FROM fact_reviews AS r
JOIN fact_orders AS o
    ON o.order_key = r.order_key
LEFT JOIN primary_category AS pc
    ON pc.order_key = o.order_key
LEFT JOIN dim_category AS c
    ON c.category_key = pc.category_key
LEFT JOIN primary_seller AS ps
    ON ps.order_key = o.order_key
LEFT JOIN dim_seller AS s
    ON s.seller_key = ps.seller_key
LEFT JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
LEFT JOIN primary_payment AS pp
    ON pp.order_key = o.order_key
LEFT JOIN gold_customer_summary AS cs
    ON cs.customer_key = o.customer_key
WHERE r.review_score IS NOT NULL;

-- Grão: uma regra por execução. O histórico técnico permanece na fato e a
-- rejeição total da execução é anexada sem alterar a contagem de regras.
CREATE OR REPLACE VIEW vw_data_quality_summary AS
SELECT
    q.run_id,
    q.run_at AS executed_at,
    q.severity,
    q.status,
    q.table_name,
    q.rule_id,
    q.rule_name,
    q.occurrence_count AS issue_count,
    q.affected_pct AS affected_percentage,
    CASE
        WHEN q.status = 'passed' THEN 'Nenhuma ação'
        WHEN q.severity IN ('critical', 'error') THEN 'Correção ou quarentena'
        ELSE 'Revisão recomendada'
    END AS action_taken,
    COALESCE(r.rows_rejected, 0) AS rows_rejected
FROM fact_data_quality AS q
LEFT JOIN fact_pipeline_runs AS r
    ON r.run_id = q.run_id;

-- Grão canônico: uma linha por violação de uma regra em um registro.
CREATE OR REPLACE VIEW vw_data_quality_occurrences AS
SELECT
    occurrence_id,
    run_id,
    rule_code,
    rule_name,
    severity,
    entity,
    record_id,
    source_row_index,
    column_name,
    observed_value,
    message,
    action_taken,
    quarantined_flag,
    detected_at
FROM fact_data_quality_occurrences;

-- Uma linha por execução, calculada das duas fontes canônicas.
CREATE OR REPLACE VIEW vw_data_quality_run_summary AS
WITH rules AS (
    SELECT
        run_id,
        MIN(run_at) AS executed_at,
        COUNT(*) AS rules_executed,
        COUNT(*) FILTER (WHERE status = 'passed') AS rules_passed,
        COUNT(*) FILTER (WHERE status = 'failed') AS rules_failed,
        SUM(occurrence_count) AS occurrences
    FROM fact_data_quality
    GROUP BY run_id
),
occurrences AS (
    SELECT
        run_id,
        COUNT(*) AS occurrence_rows,
        COUNT(DISTINCT entity || '|' || record_id) AS unique_affected_records,
        COUNT(DISTINCT entity || '|' || record_id)
            FILTER (WHERE quarantined_flag) AS quarantined_records,
        COUNT(DISTINCT entity || '|' || record_id)
            FILTER (WHERE NOT quarantined_flag) AS non_quarantined_records,
        COUNT(DISTINCT entity || '|' || record_id)
            FILTER (
                WHERE entity || '|' || record_id IN (
                    SELECT entity || '|' || record_id
                    FROM fact_data_quality_occurrences AS repeated
                    WHERE repeated.run_id = fact_data_quality_occurrences.run_id
                    GROUP BY entity, record_id
                    HAVING COUNT(*) > 1
                )
            ) AS records_with_multiple_occurrences
    FROM fact_data_quality_occurrences
    GROUP BY run_id
)
SELECT
    r.run_id,
    r.executed_at,
    r.rules_executed,
    r.rules_passed,
    r.rules_failed,
    r.rules_passed / NULLIF(r.rules_executed, 0) AS rule_approval_rate,
    r.occurrences,
    COALESCE(o.unique_affected_records, 0) AS unique_affected_records,
    COALESCE(o.quarantined_records, 0) AS quarantined_records,
    COALESCE(o.non_quarantined_records, 0) AS non_quarantined_records,
    COALESCE(o.records_with_multiple_occurrences, 0)
        AS records_with_multiple_occurrences,
    r.occurrences / NULLIF(o.unique_affected_records, 0)
        AS occurrences_per_affected_record,
    p.status AS run_status
FROM rules AS r
LEFT JOIN occurrences AS o USING (run_id)
LEFT JOIN fact_pipeline_runs AS p USING (run_id);

CREATE OR REPLACE VIEW vw_pipeline_history AS
SELECT
    run_id,
    started_at,
    finished_at AS ended_at,
    status,
    CAST(NULL AS VARCHAR) AS stage,
    CAST(NULL AS BIGINT) AS rows_read,
    rows_processed,
    rows_rejected,
    CAST(NULL AS BIGINT) AS warning_count,
    duration_seconds,
    CAST(NULL AS BIGINT) AS seed
FROM fact_pipeline_runs;

CREATE OR REPLACE VIEW vw_operational_funnel AS
WITH funnel AS (
    SELECT
        *,
        MAX(stage_count) FILTER (WHERE stage_order = 1) OVER (
            PARTITION BY year_month, category_key, geography_key
        ) AS start_stage_count
    FROM gold_operational_funnel
)
SELECT
    CAST(STRPTIME(year_month || '-01', '%Y-%m-%d') AS DATE) AS analysis_month,
    category_key,
    geography_key,
    category_name,
    state_name,
    region,
    stage_order,
    stage_name,
    stage_count AS reached_orders,
    previous_stage_count AS previous_stage_orders,
    stage_loss_count AS lost_orders,
    step_conversion_rate AS conversion_from_previous_pct,
    stage_count / NULLIF(start_stage_count, 0) AS conversion_from_start_pct,
    avg_hours_from_previous
FROM funnel;

-- Grão: um pedido. Esta é a fonte do funil exibido no dashboard; todas as
-- dimensões dos filtros globais permanecem no mesmo registro, sem somar cubos
-- agregados nem interpretar o membro desconhecido (chave 0) como total.
CREATE OR REPLACE VIEW vw_operational_funnel_orders AS
WITH review_by_order AS (
    SELECT
        order_key,
        MIN(review_created_at) AS reviewed_at,
        TRUE AS has_valid_review
    FROM fact_reviews
    WHERE review_score IS NOT NULL
    GROUP BY order_key
),
payment_by_order AS (
    SELECT DISTINCT order_key
    FROM fact_payments
),
lifecycle AS (
    SELECT
        so.*,
        o.order_key,
        o.customer_key,
        o.approved_at,
        o.shipped_at,
        o.delivered_at,
        r.reviewed_at,
        COALESCE(r.has_valid_review, FALSE) AS has_valid_review,
        TRUE AS stage_created,
        (o.approved_at IS NOT NULL OR p.order_key IS NOT NULL) AS stage_paid
    FROM vw_sales_overview AS so
    JOIN fact_orders AS o
        ON o.order_id = so.order_id
    LEFT JOIN payment_by_order AS p
        ON p.order_key = o.order_key
    LEFT JOIN review_by_order AS r
        ON r.order_key = o.order_key
)
SELECT
    l.*,
    rfm.rfm_segment,
    (stage_paid AND shipped_at IS NOT NULL) AS stage_shipped,
    (stage_paid AND shipped_at IS NOT NULL AND delivered_at IS NOT NULL)
        AS stage_delivered,
    (
        stage_paid
        AND shipped_at IS NOT NULL
        AND delivered_at IS NOT NULL
        AND has_valid_review
    ) AS stage_reviewed
FROM lifecycle AS l
LEFT JOIN gold_rfm AS rfm
    ON rfm.customer_key = l.customer_key;

-- Grão: uma solicitação de devolução de item.
CREATE OR REPLACE VIEW vw_return_analysis AS
WITH primary_payment AS (
    SELECT
        order_key,
        payment_type
    FROM fact_payments
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY order_key
        ORDER BY payment_value DESC, payment_key
    ) = 1
)
SELECT
    r.return_id,
    r.order_id,
    r.order_item_id,
    CAST(r.return_date AS DATE) AS return_date,
    CAST(o.purchase_timestamp AS DATE) AS purchase_date,
    r.return_reason,
    r.return_status,
    r.return_quantity,
    r.refund_amount,
    r.recognized_refund_amount,
    r.is_completed_return,
    p.product_id,
    p.product_name,
    c.category_name,
    s.seller_id,
    s.seller_name,
    g.state_code,
    g.region,
    o.order_status,
    o.sales_channel,
    pp.payment_type,
    rfm.rfm_segment
FROM fact_returns AS r
JOIN fact_orders AS o
    ON o.order_key = r.order_key
JOIN dim_product AS p
    ON p.product_key = r.product_key
JOIN dim_category AS c
    ON c.category_key = p.category_key
JOIN dim_seller AS s
    ON s.seller_key = r.seller_key
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
LEFT JOIN primary_payment AS pp
    ON pp.order_key = o.order_key
LEFT JOIN gold_rfm AS rfm
    ON rfm.customer_key = o.customer_key;

-- Grão: canal de venda.
CREATE OR REPLACE VIEW vw_channel_performance AS
SELECT
    o.sales_channel,
    COUNT(DISTINCT o.order_id) AS created_orders,
    COUNT(DISTINCT o.order_id) FILTER (WHERE NOT o.is_canceled) AS valid_orders,
    COUNT(DISTINCT o.customer_id) FILTER (WHERE NOT o.is_canceled) AS customers,
    SUM(o.net_revenue) FILTER (WHERE NOT o.is_canceled) AS net_revenue,
    SUM(o.refund_amount) FILTER (WHERE NOT o.is_canceled) AS refund_amount,
    SUM(o.recognized_revenue) FILTER (WHERE NOT o.is_canceled) AS recognized_revenue,
    SUM(o.recognized_margin_value) FILTER (WHERE NOT o.is_canceled)
        AS recognized_margin_amount,
    AVG(o.recognized_revenue) FILTER (WHERE NOT o.is_canceled) AS average_ticket,
    COUNT(*) FILTER (WHERE o.has_return)
        / NULLIF(COUNT(*) FILTER (WHERE NOT o.is_canceled), 0) AS returned_order_rate,
    COUNT(*) FILTER (WHERE o.is_canceled)
        / NULLIF(COUNT(*), 0) AS cancellation_rate
FROM fact_orders AS o
GROUP BY o.sales_channel;

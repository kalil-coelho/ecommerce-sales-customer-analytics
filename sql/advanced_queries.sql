-- Consultas avançadas (12)
-- Compatibilidade: DuckDB.

-- Consulta A01
-- Pergunta de negócio: qual foi o pedido válido mais recente de cada cliente?
-- Conceito SQL: ROW_NUMBER com PARTITION BY e QUALIFY.
-- Interpretação esperada: retorna uma linha por cliente e permite medir recência
-- sem duplicidade em caso de timestamps iguais.
SELECT
    c.customer_id,
    o.order_id,
    o.purchase_timestamp,
    o.net_revenue,
    ROW_NUMBER() OVER (
        PARTITION BY o.customer_key
        ORDER BY o.purchase_timestamp DESC, o.order_key DESC
    ) AS order_recency_rank
FROM fact_orders AS o
JOIN dim_customer AS c
    ON c.customer_key = o.customer_key
WHERE NOT o.is_canceled
QUALIFY order_recency_rank = 1
ORDER BY o.purchase_timestamp DESC;

-- Consulta A02
-- Pergunta de negócio: quais produtos lideram a receita e como empates são tratados?
-- Conceito SQL: RANK sobre uma agregação.
-- Interpretação esperada: produtos com a mesma receita recebem a mesma posição e a
-- próxima posição pode conter lacunas.
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        SUM(i.item_net_value) AS revenue
    FROM fact_order_items AS i
    JOIN fact_orders AS o
        ON o.order_key = i.order_key
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    WHERE NOT o.is_canceled
    GROUP BY p.product_id, p.product_name
)
SELECT
    product_id,
    product_name,
    ROUND(revenue, 2) AS revenue,
    RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM product_revenue
ORDER BY revenue_rank, product_id
LIMIT 50;

-- Consulta A03
-- Pergunta de negócio: quais categorias ocuparam as três maiores posições em cada mês?
-- Conceito SQL: DENSE_RANK particionado por período.
-- Interpretação esperada: preserva todas as categorias empatadas no top 3 mensal,
-- sem pular posições após empates.
WITH monthly_category AS (
    SELECT
        CAST(DATE_TRUNC('month', o.purchase_timestamp) AS DATE) AS month_start,
        c.category_name,
        SUM(i.item_net_value) AS revenue
    FROM fact_order_items AS i
    JOIN fact_orders AS o
        ON o.order_key = i.order_key
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    JOIN dim_category AS c
        ON c.category_key = p.category_key
    WHERE NOT o.is_canceled
    GROUP BY
        CAST(DATE_TRUNC('month', o.purchase_timestamp) AS DATE),
        c.category_name
),
ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (
            PARTITION BY month_start
            ORDER BY revenue DESC
        ) AS category_rank
    FROM monthly_category
)
SELECT
    month_start,
    category_name,
    ROUND(revenue, 2) AS revenue,
    category_rank
FROM ranked
WHERE category_rank <= 3
ORDER BY month_start, category_rank, category_name;

-- Consulta A04
-- Pergunta de negócio: qual a variação de receita mês contra mês?
-- Conceito SQL: LAG e cálculo de variação percentual.
-- Interpretação esperada: compara cada mês ao anterior; o primeiro mês não possui
-- referência e retorna nulo.
WITH monthly AS (
    SELECT
        CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS month_start,
        SUM(net_revenue) AS revenue
    FROM fact_orders
    WHERE NOT is_canceled
    GROUP BY CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE)
),
with_previous AS (
    SELECT
        *,
        LAG(revenue) OVER (ORDER BY month_start) AS previous_revenue
    FROM monthly
)
SELECT
    month_start,
    ROUND(revenue, 2) AS revenue,
    ROUND(previous_revenue, 2) AS previous_revenue,
    ROUND(
        100.0 * (revenue - previous_revenue) / NULLIF(previous_revenue, 0),
        2
    ) AS mom_growth_pct
FROM with_previous
ORDER BY month_start;

-- Consulta A05
-- Pergunta de negócio: quanto tempo decorre até a próxima compra de cada cliente?
-- Conceito SQL: LEAD particionado por cliente.
-- Interpretação esperada: calcula o intervalo entre compras válidas; a última compra
-- de cada cliente não tem próxima data e retorna nulo.
SELECT
    c.customer_id,
    o.order_id,
    CAST(o.purchase_timestamp AS DATE) AS purchase_date,
    LEAD(CAST(o.purchase_timestamp AS DATE)) OVER (
        PARTITION BY o.customer_key
        ORDER BY o.purchase_timestamp, o.order_key
    ) AS next_purchase_date,
    DATE_DIFF(
        'day',
        CAST(o.purchase_timestamp AS DATE),
        LEAD(CAST(o.purchase_timestamp AS DATE)) OVER (
            PARTITION BY o.customer_key
            ORDER BY o.purchase_timestamp, o.order_key
        )
    ) AS days_to_next_purchase
FROM fact_orders AS o
JOIN dim_customer AS c
    ON c.customer_key = o.customer_key
WHERE NOT o.is_canceled
ORDER BY c.customer_id, purchase_date;

-- Consulta A06
-- Pergunta de negócio: qual a tendência suavizada de receita em três meses?
-- Conceito SQL: média móvel com frame ROWS.
-- Interpretação esperada: reduz ruído de curto prazo; nos dois primeiros meses a
-- janela contém menos de três observações.
WITH monthly AS (
    SELECT
        CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS month_start,
        SUM(net_revenue) AS revenue
    FROM fact_orders
    WHERE NOT is_canceled
    GROUP BY CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE)
)
SELECT
    month_start,
    ROUND(revenue, 2) AS revenue,
    ROUND(AVG(revenue) OVER (
        ORDER BY month_start
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_3m
FROM monthly
ORDER BY month_start;

-- Consulta A07
-- Pergunta de negócio: quais produtos pertencem às classes A, B e C por receita?
-- Conceito SQL: SUM acumulado, percentual acumulado e CASE.
-- Interpretação esperada: aplica limites analíticos do projeto (A até 80%, B até
-- 95%, C acima disso); os limites são configuráveis e não universais.
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        SUM(i.item_net_value) AS revenue
    FROM fact_order_items AS i
    JOIN fact_orders AS o
        ON o.order_key = i.order_key
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    WHERE NOT o.is_canceled
    GROUP BY p.product_id, p.product_name
),
shares AS (
    SELECT
        *,
        revenue / NULLIF(SUM(revenue) OVER (), 0) AS revenue_share,
        SUM(revenue) OVER (
            ORDER BY revenue DESC, product_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / NULLIF(SUM(revenue) OVER (), 0) AS cumulative_share
    FROM product_revenue
)
SELECT
    product_id,
    product_name,
    ROUND(revenue, 2) AS revenue,
    ROUND(100.0 * revenue_share, 2) AS revenue_share_pct,
    ROUND(100.0 * cumulative_share, 2) AS cumulative_share_pct,
    CASE
        WHEN cumulative_share <= 0.80 THEN 'A'
        WHEN cumulative_share <= 0.95 THEN 'B'
        ELSE 'C'
    END AS abc_class
FROM shares
ORDER BY revenue DESC, product_id;

-- Consulta A08
-- Pergunta de negócio: qual a retenção mensal por cohort de primeira compra?
-- Conceito SQL: múltiplas CTEs, DATE_DIFF, contagens distintas e janela.
-- Interpretação esperada: mês 0 representa aquisição; meses seguintes medem a
-- proporção do cohort que voltou a realizar pedido não cancelado.
WITH valid_orders AS (
    SELECT
        customer_key,
        CAST(DATE_TRUNC('month', purchase_timestamp) AS DATE) AS activity_month
    FROM fact_orders
    WHERE NOT is_canceled
),
first_purchase AS (
    SELECT
        customer_key,
        MIN(activity_month) AS cohort_month
    FROM valid_orders
    GROUP BY customer_key
),
cohort_activity AS (
    SELECT
        f.cohort_month,
        v.activity_month,
        DATE_DIFF('month', f.cohort_month, v.activity_month) AS month_number,
        COUNT(DISTINCT v.customer_key) AS active_customers
    FROM valid_orders AS v
    JOIN first_purchase AS f
        ON f.customer_key = v.customer_key
    GROUP BY f.cohort_month, v.activity_month
),
with_size AS (
    SELECT
        *,
        MAX(active_customers) FILTER (WHERE month_number = 0)
            OVER (PARTITION BY cohort_month) AS cohort_size
    FROM cohort_activity
)
SELECT
    cohort_month,
    activity_month,
    month_number,
    cohort_size,
    active_customers,
    ROUND(100.0 * active_customers / NULLIF(cohort_size, 0), 2) AS retention_rate_pct
FROM with_size
ORDER BY cohort_month, month_number;

-- Consulta A09
-- Pergunta de negócio: como preparar uma matriz de cohort para visualização?
-- Conceito SQL: agregação condicional com PIVOT dinâmico limitado a 12 meses.
-- Interpretação esperada: cada linha é um cohort e cada coluna é a retenção em um
-- mês desde a aquisição; meses não observados permanecem nulos.
SELECT *
FROM (
    SELECT
        cohort_month,
        month_number,
        retention_rate
    FROM vw_cohort_retention
    WHERE month_number BETWEEN 0 AND 11
)
PIVOT (
    MAX(retention_rate)
    FOR month_number IN (
        0 AS month_00,
        1 AS month_01,
        2 AS month_02,
        3 AS month_03,
        4 AS month_04,
        5 AS month_05,
        6 AS month_06,
        7 AS month_07,
        8 AS month_08,
        9 AS month_09,
        10 AS month_10,
        11 AS month_11
    )
)
ORDER BY cohort_month;

-- Consulta A10
-- Pergunta de negócio: como calcular scores RFM diretamente dos fatos?
-- Conceito SQL: CTEs, NTILE, funções de janela e CASE.
-- Interpretação esperada: atribui quintis relativos à fotografia; menor recência é
-- melhor, enquanto maior frequência e valor recebem scores maiores.
WITH reference AS (
    SELECT MAX(CAST(purchase_timestamp AS DATE)) + INTERVAL '1 day' AS reference_date
    FROM fact_orders
    WHERE NOT is_canceled
),
customer_metrics AS (
    SELECT
        o.customer_key,
        MAX(CAST(o.purchase_timestamp AS DATE)) AS last_purchase_date,
        COUNT(DISTINCT o.order_key) AS frequency_orders,
        SUM(o.net_revenue) AS monetary_value
    FROM fact_orders AS o
    WHERE NOT o.is_canceled
    GROUP BY o.customer_key
),
scored AS (
    SELECT
        m.*,
        DATE_DIFF('day', m.last_purchase_date, r.reference_date) AS recency_days,
        6 - NTILE(5) OVER (
            ORDER BY DATE_DIFF('day', m.last_purchase_date, r.reference_date)
        ) AS r_score,
        NTILE(5) OVER (ORDER BY m.frequency_orders) AS f_score,
        NTILE(5) OVER (ORDER BY m.monetary_value) AS m_score
    FROM customer_metrics AS m
    CROSS JOIN reference AS r
)
SELECT
    c.customer_id,
    s.recency_days,
    s.frequency_orders,
    ROUND(s.monetary_value, 2) AS monetary_value,
    s.r_score,
    s.f_score,
    s.m_score,
    CONCAT(s.r_score, s.f_score, s.m_score) AS rfm_score,
    CASE
        WHEN s.r_score >= 4 AND s.f_score >= 4 AND s.m_score >= 4 THEN 'Campeões'
        WHEN s.r_score >= 3 AND s.f_score >= 4 THEN 'Clientes fiéis'
        WHEN s.r_score >= 4 AND s.f_score BETWEEN 2 AND 3 THEN 'Potenciais fiéis'
        WHEN s.r_score = 5 AND s.f_score = 1 THEN 'Novos clientes'
        WHEN s.r_score >= 4 AND s.f_score = 1 THEN 'Promissores'
        WHEN s.r_score BETWEEN 2 AND 3 AND s.f_score >= 3 THEN 'Precisam de atenção'
        WHEN s.r_score <= 2 AND s.f_score >= 4 THEN 'Em risco'
        WHEN s.r_score <= 2 AND s.f_score BETWEEN 2 AND 3 THEN 'Hibernando'
        ELSE 'Perdidos'
    END AS segment
FROM scored AS s
JOIN dim_customer AS c
    ON c.customer_key = s.customer_key
ORDER BY monetary_value DESC;

-- Consulta A11
-- Pergunta de negócio: quanto da receita está concentrado nos 10% maiores clientes?
-- Conceito SQL: CUME_DIST, janela e agregação condicional.
-- Interpretação esperada: quantifica concentração histórica na cauda superior; o
-- resultado não mede risco de crédito nem concentração futura.
WITH customer_revenue AS (
    SELECT
        customer_key,
        SUM(net_revenue) AS revenue
    FROM fact_orders
    WHERE NOT is_canceled
    GROUP BY customer_key
),
ranked AS (
    SELECT
        *,
        CUME_DIST() OVER (ORDER BY revenue DESC) AS cumulative_customer_fraction
    FROM customer_revenue
)
SELECT
    COUNT(*) FILTER (WHERE cumulative_customer_fraction <= 0.10) AS top_customer_count,
    COUNT(*) AS total_customer_count,
    ROUND(
        100.0 * SUM(revenue) FILTER (WHERE cumulative_customer_fraction <= 0.10)
        / NULLIF(SUM(revenue), 0),
        2
    ) AS top_10pct_revenue_share_pct
FROM ranked;

-- Consulta A12
-- Pergunta de negócio: quais são os percentis de prazo de entrega por região?
-- Conceito SQL: quantile_cont, FILTER e agrupamento.
-- Interpretação esperada: compara mediana e cauda de entrega; P90 alto sinaliza
-- experiências lentas mesmo quando a média parece aceitável.
SELECT
    g.region,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.delivery_days), 2) AS avg_delivery_days,
    ROUND(QUANTILE_CONT(o.delivery_days, 0.50), 2) AS p50_delivery_days,
    ROUND(QUANTILE_CONT(o.delivery_days, 0.75), 2) AS p75_delivery_days,
    ROUND(QUANTILE_CONT(o.delivery_days, 0.90), 2) AS p90_delivery_days
FROM fact_orders AS o
JOIN dim_geography AS g
    ON g.geography_key = o.geography_key
WHERE o.is_delivered
GROUP BY g.region
ORDER BY p90_delivery_days DESC;

-- Consulta A13
-- Pergunta de negócio: quais categorias combinam maior devolução e maior perda financeira?
-- Conceito SQL: CTEs, agregação condicional e reconciliação entre fatos.
-- Interpretação esperada: separa volume devolvido de impacto financeiro; taxas altas
-- orientam investigação, mas não provam problema de produto sem controle de mix.
WITH category_sales AS (
    SELECT
        p.category_key,
        COUNT(DISTINCT i.order_key) AS orders,
        SUM(i.item_net_value) AS net_revenue,
        SUM(i.refund_amount) AS refund_amount,
        SUM(i.recognized_revenue) AS recognized_revenue,
        COUNT(DISTINCT i.order_key) FILTER (WHERE i.has_return) AS returned_orders
    FROM fact_order_items AS i
    JOIN dim_product AS p
        ON p.product_key = i.product_key
    GROUP BY p.category_key
)
SELECT
    c.category_name,
    s.orders,
    s.returned_orders,
    ROUND(100.0 * s.returned_orders / NULLIF(s.orders, 0), 2) AS return_rate_pct,
    ROUND(s.net_revenue, 2) AS net_revenue_before_returns,
    ROUND(s.refund_amount, 2) AS refund_amount,
    ROUND(s.recognized_revenue, 2) AS recognized_revenue
FROM category_sales AS s
JOIN dim_category AS c
    ON c.category_key = s.category_key
ORDER BY refund_amount DESC, return_rate_pct DESC;

-- Consulta A14
-- Pergunta de negócio: como os canais se comparam em receita retida e devoluções?
-- Conceito SQL: métricas condicionais, percentuais seguros e ordenação multicritério.
-- Interpretação esperada: evidencia eficiência comercial após reembolsos; o canal com
-- maior receita bruta pode não liderar receita reconhecida ou margem.
SELECT
    sales_channel,
    COUNT(DISTINCT order_key) FILTER (WHERE NOT is_canceled) AS valid_orders,
    ROUND(SUM(net_revenue), 2) AS net_revenue_before_returns,
    ROUND(SUM(refund_amount), 2) AS refund_amount,
    ROUND(SUM(recognized_revenue), 2) AS recognized_revenue,
    ROUND(SUM(recognized_margin_value), 2) AS recognized_margin,
    ROUND(
        100.0 * COUNT(DISTINCT order_key) FILTER (WHERE has_return AND NOT is_canceled)
        / NULLIF(COUNT(DISTINCT order_key) FILTER (WHERE NOT is_canceled), 0),
        2
    ) AS return_rate_pct
FROM fact_orders
GROUP BY sales_channel
ORDER BY recognized_revenue DESC;

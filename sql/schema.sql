-- Contrato físico DuckDB do projeto.
--
-- O pipeline executa este arquivo antes de substituir as tabelas pelos DataFrames
-- validados. Por isso o DDL é deliberadamente livre de FKs, índices e constraints
-- que impediriam CREATE OR REPLACE TABLE em cargas repetidas.

BEGIN TRANSACTION;

-- Views de uma execução anterior precisam ser removidas antes da troca atômica
-- das tabelas-base.
DROP VIEW IF EXISTS vw_operational_funnel;
DROP VIEW IF EXISTS vw_operational_funnel_orders;
DROP VIEW IF EXISTS vw_pipeline_history;
DROP VIEW IF EXISTS vw_data_quality_summary;
DROP VIEW IF EXISTS vw_data_quality_occurrences;
DROP VIEW IF EXISTS vw_data_quality_run_summary;
DROP VIEW IF EXISTS vw_review_analysis;
DROP VIEW IF EXISTS vw_customer_experience_reviews;
DROP VIEW IF EXISTS vw_cancellation_analysis;
DROP VIEW IF EXISTS vw_cohort_retention;
DROP VIEW IF EXISTS vw_rfm_segments;
DROP VIEW IF EXISTS vw_customer_retention;
DROP VIEW IF EXISTS vw_delivery_performance;
DROP VIEW IF EXISTS vw_seller_performance;
DROP VIEW IF EXISTS vw_category_performance;
DROP VIEW IF EXISTS vw_product_performance;
DROP VIEW IF EXISTS vw_customer_summary;
DROP VIEW IF EXISTS vw_monthly_revenue;
DROP VIEW IF EXISTS vw_sales_overview;
DROP VIEW IF EXISTS vw_return_analysis;
DROP VIEW IF EXISTS vw_channel_performance;

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key BIGINT,
    customer_id VARCHAR,
    customer_unique_id VARCHAR,
    geography_id VARCHAR,
    customer_city VARCHAR,
    customer_state VARCHAR,
    created_at TIMESTAMP_NS,
    acquisition_channel VARCHAR,
    customer_status VARCHAR,
    geography_key BIGINT
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key BIGINT,
    product_id VARCHAR,
    sku VARCHAR,
    product_name VARCHAR,
    category_id VARCHAR,
    list_price DOUBLE,
    unit_price DOUBLE,
    unit_cost DOUBLE,
    weight_g BIGINT,
    is_active BOOLEAN,
    category_key BIGINT
);

CREATE TABLE IF NOT EXISTS dim_category (
    category_key BIGINT,
    category_id VARCHAR,
    category_name VARCHAR,
    department VARCHAR,
    is_active BOOLEAN
);

CREATE TABLE IF NOT EXISTS dim_seller (
    seller_key BIGINT,
    seller_id VARCHAR,
    seller_name VARCHAR,
    geography_id VARCHAR,
    seller_city VARCHAR,
    seller_state VARCHAR,
    onboarding_date TIMESTAMP_NS,
    seller_status VARCHAR,
    geography_key BIGINT
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key BIGINT,
    full_date TIMESTAMP_NS,
    year INTEGER,
    quarter INTEGER,
    month INTEGER,
    month_name VARCHAR,
    year_month VARCHAR,
    week_of_year BIGINT,
    day_of_month INTEGER,
    day_of_week INTEGER,
    is_weekend BOOLEAN
);

CREATE TABLE IF NOT EXISTS dim_geography (
    geography_key BIGINT,
    geography_id VARCHAR,
    city VARCHAR,
    state VARCHAR,
    state_code VARCHAR,
    state_name VARCHAR,
    region VARCHAR,
    geo_cluster_code VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_payment_type (
    payment_type_key BIGINT,
    payment_type VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_order_status (
    order_status_key BIGINT,
    order_status VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_channel (
    channel_key BIGINT,
    sales_channel VARCHAR
);

-- Grão: um pedido.
CREATE TABLE IF NOT EXISTS fact_orders (
    order_key BIGINT,
    order_id VARCHAR,
    customer_id VARCHAR,
    customer_key BIGINT,
    geography_key BIGINT,
    order_status_key BIGINT,
    order_status VARCHAR,
    channel_key BIGINT,
    sales_channel VARCHAR,
    order_date_key BIGINT,
    approved_date_key BIGINT,
    shipped_date_key BIGINT,
    delivered_date_key BIGINT,
    estimated_delivery_date_key BIGINT,
    purchase_timestamp TIMESTAMP_NS,
    approved_at TIMESTAMP_NS,
    shipped_at TIMESTAMP_NS,
    delivered_at TIMESTAMP_NS,
    estimated_delivery_date TIMESTAMP_NS,
    item_count BIGINT,
    total_quantity BIGINT,
    freight_value DOUBLE,
    gross_revenue DOUBLE,
    item_discount_value DOUBLE,
    coupon_discount DOUBLE,
    net_revenue DOUBLE,
    cost_value DOUBLE,
    margin_value DOUBLE,
    margin_pct DOUBLE,
    return_count BIGINT,
    returned_quantity DOUBLE,
    refund_amount DOUBLE,
    recognized_revenue DOUBLE,
    recognized_cost_value DOUBLE,
    recognized_margin_value DOUBLE,
    return_rate DOUBLE,
    has_return BOOLEAN,
    order_total_value DOUBLE,
    delivery_days DOUBLE,
    delay_days DOUBLE,
    is_delivered BOOLEAN,
    is_on_time BOOLEAN,
    is_late BOOLEAN,
    is_canceled BOOLEAN,
    order_sequence BIGINT,
    customer_order_type VARCHAR
);

-- Grão: um item numerado de pedido.
CREATE TABLE IF NOT EXISTS fact_order_items (
    order_item_key BIGINT,
    order_id VARCHAR,
    order_key BIGINT,
    order_item_id VARCHAR,
    order_date_key BIGINT,
    customer_key BIGINT,
    product_key BIGINT,
    seller_key BIGINT,
    product_id VARCHAR,
    seller_id VARCHAR,
    quantity BIGINT,
    unit_price DOUBLE,
    freight_value DOUBLE,
    item_gross_value DOUBLE,
    item_discount_value DOUBLE,
    item_coupon_discount DOUBLE,
    item_net_value DOUBLE,
    item_cost_value DOUBLE,
    item_margin_value DOUBLE,
    return_count BIGINT,
    returned_quantity DOUBLE,
    refund_amount DOUBLE,
    recognized_revenue DOUBLE,
    recognized_cost_value DOUBLE,
    recognized_margin_value DOUBLE,
    has_return BOOLEAN,
    is_canceled BOOLEAN
);

-- Grão: uma transação de pagamento.
CREATE TABLE IF NOT EXISTS fact_payments (
    payment_key BIGINT,
    payment_id VARCHAR,
    order_id VARCHAR,
    order_key BIGINT,
    customer_key BIGINT,
    order_date_key BIGINT,
    payment_type_key BIGINT,
    payment_type VARCHAR,
    installments BIGINT,
    payment_value DOUBLE
);

-- Grão: uma avaliação.
CREATE TABLE IF NOT EXISTS fact_reviews (
    review_key BIGINT,
    review_id VARCHAR,
    order_id VARCHAR,
    order_key BIGINT,
    customer_key BIGINT,
    order_date_key BIGINT,
    review_date_key BIGINT,
    review_created_at TIMESTAMP_NS,
    review_score DOUBLE,
    is_negative_review BOOLEAN,
    is_late BOOLEAN
);

-- Grão: uma solicitação de devolução de item.
CREATE TABLE IF NOT EXISTS fact_returns (
    return_key BIGINT,
    return_id VARCHAR,
    order_id VARCHAR,
    order_key BIGINT,
    order_item_id VARCHAR,
    order_item_key BIGINT,
    customer_key BIGINT,
    product_key BIGINT,
    seller_key BIGINT,
    order_date_key BIGINT,
    return_date_key BIGINT,
    return_date TIMESTAMP_NS,
    return_reason VARCHAR,
    return_status VARCHAR,
    return_quantity BIGINT,
    refund_amount DOUBLE,
    recognized_refund_amount DOUBLE,
    is_completed_return BOOLEAN
);

-- Fatos de observabilidade no mesmo schema materializado pelo pipeline.
CREATE TABLE IF NOT EXISTS fact_pipeline_runs (
    pipeline_run_key BIGINT,
    run_id VARCHAR,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    duration_seconds DOUBLE,
    status VARCHAR,
    rows_processed BIGINT,
    rows_rejected BIGINT,
    quality_rules BIGINT,
    quality_approval_rate DOUBLE
);

CREATE TABLE IF NOT EXISTS fact_data_quality (
    data_quality_key BIGINT,
    rule_id VARCHAR,
    rule_name VARCHAR,
    description VARCHAR,
    table_name VARCHAR,
    column_name VARCHAR,
    severity VARCHAR,
    occurrence_count BIGINT,
    affected_pct DOUBLE,
    status VARCHAR,
    run_at TIMESTAMP WITH TIME ZONE,
    examples VARCHAR,
    run_id VARCHAR
);

CREATE TABLE IF NOT EXISTS fact_data_quality_occurrences (
    occurrence_id VARCHAR,
    run_id VARCHAR,
    rule_code VARCHAR,
    rule_name VARCHAR,
    severity VARCHAR,
    entity VARCHAR,
    record_id VARCHAR,
    source_row_index VARCHAR,
    column_name VARCHAR,
    observed_value VARCHAR,
    message VARCHAR,
    action_taken VARCHAR,
    quarantined_flag BOOLEAN,
    detected_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS gold_monthly_kpis (
    year_month VARCHAR,
    gross_revenue DOUBLE,
    net_revenue DOUBLE,
    recognized_revenue DOUBLE,
    cost_value DOUBLE,
    margin_value DOUBLE,
    recognized_cost_value DOUBLE,
    recognized_margin_value DOUBLE,
    refunds DOUBLE,
    returned_units DOUBLE,
    returned_orders BIGINT,
    orders BIGINT,
    items BIGINT,
    unique_customers BIGINT,
    new_customers BIGINT,
    recurring_orders BIGINT,
    average_delivery_days DOUBLE,
    on_time_orders BIGINT,
    delivered_orders BIGINT,
    late_orders BIGINT,
    average_delay_days DOUBLE,
    freight_value DOUBLE,
    total_created_orders BIGINT,
    canceled_orders BIGINT,
    average_ticket DOUBLE,
    average_item_value DOUBLE,
    margin_pct DOUBLE,
    recognized_margin_pct DOUBLE,
    return_rate DOUBLE,
    refund_rate DOUBLE,
    monthly_growth DOUBLE,
    annualized_growth DOUBLE,
    cumulative_revenue DOUBLE,
    on_time_rate DOUBLE,
    late_rate DOUBLE,
    cancellation_rate DOUBLE,
    freight_pct_of_revenue DOUBLE,
    average_review DOUBLE,
    negative_review_rate DOUBLE,
    reviewed_orders BIGINT
);

CREATE TABLE IF NOT EXISTS gold_sales_snapshot (
    gross_revenue DOUBLE,
    net_revenue DOUBLE,
    recognized_revenue DOUBLE,
    cost_value DOUBLE,
    margin_value DOUBLE,
    recognized_cost_value DOUBLE,
    recognized_margin_value DOUBLE,
    refund_amount DOUBLE,
    margin_pct DOUBLE,
    recognized_margin_pct DOUBLE,
    orders BIGINT,
    items BIGINT,
    returned_units DOUBLE,
    returned_orders BIGINT,
    return_rate DOUBLE,
    refund_rate DOUBLE,
    average_ticket DOUBLE,
    unique_customers BIGINT,
    repeat_customers BIGINT,
    repeat_rate DOUBLE,
    average_delivery_days DOUBLE,
    on_time_rate DOUBLE,
    late_rate DOUBLE,
    cancellation_rate DOUBLE,
    average_freight DOUBLE,
    average_review DOUBLE,
    negative_review_rate DOUBLE
);

CREATE TABLE IF NOT EXISTS gold_rfm (
    customer_key BIGINT,
    customer_id VARCHAR,
    last_purchase TIMESTAMP_NS,
    frequency BIGINT,
    monetary_value DOUBLE,
    average_ticket DOUBLE,
    recency_days BIGINT,
    r_score BIGINT,
    f_score BIGINT,
    m_score BIGINT,
    rfm_score VARCHAR,
    rfm_segment VARCHAR,
    customer_state VARCHAR,
    customer_city VARCHAR,
    geography_key BIGINT,
    reference_date TIMESTAMP_NS
);

CREATE TABLE IF NOT EXISTS gold_customer_summary (
    customer_key BIGINT,
    customer_id VARCHAR,
    first_purchase TIMESTAMP_NS,
    last_purchase TIMESTAMP_NS,
    orders BIGINT,
    historical_revenue DOUBLE,
    historical_margin DOUBLE,
    average_ticket DOUBLE,
    average_days_between_purchases DOUBLE,
    is_repeat_customer BOOLEAN,
    historical_ltv_demo DOUBLE,
    recency_days BIGINT,
    frequency BIGINT,
    monetary_value DOUBLE,
    r_score BIGINT,
    f_score BIGINT,
    m_score BIGINT,
    rfm_segment VARCHAR
);

CREATE TABLE IF NOT EXISTS gold_cohort_retention (
    cohort_month TIMESTAMP_NS,
    cohort_index INTEGER,
    active_customers BIGINT,
    cohort_revenue DOUBLE,
    cohort_orders BIGINT,
    cohort_size BIGINT,
    retention_rate DOUBLE,
    cumulative_returned_customers BIGINT,
    cumulative_return_rate DOUBLE,
    is_incomplete_month BOOLEAN
);

CREATE TABLE IF NOT EXISTS gold_abc_products (
    product_key BIGINT,
    product_id VARCHAR,
    revenue DOUBLE,
    revenue_share DOUBLE,
    cumulative_revenue_share DOUBLE,
    abc_class VARCHAR,
    abc_a_limit DOUBLE,
    abc_b_limit DOUBLE
);

CREATE TABLE IF NOT EXISTS gold_abc_categories (
    category_key BIGINT,
    category_id VARCHAR,
    category_name VARCHAR,
    revenue DOUBLE,
    revenue_share DOUBLE,
    cumulative_revenue_share DOUBLE,
    abc_class VARCHAR,
    abc_a_limit DOUBLE,
    abc_b_limit DOUBLE
);

CREATE TABLE IF NOT EXISTS gold_abc_customers (
    customer_key BIGINT,
    customer_id VARCHAR,
    revenue DOUBLE,
    revenue_share DOUBLE,
    cumulative_revenue_share DOUBLE,
    abc_class VARCHAR,
    abc_a_limit DOUBLE,
    abc_b_limit DOUBLE
);

CREATE TABLE IF NOT EXISTS gold_operational_funnel (
    year_month VARCHAR,
    category_key BIGINT,
    geography_key BIGINT,
    stage_count BIGINT,
    avg_hours_from_previous DOUBLE,
    stage_order BIGINT,
    stage_name VARCHAR,
    previous_stage_count BIGINT,
    step_conversion_rate DOUBLE,
    stage_loss_count BIGINT,
    category_name VARCHAR,
    state_name VARCHAR,
    region VARCHAR
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id VARCHAR,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    duration_seconds DOUBLE,
    status VARCHAR,
    rows_processed BIGINT,
    rows_rejected BIGINT,
    quality_rules BIGINT,
    quality_approval_rate DOUBLE
);

CREATE TABLE IF NOT EXISTS data_quality_results (
    rule_id VARCHAR,
    rule_name VARCHAR,
    description VARCHAR,
    table_name VARCHAR,
    column_name VARCHAR,
    severity VARCHAR,
    occurrence_count BIGINT,
    affected_pct DOUBLE,
    status VARCHAR,
    run_at TIMESTAMP WITH TIME ZONE,
    examples VARCHAR,
    run_id VARCHAR
);

CREATE TABLE IF NOT EXISTS quarantine (
    source_table VARCHAR,
    reason VARCHAR,
    record_key VARCHAR,
    raw_example VARCHAR
);

CREATE TABLE IF NOT EXISTS silver_transformations (
    table_name VARCHAR,
    transformation VARCHAR,
    affected_rows BIGINT
);

CREATE TABLE IF NOT EXISTS gold_pipeline_stages (
    run_id VARCHAR,
    stage_name VARCHAR,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    duration_seconds DOUBLE,
    status VARCHAR,
    rows_processed BIGINT
);

COMMIT;

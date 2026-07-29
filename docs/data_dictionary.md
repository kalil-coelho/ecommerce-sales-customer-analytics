# Dicionário de dados

## Convenções

- Os nomes abaixo correspondem ao schema efetivamente carregado em
  `database/ecommerce_analytics.duckdb` e aos CSVs de `outputs/powerbi/`.
- Chaves terminadas em `_key` são substitutas. O membro `0` representa
  **desconhecido** nas dimensões, exceto em `dim_date`; datas ausentes preservam
  a FK nula. Os membros desconhecidos permanecem visíveis para auditoria.
- Chaves `_id` são identificadores naturais inteiramente sintéticos.
- Valores monetários são `DOUBLE` em BRL sintético e não representam
  contabilidade real.
- Percentuais e taxas são armazenados como proporções entre `0` e `1`.
- Datas e horários sintéticos são normalizados antes da carga. O pipeline usa
  `America/Sao_Paulo` para a execução, mas os eventos históricos não devem ser
  interpretados como fatos reais.
- PKs e FKs são contratos lógicos validados pelo pipeline. A carga por DataFrame
  no DuckDB não depende de constraints físicas para preservar a portabilidade.

## Fontes Raw e Silver

| Tabela | Grão | Chave lógica | Observação |
|---|---|---|---|
| `customers` | uma linha por cliente recebido | `customer_id` | Raw inclui duplicidades controladas; Silver deduplica |
| `orders` | uma linha por pedido | `order_id` | contém marcos de criação, aprovação, envio e entrega |
| `order_items` | uma linha por item numerado do pedido | `order_id`, `order_item_id` | quantidade, preço, descontos, frete e custo |
| `products` | uma linha por produto | `product_id` | categoria e custo são sintéticos |
| `categories` | uma linha por categoria | `category_id` | rótulos são normalizados |
| `sellers` | uma linha por vendedor | `seller_id` | nomes e localidades são fictícios |
| `payments` | uma linha por transação de pagamento | `payment_id` | pode haver mais de um pagamento por pedido |
| `reviews` | uma linha por avaliação | `review_id` | notas Silver ficam entre 1 e 5 |
| `geography` | uma linha por referência geográfica | `state_code` | cidades são referências genéricas |
| `returns` | uma solicitação por item devolvido | `return_id` | status, motivo, quantidade e reembolso sintéticos |

Raw preserva os defeitos controlados. Silver tipa, normaliza, deduplica e
rejeita registros sem utilidade analítica. Uma linha pode receber mais de um
motivo de quarentena; por isso a contagem de eventos de rejeição pode superar a
contagem de chaves distintas.

## Dimensões

### `dim_geography`

Grão: uma referência geográfica canônica.

| Coluna | Tipo | Regra |
|---|---|---|
| `geography_key` | `BIGINT` | PK substituta; `0` = desconhecida |
| `geography_id` | `VARCHAR` | chave natural sintética |
| `city` | `VARCHAR` | cidade fictícia normalizada |
| `state` | `VARCHAR` | valor de estado recebido |
| `state_code` | `VARCHAR` | UF canônica ou `UNK` |
| `state_name` | `VARCHAR` | nome canônico do estado |
| `region` | `VARCHAR` | região brasileira analítica |
| `geo_cluster_code` | `VARCHAR` | agrupamento geográfico sintético |

### `dim_category`

Grão: uma categoria normalizada.

`category_key BIGINT` (PK, `0` desconhecida), `category_id VARCHAR`,
`category_name VARCHAR`, `department VARCHAR` e `is_active BOOLEAN`.

### `dim_customer`

Grão: um cliente sintético.

`customer_key BIGINT` (PK), `customer_id VARCHAR`, `customer_unique_id VARCHAR`,
`geography_id VARCHAR`, `customer_city VARCHAR`, `customer_state VARCHAR`,
`created_at TIMESTAMP_NS`, `acquisition_channel VARCHAR`,
`customer_status VARCHAR` e `geography_key BIGINT` (FK lógica).

### `dim_product`

Grão: um produto sintético.

`product_key BIGINT` (PK), `product_id VARCHAR`, `sku VARCHAR`,
`product_name VARCHAR`, `category_id VARCHAR`, `list_price DOUBLE`,
`unit_price DOUBLE`, `unit_cost DOUBLE`, `weight_g DOUBLE`,
`is_active BOOLEAN` e `category_key BIGINT` (FK lógica).

### `dim_seller`

Grão: um vendedor sintético.

`seller_key BIGINT` (PK), `seller_id VARCHAR`, `seller_name VARCHAR`,
`geography_id VARCHAR`, `seller_city VARCHAR`, `seller_state VARCHAR`,
`onboarding_date TIMESTAMP_NS`, `seller_status VARCHAR` e
`geography_key BIGINT` (FK lógica).

### `dim_date`

Grão: um dia do calendário.

`date_key BIGINT` (PK `AAAAMMDD`), `full_date TIMESTAMP_NS`, `year BIGINT`,
`quarter BIGINT`, `month BIGINT`, `month_name VARCHAR`, `year_month VARCHAR`,
`week_of_year BIGINT`, `day_of_month BIGINT`, `day_of_week BIGINT` e
`is_weekend BOOLEAN`.

### `dim_payment_type`

Grão: um tipo de pagamento canônico.

`payment_type_key BIGINT` (PK; `0` desconhecido) e `payment_type VARCHAR`.

### `dim_order_status`

Grão: um status de pedido canônico.

`order_status_key BIGINT` (PK; `0` desconhecido) e `order_status VARCHAR`.

### `dim_channel`

Grão: um canal de venda canônico.

`channel_key BIGINT` (PK; `0` desconhecido) e `sales_channel VARCHAR`.

## Fatos

### `fact_orders`

Grão: uma linha por pedido Silver aprovado para análise.

| Coluna | Tipo | Regra |
|---|---|---|
| `order_key` | `BIGINT` | PK substituta |
| `order_id` | `VARCHAR` | chave natural sintética |
| `customer_id` | `VARCHAR` | chave natural redundante para auditoria |
| `customer_key` | `BIGINT` | FK para `dim_customer` |
| `geography_key` | `BIGINT` | FK do destino |
| `order_status_key` | `BIGINT` | FK do status |
| `order_status` | `VARCHAR` | status canônico |
| `channel_key` | `BIGINT` | FK para `dim_channel` |
| `sales_channel` | `VARCHAR` | canal canônico do pedido |
| `order_date_key` | `BIGINT` | FK da compra |
| `approved_date_key` | `BIGINT` | FK da aprovação; pode ser nula |
| `shipped_date_key` | `BIGINT` | FK do envio; pode ser nula |
| `delivered_date_key` | `BIGINT` | FK da entrega; pode ser nula |
| `estimated_delivery_date_key` | `BIGINT` | FK do prazo; pode ser nula |
| `purchase_timestamp` | `TIMESTAMP_NS` | criação do pedido |
| `approved_at` | `TIMESTAMP_NS` | aprovação do pagamento |
| `shipped_at` | `TIMESTAMP_NS` | expedição |
| `delivered_at` | `TIMESTAMP_NS` | entrega |
| `estimated_delivery_date` | `TIMESTAMP_NS` | prazo prometido |
| `item_count` | `BIGINT` | quantidade de linhas de item |
| `total_quantity` | `BIGINT` | unidades vendidas |
| `freight_value` | `DOUBLE` | frete cobrado, fora da receita |
| `gross_revenue` | `DOUBLE` | soma bruta dos itens |
| `item_discount_value` | `DOUBLE` | descontos da linha de item |
| `coupon_discount` | `DOUBLE` | desconto de cupom do pedido |
| `net_revenue` | `DOUBLE` | bruto menos descontos de item e cupom |
| `cost_value` | `DOUBLE` | custo sintético dos itens |
| `margin_value` | `DOUBLE` | `net_revenue - cost_value` |
| `margin_pct` | `DOUBLE` | margem/receita; escala 0–1 |
| `return_count` | `BIGINT` | solicitações concluídas ligadas aos itens |
| `returned_quantity` | `DOUBLE` | unidades com devolução concluída |
| `refund_amount` | `DOUBLE` | reembolsos concluídos |
| `recognized_revenue` | `DOUBLE` | receita líquida menos reembolso |
| `recognized_cost_value` | `DOUBLE` | custo proporcional das unidades retidas |
| `recognized_margin_value` | `DOUBLE` | receita reconhecida menos custo reconhecido |
| `return_rate` | `DOUBLE` | unidades devolvidas / unidades do pedido |
| `has_return` | `BOOLEAN` | ao menos uma devolução concluída |
| `order_total_value` | `DOUBLE` | receita líquida mais frete |
| `delivery_days` | `DOUBLE` | dias entre compra e entrega |
| `delay_days` | `DOUBLE` | dias de atraso; zero quando no prazo |
| `is_delivered` | `BOOLEAN` | pedido possui entrega válida |
| `is_on_time` | `BOOLEAN` | entrega até o prazo |
| `is_late` | `BOOLEAN` | entrega depois do prazo |
| `is_canceled` | `BOOLEAN` | status cancelado |
| `order_sequence` | `BIGINT` | sequência de compra do cliente |
| `customer_order_type` | `VARCHAR` | `new` ou `recurring` |

### `fact_order_items`

Grão: uma linha de item dentro de um pedido.

| Coluna | Tipo | Regra |
|---|---|---|
| `order_item_key` | `BIGINT` | PK substituta |
| `order_id`, `order_item_id` | `VARCHAR` | chaves naturais |
| `order_key` | `BIGINT` | FK para `fact_orders` |
| `order_date_key` | `BIGINT` | FK da compra |
| `customer_key` | `BIGINT` | FK para cliente |
| `product_key`, `seller_key` | `BIGINT` | FKs para produto e vendedor |
| `product_id`, `seller_id` | `VARCHAR` | chaves naturais de auditoria |
| `quantity` | `BIGINT` | unidades positivas |
| `unit_price` | `DOUBLE` | preço unitário bruto |
| `freight_value` | `DOUBLE` | frete da linha |
| `item_gross_value` | `DOUBLE` | `quantity * unit_price` |
| `item_discount_value` | `DOUBLE` | desconto próprio da linha |
| `item_coupon_discount` | `DOUBLE` | parcela do cupom do pedido rateada proporcionalmente |
| `item_net_value` | `DOUBLE` | bruto menos descontos da linha e cupom rateado |
| `item_cost_value` | `DOUBLE` | custo sintético da linha |
| `item_margin_value` | `DOUBLE` | `item_net_value - item_cost_value` |
| `return_count` | `BIGINT` | devoluções concluídas do item |
| `returned_quantity` | `DOUBLE` | unidades devolvidas concluídas |
| `refund_amount` | `DOUBLE` | valor reembolsado concluído |
| `recognized_revenue` | `DOUBLE` | `item_net_value - refund_amount` |
| `recognized_cost_value` | `DOUBLE` | custo das unidades retidas |
| `recognized_margin_value` | `DOUBLE` | margem após devoluções concluídas |
| `has_return` | `BOOLEAN` | item com devolução concluída |
| `is_canceled` | `BOOLEAN` | status herdado do pedido |

O rateio de cupom é determinístico e proporcional ao valor líquido anterior ao
cupom; quando o denominador é zero, usa divisão uniforme. Para pedidos não
cancelados, `SUM(item_net_value)` reconcilia com
`SUM(fact_orders.net_revenue)` dentro da tolerância numérica de ponto flutuante.

### `fact_payments`

Grão: uma transação de pagamento.

`payment_key BIGINT` (PK), `payment_id VARCHAR`, `order_id VARCHAR`,
`order_key BIGINT`, `customer_key BIGINT`, `order_date_key BIGINT`,
`payment_type_key BIGINT`, `payment_type VARCHAR`, `installments BIGINT` e
`payment_value DOUBLE`.

### `fact_reviews`

Grão: uma avaliação válida.

`review_key BIGINT` (PK), `review_id VARCHAR`, `order_id VARCHAR`,
`order_key BIGINT`, `customer_key BIGINT`, `order_date_key BIGINT`,
`review_date_key BIGINT`, `review_created_at TIMESTAMP_NS`,
`review_score DOUBLE`, `is_negative_review BOOLEAN` e `is_late BOOLEAN`.

### `vw_customer_experience_reviews`

View canônica da página Experiência do cliente, com uma linha por `review_id`
cujo `review_score` está preenchido. Categoria e vendedor principais são
selecionados pelo maior valor líquido do pedido; o pagamento principal usa o
maior valor pago. A view inclui as dimensões necessárias aos filtros globais e
impede multiplicação por itens, categorias ou vendedores.

### `fact_returns`

Grão: uma solicitação válida de devolução para um item de pedido.

`return_key BIGINT` (PK), `return_id VARCHAR`, `order_key BIGINT`,
`order_item_key BIGINT`, `customer_key BIGINT`, `product_key BIGINT`,
`seller_key BIGINT`, `order_date_key BIGINT`, `return_date_key BIGINT`,
`return_date TIMESTAMP_NS`, `return_reason VARCHAR`, `return_status VARCHAR`,
`return_quantity BIGINT`, `refund_amount DOUBLE`,
`recognized_refund_amount DOUBLE` e `is_completed_return BOOLEAN`.

`recognized_refund_amount` é igual ao reembolso somente quando o status é
`completed`; pedidos pendentes e rejeitados permanecem visíveis sem reduzir a
receita reconhecida.

### `fact_pipeline_runs`

Grão: uma execução completa do pipeline.

`pipeline_run_key BIGINT` (PK), `run_id VARCHAR`, `started_at TIMESTAMPTZ`,
`finished_at TIMESTAMPTZ`, `duration_seconds DOUBLE`, `status VARCHAR`,
`rows_processed BIGINT`, `rows_rejected BIGINT`, `quality_rules BIGINT` e
`quality_approval_rate DOUBLE` (0–1). O detalhe por etapa está em
`gold_pipeline_stages`.

### `fact_data_quality`

Grão: uma regra executada em uma tabela/coluna e um `run_id`.

`data_quality_key BIGINT` (PK), `rule_id VARCHAR`, `rule_name VARCHAR`,
`description VARCHAR`, `table_name VARCHAR`, `column_name VARCHAR`,
`severity VARCHAR`, `occurrence_count BIGINT`, `affected_pct DOUBLE` (0–1),
`status VARCHAR`, `run_at TIMESTAMPTZ`, `examples VARCHAR` em JSON limitado e
`run_id VARCHAR`.

### `fact_data_quality_occurrences`

Grão: uma violação de uma regra em um registro físico e uma execução.

`occurrence_id VARCHAR` identifica a ocorrência de forma única; `run_id VARCHAR`
liga a execução; `rule_code`, `rule_name` e `severity` descrevem a regra;
`entity`, `record_id` e `source_row_index` identificam o registro físico;
`column_name`, `observed_value` e `message` descrevem a violação;
`action_taken` e `quarantined_flag` registram o tratamento; `detected_at`
preserva o instante. `record_id` combina a chave de negócio com fingerprint do
conteúdo para distinguir linhas físicas duplicadas.

### Views de qualidade

- `vw_data_quality_occurrences`: detalhe canônico, uma linha por ocorrência.
- `vw_data_quality_run_summary`: uma linha por execução, reconciliando regras,
  aprovação, ocorrências, registros físicos, múltiplas violações e quarentena.

## Agregados Gold

| Tabela | Grão | Campos principais |
|---|---|---|
| `gold_sales_snapshot` | fotografia da execução | receita, custo, margem, pedidos, clientes e taxas 0–1 |
| `gold_monthly_kpis` | `year_month` | KPIs mensais, crescimento e acumulado |
| `gold_customer_summary` | cliente | compras, receita, margem, intervalo, LTV histórico e RFM |
| `gold_rfm` | cliente na `reference_date` | recência, frequência, monetário, scores e segmento |
| `gold_cohort_retention` | cohort × `cohort_index` | ativos, pedidos, receita e retenção |
| `gold_abc_products` | produto | receita, participação acumulada, classe e limites |
| `gold_abc_categories` | categoria | receita, participação acumulada, classe e limites |
| `gold_abc_customers` | cliente | receita, participação acumulada, classe e limites |
| `gold_operational_funnel` | mês × categoria × geografia × etapa | alcance, conversão, perda e horas desde a etapa anterior |
| `gold_pipeline_stages` | etapa da última execução | `run_id`, início, fim, duração, status e `rows_processed` |

### Campos específicos

- `gold_rfm`: `customer_key`, `customer_id`, `last_purchase`, `frequency`,
  `monetary_value`, `average_ticket`, `recency_days`, `r_score`, `f_score`,
  `m_score`, `rfm_score`, `rfm_segment`, `customer_state`, `customer_city`,
  `geography_key`, `reference_date`.
- `gold_cohort_retention`: `cohort_month`, `cohort_index`,
  `active_customers`, `cohort_revenue`, `cohort_orders`, `cohort_size`,
  `retention_rate`, `cumulative_returned_customers`,
  `cumulative_return_rate`, `is_incomplete_month`.
- `gold_operational_funnel`: `year_month`, `category_key`, `geography_key`,
  `stage_count`, `avg_hours_from_previous`, `stage_order`, `stage_name`,
  `previous_stage_count`, `step_conversion_rate`, `stage_loss_count`,
  `category_name`, `state_name`, `region`.

## Controle e exportações

- `pipeline_runs` e `data_quality_results` preservam o histórico completo.
- `quarantine` contém `source_table`, `reason`, `record_key` e `raw_example`.
- `silver_transformations` registra transformações por tabela.
- `outputs/reports/data_quality_results.csv` e as abas `Resumo` e `Regras` do
  XLSX representam somente a fotografia da execução mais recente.
- A aba `Quarentena` representa a mesma fotografia.
- Para histórico, use `fact_data_quality` ou seu CSV de Power BI e filtre
  explicitamente por `run_id`.

O DDL canônico está em [`../sql/schema.sql`](../sql/schema.sql), e as views
estão em [`../sql/views.sql`](../sql/views.sql).

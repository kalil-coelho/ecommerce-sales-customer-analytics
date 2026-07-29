# Modelo de dados

## Princípios

O modelo separa eventos com grãos diferentes para impedir dupla contagem:

- pedido em `fact_orders`;
- item em `fact_order_items`;
- transação em `fact_payments`;
- avaliação em `fact_reviews`;
- solicitação de devolução em `fact_returns`;
- execução em `fact_pipeline_runs`;
- regra por execução em `fact_data_quality`.

As chaves substitutas são determinísticas dentro da fotografia. O valor `0`
identifica o membro desconhecido das dimensões, exceto em `dim_date`; datas
ausentes preservam FKs nulas. Outras FKs não resolvidas usam o membro
desconhecido quando ainda existe utilidade analítica; registros críticos sem
utilidade são enviados à quarentena.

## Diagrama estrela

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_ORDERS : customer_key
    DIM_GEOGRAPHY ||--o{ DIM_CUSTOMER : geography_key
    DIM_GEOGRAPHY ||--o{ DIM_SELLER : geography_key
    DIM_GEOGRAPHY ||--o{ FACT_ORDERS : geography_key
    DIM_ORDER_STATUS ||--o{ FACT_ORDERS : order_status_key
    DIM_CHANNEL ||--o{ FACT_ORDERS : channel_key
    DIM_DATE ||--o{ FACT_ORDERS : date_keys

    FACT_ORDERS ||--|{ FACT_ORDER_ITEMS : order_key
    DIM_PRODUCT ||--o{ FACT_ORDER_ITEMS : product_key
    DIM_CATEGORY ||--o{ DIM_PRODUCT : category_key
    DIM_SELLER ||--o{ FACT_ORDER_ITEMS : seller_key

    FACT_ORDERS ||--o{ FACT_PAYMENTS : order_key
    DIM_PAYMENT_TYPE ||--o{ FACT_PAYMENTS : payment_type_key
    FACT_ORDERS ||--o| FACT_REVIEWS : order_key
    FACT_ORDERS ||--o{ FACT_RETURNS : order_key
    FACT_ORDER_ITEMS ||--o{ FACT_RETURNS : order_item_key

    FACT_PIPELINE_RUNS ||--o{ FACT_DATA_QUALITY : run_id

    DIM_CUSTOMER {
        bigint customer_key PK
        varchar customer_id
        bigint geography_key FK
    }
    DIM_PRODUCT {
        bigint product_key PK
        varchar product_id
        bigint category_key FK
    }
    DIM_CATEGORY {
        bigint category_key PK
        varchar category_name
    }
    DIM_SELLER {
        bigint seller_key PK
        varchar seller_id
        bigint geography_key FK
    }
    DIM_DATE {
        bigint date_key PK
        timestamp full_date
        varchar year_month
    }
    DIM_GEOGRAPHY {
        bigint geography_key PK
        varchar state_code
        varchar region
    }
    DIM_PAYMENT_TYPE {
        bigint payment_type_key PK
        varchar payment_type
    }
    DIM_ORDER_STATUS {
        bigint order_status_key PK
        varchar order_status
    }
    DIM_CHANNEL {
        bigint channel_key PK
        varchar sales_channel
    }
    FACT_ORDERS {
        bigint order_key PK
        bigint customer_key FK
        bigint geography_key FK
        bigint order_status_key FK
        bigint order_date_key FK
        double net_revenue
        boolean is_canceled
    }
    FACT_ORDER_ITEMS {
        bigint order_item_key PK
        bigint order_key FK
        bigint product_key FK
        bigint seller_key FK
        double item_coupon_discount
        double item_net_value
    }
    FACT_PAYMENTS {
        bigint payment_key PK
        bigint order_key FK
        bigint payment_type_key FK
        double payment_value
    }
    FACT_REVIEWS {
        bigint review_key PK
        bigint order_key FK
        double review_score
    }
    FACT_PIPELINE_RUNS {
        bigint pipeline_run_key PK
        varchar run_id
        double quality_approval_rate
    }
    FACT_DATA_QUALITY {
        bigint data_quality_key PK
        varchar run_id FK
        varchar rule_id
        bigint occurrence_count
    }
```

## Grãos, chaves e cardinalidade

| Tabela | Grão | PK lógica | Relacionamentos principais |
|---|---|---|---|
| `dim_customer` | cliente | `customer_key` | N:1 com geografia; 1:N com pedidos |
| `dim_product` | produto | `product_key` | N:1 com categoria; 1:N com itens |
| `dim_category` | categoria | `category_key` | 1:N com produtos |
| `dim_seller` | vendedor | `seller_key` | N:1 com geografia; 1:N com itens |
| `dim_date` | dia | `date_key` | 1:N para cada marco temporal |
| `dim_geography` | localidade canônica | `geography_key` | 1:N com clientes, vendedores e pedidos |
| `dim_payment_type` | tipo de pagamento | `payment_type_key` | 1:N com pagamentos |
| `dim_order_status` | status | `order_status_key` | 1:N com pedidos |
| `dim_channel` | canal de venda | `channel_key` | 1:N com pedidos |
| `fact_orders` | pedido | `order_key` | N:1 com dimensões; 1:N com itens/pagamentos |
| `fact_order_items` | linha de item | `order_item_key` | N:1 com pedido, produto e vendedor |
| `fact_payments` | transação | `payment_key` | N:1 com pedido e tipo de pagamento |
| `fact_reviews` | avaliação | `review_key` | N:1 com pedido |
| `fact_returns` | solicitação de devolução | `return_key` | N:1 com pedido e item |
| `fact_pipeline_runs` | execução completa | `pipeline_run_key` | 1:N lógico com regras por `run_id` |
| `fact_data_quality` | regra × execução | `data_quality_key` | N:1 lógico com execução |

`gold_pipeline_stages`, e não `fact_pipeline_runs`, possui uma linha por etapa.

## Datas

`fact_orders.order_date_key` é a relação ativa recomendada para análise de
vendas. `approved_date_key`, `shipped_date_key`, `delivered_date_key` e
`estimated_delivery_date_key` são relações alternativas para análises
operacionais. `fact_order_items`, `fact_payments` e `fact_reviews` também
preservam chaves de data adequadas ao próprio evento;
`fact_returns.return_date_key` representa a data da devolução.

## Receita e rateio de cupom

No pedido:

```text
net_revenue =
    gross_revenue
    - item_discount_value
    - coupon_discount
```

Nos itens, `item_coupon_discount` rateia o cupom proporcionalmente ao valor
líquido anterior ao cupom. Se o denominador do pedido for zero, o rateio é
uniforme:

```text
item_net_value =
    item_gross_value
    - item_discount_value
    - item_coupon_discount
```

Para pedidos não cancelados, dentro da tolerância de ponto flutuante:

```text
SUM(fact_order_items.item_net_value)
= SUM(fact_orders.net_revenue)
```

Para pedidos não cancelados, o reembolso concluído e a receita reconhecida
também reconciliam nos grãos de pedido, item e devolução:

```text
SUM(fact_returns.recognized_refund_amount)
= SUM(fact_order_items.refund_amount)
= SUM(fact_orders.refund_amount)

SUM(fact_order_items.recognized_revenue)
= SUM(fact_orders.recognized_revenue)
```

Essa reconciliação permite usar a receita do fato de itens em cortes de produto,
categoria e vendedor sem inflar o total executivo.

## Prevenção de dupla contagem

1. KPIs por pedido usam `fact_orders`.
2. Produto, categoria e vendedor usam `fact_order_items`.
3. Meio de pagamento usa `fact_payments`; `payment_value` não é receita
   adicional.
4. Avaliações são agregadas por `order_key` antes de joins com itens.
5. Pedidos multitem não devem multiplicar receita, frete ou avaliações.
6. Views que associam uma categoria ou vendedor principal ao pedido escolhem o
   item de maior `item_net_value`, com desempate por `order_item_key`.
7. Cancelados permanecem no modelo para funil e cancelamento, mas suas medidas
   comerciais são excluídas das métricas de vendas.
8. Reembolsos entram nas métricas financeiras apenas quando a devolução está
   `completed`; solicitações pendentes ou rejeitadas continuam auditáveis.

## Medidas

| Medida | Fato | Aditividade |
|---|---|---|
| `gross_revenue`, `net_revenue`, `cost_value`, `margin_value` | pedidos | aditivas no grão de pedido |
| `item_gross_value`, `item_net_value`, `item_cost_value`, `item_margin_value` | itens | aditivas no grão de item |
| `freight_value` | pedidos ou itens | aditiva somente dentro do fato escolhido |
| `payment_value` | pagamentos | aditiva por transação; não somar com receita |
| `occurrence_count` | qualidade | aditiva por regra e execução |
| `margin_pct`, taxas, tickets, médias e scores | Gold/views | não aditivos; recalcular numerador/denominador |

Taxas são persistidas na escala 0–1 e apenas formatadas como percentual na
apresentação.

## Tabelas Gold

| Tabela | Grão | Uso |
|---|---|---|
| `gold_sales_snapshot` | uma fotografia | KPIs executivos |
| `gold_monthly_kpis` | mês | tendência e comparações |
| `gold_customer_summary` | cliente | recompra e LTV histórico |
| `gold_rfm` | cliente | segmentação |
| `gold_cohort_retention` | cohort × idade mensal | retenção e receita |
| `gold_abc_products` | produto | concentração de receita |
| `gold_abc_categories` | categoria | concentração de receita |
| `gold_abc_customers` | cliente | concentração de receita |
| `gold_operational_funnel` | mês × categoria × geografia × etapa | conversão, perda e tempo |
| `gold_pipeline_stages` | etapa | observabilidade da última execução |

## Integridade

- PKs naturais são verificadas antes da criação das substitutas.
- FKs órfãs e chaves inválidas geram regras identificáveis.
- Registros críticos sem utilidade são rejeitados.
- O membro desconhecido mantém a visibilidade de referências resolvíveis apenas
  parcialmente.
- `fact_data_quality`, `pipeline_runs` e `data_quality_results` preservam
  histórico por `run_id`.

Os campos completos estão em
[`data_dictionary.md`](data_dictionary.md), e o DDL está em
[`../sql/schema.sql`](../sql/schema.sql).

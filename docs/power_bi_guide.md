# Guia de Power BI

## Escopo

O projeto não distribui `.pbix`. O pipeline exporta CSVs sintéticos em
`outputs/powerbi/`, suficientes para montar um modelo local sem banco externo.
Execute o pipeline antes de atualizar o Power BI.

## Arquivos exportados

### Dimensões

`dim_customer`, `dim_product`, `dim_category`, `dim_seller`, `dim_date`,
`dim_geography`, `dim_payment_type`, `dim_order_status`, `dim_channel`.

### Fatos

`fact_orders`, `fact_order_items`, `fact_payments`, `fact_reviews`, `fact_returns`,
`fact_pipeline_runs`, `fact_data_quality`.

### Gold

`gold_sales_snapshot`, `gold_monthly_kpis`, `gold_customer_summary`, `gold_rfm`,
`gold_cohort_retention`, `gold_abc_products`, `gold_abc_categories`,
`gold_abc_customers`, `gold_operational_funnel`, `gold_pipeline_stages`.

`fact_pipeline_runs` e `fact_data_quality` preservam histórico; use `run_id` para
selecionar uma execução. Demais tabelas representam a fotografia materializada
na última carga.

## Importação

1. execute `python -m ecommerce_analytics.cli run-all`;
2. no Power BI Desktop, use **Obter dados → Pasta** ou importe os CSVs;
3. aponte para `outputs/powerbi/`;
4. preserve os nomes lógicos;
5. confirme UTF-8 e separador vírgula;
6. defina tipos antes de carregar;
7. desative relacionamentos automáticos;
8. carregue somente os agregados Gold usados pelo relatório.

## Tipos e formatação

| Campo | Tipo recomendado |
|---|---|
| chaves `_key` | número inteiro |
| IDs, status, segmentos e `year_month` | texto |
| `dim_date[full_date]` | data |
| `purchase_timestamp`, `*_at`, `reference_date`, `cohort_month` | data/hora ou data conforme uso |
| valores monetários | decimal |
| taxas, shares e `*_pct` | decimal formatado como percentual |
| `is_*` | verdadeiro/falso |

Taxas Gold são armazenadas entre **0 e 1**. Um valor `0,5739` deve ser formatado
como `57,39%`, nunca multiplicado novamente por 100.

## Modelo

```mermaid
flowchart LR
    DDate["dim_date"] --> FO["fact_orders"]
    DC["dim_customer"] --> FO
    DG --> FO
    DOS["dim_order_status"] --> FO
    FO --> FI["fact_order_items"]
    DP["dim_product"] --> FI
    DCA["dim_category"] --> DP
    DS["dim_seller"] --> FI
    FO --> FP["fact_payments"]
    DPT["dim_payment_type"] --> FP
    FO --> FR["fact_reviews"]
```

### Relacionamentos recomendados

| Lado 1 | Lado N | Cardinalidade | Direção |
|---|---|---|---|
| `dim_customer[customer_key]` | `fact_orders[customer_key]` | 1:N | simples |
| `dim_geography[geography_key]` | `fact_orders[geography_key]` | 1:N | simples |
| `dim_order_status[order_status_key]` | `fact_orders[order_status_key]` | 1:N | simples |
| `dim_channel[channel_key]` | `fact_orders[channel_key]` | 1:N | simples |
| `dim_date[date_key]` | `fact_orders[order_date_key]` | 1:N ativa | simples |
| `dim_date[date_key]` | demais date keys de pedido | 1:N inativa | simples |
| `fact_orders[order_key]` | `fact_order_items[order_key]` | 1:N | simples |
| `dim_product[product_key]` | `fact_order_items[product_key]` | 1:N | simples |
| `dim_category[category_key]` | `dim_product[category_key]` | 1:N | simples |
| `dim_seller[seller_key]` | `fact_order_items[seller_key]` | 1:N | simples |
| `fact_orders[order_key]` | `fact_payments[order_key]` | 1:N | simples |
| `dim_payment_type[payment_type_key]` | `fact_payments[payment_type_key]` | 1:N | simples |
| `fact_orders[order_key]` | `fact_reviews[order_key]` | 1:N | simples |
| `fact_orders[order_key]` | `fact_returns[order_key]` | 1:N | simples |
| `fact_order_items[order_item_key]` | `fact_returns[order_item_key]` | 1:N | simples |

Marque `dim_date[full_date]` como tabela de datas. Use `USERELATIONSHIP` para
aprovação, envio ou entrega. Evite filtro bidirecional, pois cria caminhos
ambíguos.

Não ative simultaneamente geografia → cliente → pedido e geografia → pedido:
isso cria dois caminhos. O relacionamento ativo recomendado usa a geografia do
destino em `fact_orders`. Para geografia de vendedor, use os atributos
`seller_city`/`seller_state` ou uma dimensão de geografia duplicada por papel.

Tabelas Gold podem ficar desconectadas em páginas próprias. Não relacione Gold
ao modelo estrela se isso multiplicar grãos.

## Receita por pedido e item

`fact_orders[recognized_revenue]` é a receita executiva após devoluções.
`fact_order_items[item_net_value]` já inclui
`item_coupon_discount`, o cupom rateado.

No total de pedidos não cancelados:

```text
SUM(fact_orders[net_revenue])
= SUM(fact_order_items[item_net_value])

SUM(fact_orders[recognized_revenue])
= SUM(fact_order_items[recognized_revenue])
= SUM(fact_orders[net_revenue]) - SUM(fact_returns[recognized_refund_amount])
```

Use pedidos para mês/cliente/região e itens para produto/categoria/vendedor.
Nunca some os dois fatos.

## Medidas

Use as medidas validadas em [`dax_measures.md`](dax_measures.md). Elas
referenciam os nomes reais:

- `fact_orders[is_canceled]`;
- `fact_orders[cost_value]`, `margin_value`, `recognized_revenue`,
  `recognized_margin_value`, `refund_amount`, `freight_value`;
- `fact_order_items[item_coupon_discount]`, `item_net_value`,
  `recognized_revenue`, `refund_amount`;
- `fact_data_quality[occurrence_count]`, `data_quality_key`;
- `fact_pipeline_runs[duration_seconds]`.

Crie uma tabela `_Measures` e organize pastas:

- Vendas;
- Clientes;
- Produtos;
- Operações;
- Experiência;
- Qualidade e pipeline.

## Páginas sugeridas

1. **Resumo:** receita, pedidos, ticket, margem, clientes e alertas.
2. **Vendas:** tendência, região, pagamento e parcelamento.
3. **Clientes:** novos, recorrentes, recompra e RFM.
4. **Cohorts:** matriz, tamanho, retenção e retorno acumulado.
5. **Produtos:** ranking, ABC, margem e baixa saída.
6. **Regiões e canais:** receita reconhecida, pedidos, devolução e margem por canal.
7. **Operações:** prazo, atraso, cancelamento, devolução, vendedor e funil.
8. **Experiência:** nota, negativas e atraso versus avaliação.
8. **Qualidade:** regras, severidade, ocorrências e quarentena.
9. **Pipeline:** run, duração, volume e histórico.

## Filtros

- período por `dim_date[full_date]`;
- estado/região por `dim_geography`;
- categoria por `dim_category`;
- vendedor por `dim_seller`;
- status por `dim_order_status`;
- pagamento por `dim_payment_type`;
- RFM por `gold_rfm[rfm_segment]`;
- execução por `run_id`.

RFM e cohort são fotografias históricas; não prometa que responderão a todo
filtro do modelo estrela se permanecerem desconectados.

## Cohorts

Em `gold_cohort_retention`:

- linhas: `cohort_month`;
- colunas: `cohort_index`;
- valor: `retention_rate`;
- tooltip: `cohort_size`, `active_customers`, `cohort_revenue`;
- sinalização: `is_incomplete_month`.

`retention_rate` e `cumulative_return_rate` estão entre 0 e 1.
`activity_month` não é persistido; pode ser reconstruído somando
`cohort_index` ao `cohort_month`.

## ABC

As tabelas `gold_abc_*` fornecem `revenue`, `revenue_share`,
`cumulative_revenue_share`, `abc_class`, `abc_a_limit` e `abc_b_limit`.

Os limites padrão são 0,80 e 0,95. Formate os shares como percentual e mantenha
os limites visíveis na metodologia. Eles são uma convenção, não regra universal.

## Qualidade e histórico

`fact_data_quality` contém múltiplos runs. Para cartões executivos, filtre o
último `run_id` obtido de `fact_pipeline_runs`. Sem esse filtro, regras e
ocorrências serão acumuladas entre execuções.

O XLSX e `data_quality_results.csv` são fotografias coerentes da última
execução. Para análise histórica no Power BI, use `fact_data_quality.csv` e
filtre explicitamente `run_id`.

## Checklist

- receita de pedidos reconcilia com receita de itens;
- cupom do pedido reconcilia com `item_coupon_discount`;
- taxa no prazo + taxa de atraso = 100% entre entregues;
- taxas Gold são formatadas a partir de 0–1;
- qualidade está filtrada por `run_id`;
- relações não criam caminhos ambíguos;
- cartões mostram denominadores;
- dados são identificados como sintéticos.

## Limitações

- CSVs não preservam relações ou formatação; o `.pbix` é montado pelo usuário.
- O modelo é demonstrativo e local, sem atualização agendada.
- Custos, margem, cidades e avaliações são sintéticos.
- Não há estoque, imposto, CAC, chargeback ou logística reversa.

# Medidas DAX sugeridas

## Premissas

As medidas abaixo usam exatamente os nomes dos CSVs de `outputs/powerbi/`.

- Relacione dimensões e fatos pelas colunas `_key`.
- Use `fact_orders[order_date_key]` como relação ativa com
  `dim_date[date_key]`.
- Marque `dim_date[full_date]` como tabela de datas.
- Formate razões como percentual; no modelo elas permanecem entre 0 e 1.
- Custos e resultados são sintéticos.
- Filtre `run_id` em qualidade quando não usar as medidas de última execução.

## Vendas

```DAX
Receita Bruta :=
CALCULATE(
    SUM(fact_orders[gross_revenue]),
    fact_orders[is_canceled] = FALSE()
)

Receita Líquida :=
CALCULATE(
    SUM(fact_orders[net_revenue]),
    fact_orders[is_canceled] = FALSE()
)

Reembolsos Concluídos :=
CALCULATE(
    SUM(fact_orders[refund_amount]),
    fact_orders[is_canceled] = FALSE()
)

Receita Reconhecida :=
CALCULATE(
    SUM(fact_orders[recognized_revenue]),
    fact_orders[is_canceled] = FALSE()
)

Custo Demonstrativo :=
CALCULATE(
    SUM(fact_orders[cost_value]),
    fact_orders[is_canceled] = FALSE()
)

Margem Demonstrativa :=
CALCULATE(
    SUM(fact_orders[margin_value]),
    fact_orders[is_canceled] = FALSE()
)

Margem % :=
DIVIDE([Margem Demonstrativa], [Receita Líquida])

Margem Reconhecida :=
CALCULATE(
    SUM(fact_orders[recognized_margin_value]),
    fact_orders[is_canceled] = FALSE()
)

Margem Reconhecida % :=
DIVIDE([Margem Reconhecida], [Receita Reconhecida])

Taxa de Devolução :=
DIVIDE(
    CALCULATE(
        DISTINCTCOUNT(fact_orders[order_key]),
        fact_orders[is_canceled] = FALSE(),
        fact_orders[has_return] = TRUE()
    ),
    [Pedidos Válidos]
)

Pedidos Válidos :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[order_key]),
    fact_orders[is_canceled] = FALSE()
)

Unidades Vendidas :=
CALCULATE(
    SUM(fact_orders[total_quantity]),
    fact_orders[is_canceled] = FALSE()
)

Ticket Médio :=
DIVIDE([Receita Líquida], [Pedidos Válidos])

Valor Médio por Unidade :=
DIVIDE([Receita Líquida], [Unidades Vendidas])
```

```DAX
Receita Mês Anterior :=
CALCULATE(
    [Receita Líquida],
    DATEADD(dim_date[full_date], -1, MONTH)
)

Crescimento Mensal % :=
DIVIDE(
    [Receita Líquida] - [Receita Mês Anterior],
    [Receita Mês Anterior]
)

Receita Acumulada :=
CALCULATE(
    [Receita Líquida],
    FILTER(
        ALLSELECTED(dim_date[full_date]),
        dim_date[full_date] <= MAX(dim_date[full_date])
    )
)
```

## Clientes

```DAX
Clientes Únicos :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[customer_key]),
    fact_orders[is_canceled] = FALSE()
)

Clientes Novos :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[customer_key]),
    fact_orders[is_canceled] = FALSE(),
    fact_orders[customer_order_type] = "new"
)

Clientes com Pedido Recorrente :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[customer_key]),
    fact_orders[is_canceled] = FALSE(),
    fact_orders[customer_order_type] = "recurring"
)

Clientes com Recompra :=
COUNTROWS(
    FILTER(
        VALUES(dim_customer[customer_key]),
        CALCULATE(
            DISTINCTCOUNT(fact_orders[order_key]),
            fact_orders[is_canceled] = FALSE()
        ) >= 2
    )
)

Taxa de Recompra :=
DIVIDE([Clientes com Recompra], [Clientes Únicos])

Frequência Média :=
DIVIDE([Pedidos Válidos], [Clientes Únicos])

Receita por Cliente :=
DIVIDE([Receita Líquida], [Clientes Únicos])
```

Se `gold_rfm` for importada como tabela desconectada:

```DAX
Clientes RFM :=
COUNTROWS(gold_rfm)

Receita Histórica RFM :=
SUM(gold_rfm[monetary_value])

Recência Média RFM :=
AVERAGE(gold_rfm[recency_days])

Frequência Média RFM :=
AVERAGE(gold_rfm[frequency])
```

Use `gold_rfm[rfm_segment]` como filtro ou eixo. Os IDs são fictícios.

## Produtos, categorias e vendedores

```DAX
Receita Líquida Itens :=
CALCULATE(
    SUM(fact_order_items[item_net_value]),
    fact_order_items[is_canceled] = FALSE()
)

Receita Reconhecida Itens :=
CALCULATE(
    SUM(fact_order_items[recognized_revenue]),
    fact_order_items[is_canceled] = FALSE()
)

Reembolsos Itens :=
CALCULATE(
    SUM(fact_order_items[refund_amount]),
    fact_order_items[is_canceled] = FALSE()
)

Cupom Rateado Itens :=
CALCULATE(
    SUM(fact_order_items[item_coupon_discount]),
    fact_order_items[is_canceled] = FALSE()
)

Custo Itens :=
CALCULATE(
    SUM(fact_order_items[item_cost_value]),
    fact_order_items[is_canceled] = FALSE()
)

Margem Itens :=
CALCULATE(
    SUM(fact_order_items[item_margin_value]),
    fact_order_items[is_canceled] = FALSE()
)

Margem Itens % :=
DIVIDE([Margem Itens], [Receita Líquida Itens])

Quantidade Vendida :=
CALCULATE(
    SUM(fact_order_items[quantity]),
    fact_order_items[is_canceled] = FALSE()
)
```

No total geral, `[Receita Líquida Itens]` deve reconciliar com
`[Receita Líquida]`. O rateio de cupom já está em `item_coupon_discount`.
`[Receita Reconhecida Itens]` também deve reconciliar com
`[Receita Reconhecida]`; reembolsos devem reconciliar com
`SUM(fact_returns[recognized_refund_amount])`.

```DAX
Rank Produto Receita :=
RANKX(
    ALLSELECTED(dim_product[product_key]),
    [Receita Líquida Itens],
    ,
    DESC,
    DENSE
)

Receita Acumulada Produto :=
VAR CurrentRank = [Rank Produto Receita]
RETURN
SUMX(
    TOPN(
        CurrentRank,
        ALLSELECTED(dim_product[product_key]),
        [Receita Líquida Itens], DESC,
        dim_product[product_key], ASC
    ),
    [Receita Líquida Itens]
)

Participação Acumulada Produto % :=
DIVIDE(
    [Receita Acumulada Produto],
    CALCULATE(
        [Receita Líquida Itens],
        ALLSELECTED(dim_product[product_key])
    )
)
```

Para a classificação oficial, prefira `gold_abc_products[abc_class]`, pois os
limites 80%/95% e o desempate já foram materializados pelo pipeline.

## Cohorts

`gold_cohort_retention` pode ficar desconectada. Use `cohort_month` em linhas e
`cohort_index` em colunas:

```DAX
Clientes Ativos Cohort :=
SUM(gold_cohort_retention[active_customers])

Tamanho Cohort :=
MAX(gold_cohort_retention[cohort_size])

Retenção Cohort % :=
MAX(gold_cohort_retention[retention_rate])

Retorno Acumulado Cohort % :=
MAX(gold_cohort_retention[cumulative_return_rate])

Receita Cohort :=
SUM(gold_cohort_retention[cohort_revenue])

Mês Cohort Incompleto :=
SELECTEDVALUE(gold_cohort_retention[is_incomplete_month], FALSE())
```

As duas taxas já estão entre 0 e 1.

## Operações

```DAX
Pedidos Criados :=
DISTINCTCOUNT(fact_orders[order_key])

Pedidos Entregues :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[order_key]),
    fact_orders[is_delivered] = TRUE()
)

Pedidos no Prazo :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[order_key]),
    fact_orders[is_delivered] = TRUE(),
    fact_orders[is_on_time] = TRUE()
)

Taxa no Prazo :=
DIVIDE([Pedidos no Prazo], [Pedidos Entregues])

Pedidos Atrasados :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[order_key]),
    fact_orders[is_delivered] = TRUE(),
    fact_orders[is_late] = TRUE()
)

Taxa de Atraso :=
DIVIDE([Pedidos Atrasados], [Pedidos Entregues])

Pedidos Cancelados :=
CALCULATE(
    DISTINCTCOUNT(fact_orders[order_key]),
    fact_orders[is_canceled] = TRUE()
)

Taxa de Cancelamento :=
DIVIDE([Pedidos Cancelados], [Pedidos Criados])

Prazo Médio de Entrega :=
CALCULATE(
    AVERAGE(fact_orders[delivery_days]),
    fact_orders[is_delivered] = TRUE()
)

Atraso Médio entre Atrasados :=
CALCULATE(
    AVERAGE(fact_orders[delay_days]),
    fact_orders[is_late] = TRUE()
)

Frete Médio Pedidos Criados :=
AVERAGE(fact_orders[freight_value])

Frete sobre Receita % :=
DIVIDE(
    CALCULATE(
        SUM(fact_orders[freight_value]),
        fact_orders[is_canceled] = FALSE()
    ),
    [Receita Líquida]
)
```

## Experiência

```DAX
Avaliação Média :=
AVERAGE(fact_reviews[review_score])

Avaliações :=
DISTINCTCOUNT(fact_reviews[review_key])

Avaliações Negativas :=
CALCULATE(
    DISTINCTCOUNT(fact_reviews[review_key]),
    fact_reviews[is_negative_review] = TRUE()
)

Taxa de Avaliação Negativa :=
DIVIDE([Avaliações Negativas], [Avaliações])

Avaliação Média Atrasada :=
CALCULATE(
    [Avaliação Média],
    fact_reviews[is_late] = TRUE()
)

Avaliação Média no Prazo :=
CALCULATE(
    [Avaliação Média],
    fact_reviews[is_late] = FALSE()
)
```

Diferença de nota é descritiva e não prova efeito causal do atraso.

## Qualidade e pipeline

Para páginas históricas, use `fact_data_quality[run_id]` e
`fact_pipeline_runs[run_id]` como filtros.

```DAX
Regras Executadas :=
COUNTROWS(fact_data_quality)

Regras Aprovadas :=
CALCULATE(
    COUNTROWS(fact_data_quality),
    fact_data_quality[status] = "passed"
)

Taxa de Aprovação das Regras :=
DIVIDE([Regras Aprovadas], [Regras Executadas])

Ocorrências de Qualidade :=
SUM(fact_data_quality[occurrence_count])

Ocorrências Severas :=
CALCULATE(
    [Ocorrências de Qualidade],
    fact_data_quality[severity] IN {"error", "critical"}
)

Duração Pipeline (s) :=
MAX(fact_pipeline_runs[duration_seconds])

Linhas Processadas :=
MAX(fact_pipeline_runs[rows_processed])

Eventos Rejeitados :=
MAX(fact_pipeline_runs[rows_rejected])
```

Para cartões da última execução sem filtro manual:

```DAX
Último Run ID :=
VAR LatestRow =
    TOPN(
        1,
        ALL(fact_pipeline_runs),
        fact_pipeline_runs[started_at], DESC,
        fact_pipeline_runs[pipeline_run_key], DESC
    )
RETURN
MAXX(LatestRow, fact_pipeline_runs[run_id])

Ocorrências Severas Último Run :=
VAR LatestRun = [Último Run ID]
RETURN
CALCULATE(
    SUM(fact_data_quality[occurrence_count]),
    TREATAS({LatestRun}, fact_data_quality[run_id]),
    fact_data_quality[severity] IN {"error", "critical"}
)
```

## Checklist de validação no Power BI

- receita de pedidos = receita de itens no total;
- cupom rateado dos itens = cupom dos pedidos válidos;
- pedidos por status somam pedidos criados;
- taxa no prazo + taxa de atraso = 1 entre entregues;
- retenção e qualidade exibem valores 0–1 como percentuais;
- qualidade executiva usa somente o `run_id` mais recente;
- filtros não criam caminhos bidirecionais ambíguos.

# Dicionário de KPIs

## Contrato global

- **Pedido válido para vendas:** `fact_orders.is_canceled = false`.
- **Receita líquida demonstrativa:** `gross_revenue -
  item_discount_value - coupon_discount`.
- **Receita reconhecida:** `net_revenue - refund_amount` para devoluções
  concluídas; é a medida financeira principal após devoluções.
- **Frete:** analisado separadamente; não compõe receita líquida ou margem.
- **Moeda:** BRL sintético, sem equivalência contábil real.
- **Taxas persistidas:** proporções entre `0` e `1`; a interface as formata como
  percentuais.
- **Período:** data de compra (`purchase_timestamp`), salvo indicação explícita.
- **Cliente novo no pedido:** `customer_order_type = 'new'`.
- **Cliente recorrente no pedido:** `customer_order_type = 'recurring'`.
- **Entrega no prazo:** `is_delivered AND is_on_time`.
- **Mês incompleto:** mês máximo cuja data máxima disponível não alcança o
  último dia; `gold_cohort_retention.is_incomplete_month`.
- **Semântica visual:** setas representam a direção matemática; cores representam
  a favorabilidade declarada em `dashboard/semantics.py`.
- **Unidades de comparação:** variações relativas usam `%`; diferenças entre
  taxas usam `p.p.`; toda comparação informa sua referência.
- **Comparação indisponível:** período anterior ausente ou denominador zero
  produz estado neutro, sem seta.

Metas não são inventadas. Qualquer meta futura precisa registrar fonte,
responsável, vigência e população.

## Vendas

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Receita bruta | `SUM(gross_revenue)` | pedido; não cancelado | valor antes dos descontos |
| Receita líquida | `SUM(net_revenue)` | pedido; não cancelado | antes de devoluções; não inclui frete ou impostos |
| Reembolsos | `SUM(refund_amount)` | devoluções concluídas de pedidos não cancelados | não inclui pendentes ou rejeitadas |
| Receita reconhecida | `SUM(recognized_revenue)` | pedido; não cancelado | receita líquida menos reembolsos concluídos |
| Custo | `SUM(cost_value)` | pedido; não cancelado | custo inteiramente sintético |
| Lucro bruto | `SUM(margin_value)` | pedido; não cancelado | receita líquida menos custo dos produtos vendidos |
| Margem bruta % | `SUM(margin_value) / NULLIF(SUM(net_revenue),0)` | período | proporção 0–1; não somar percentuais |
| Lucro reconhecido | `SUM(recognized_margin_value)` | pedido; não cancelado | receita reconhecida menos custo reconhecido |
| Margem reconhecida % | `SUM(recognized_margin_value) / NULLIF(SUM(recognized_revenue),0)` | período | proporção 0–1; denominador é receita reconhecida |
| Taxa de pedidos com devolução concluída | pedidos distintos com devolução concluída / pedidos comerciais válidos | período | mede incidência; não conta solicitações ou itens como pedidos |
| Taxa de reembolso | `SUM(refund_amount) / SUM(net_revenue)` | período | proporção da receita antes de devoluções |
| Pedidos válidos | `COUNT(DISTINCT order_key)` | não cancelado | denominador do ticket |
| Produtos distintos vendidos | `COUNT(DISTINCT product_key)` | itens de pedidos não cancelados | variedade vendida, não quantidade |
| Unidades vendidas | `SUM(total_quantity)` | não cancelado | quantidade, não linhas de item |
| Ticket médio | `SUM(net_revenue) / COUNT(DISTINCT order_key)` | não cancelado | média ponderada por pedido |
| Valor médio por unidade | `SUM(net_revenue) / SUM(total_quantity)` | não cancelado | não representa preço de SKU |
| Crescimento mensal | `net_revenue / LAG(net_revenue) - 1` | `year_month` | proporção; primeiro mês é nulo |
| Variação mensal da receita reconhecida | `recognized_revenue / LAG(recognized_revenue) - 1` | `year_month` | variação relativa |
| Variação mensal do lucro reconhecido | `recognized_margin_value / LAG(recognized_margin_value) - 1` | `year_month` | variação relativa |
| Variação mensal da margem reconhecida | `recognized_margin_pct - LAG(recognized_margin_pct)` | `year_month` | pontos percentuais; exibir `p.p.` |
| Crescimento anualizado | `(1 + monthly_growth)^12 - 1` | mês | extrapolação matemática de curto prazo, não previsão |
| Receita acumulada | soma mensal acumulada | desde o início da janela | depende da data inicial |

`gold_sales_snapshot` e `gold_monthly_kpis` materializam essas fórmulas.

## Clientes

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Clientes únicos | `COUNT(DISTINCT customer_key)` | pedidos não cancelados | clientes ativos na janela |
| Clientes novos | contagem de pedidos com `customer_order_type='new'` | mês | equivale à primeira compra válida observada |
| Pedidos recorrentes | contagem de pedidos com `customer_order_type='recurring'` | mês | é pedido, não cliente distinto |
| Clientes com recompra | `SUM(is_repeat_customer)` | fotografia histórica | clientes com dois ou mais pedidos válidos |
| Taxa de recompra | clientes com recompra / clientes em `gold_customer_summary` | fotografia | proporção 0–1; cresce com a maturidade da janela |
| Frequência média | pedidos válidos / clientes ativos | janela | declarar a janela ao comparar segmentos |
| Intervalo médio | média de `average_days_between_purchases` | clientes com 2+ pedidos | compra única não tem intervalo |
| Receita por cliente | receita reconhecida / clientes ativos | período | não é previsão |
| LTV histórico demonstrativo | `historical_ltv_demo` = soma histórica de `recognized_revenue` | cliente | truncado pela janela; sem CAC |
| Segmento RFM | regra sobre `r_score`, `f_score`, `m_score` | cliente × `reference_date` | rótulos próprios do projeto |
| Clientes em segmentos de atenção | clientes em Em risco, Hibernando, Perdidos ou Precisam de atenção | fotografia RFM | não altera a segmentação canônica |
| Retenção mensal | `active_customers / cohort_size` | cohort × `cohort_index` | proporção 0–1 |
| Retenção ponderada do último mês completo | `SUM(active_customers) / SUM(cohort_size)` | último `activity_month` completo; coortes M1+ | agrega numeradores e bases, sem média simples |
| Retorno acumulado | `cumulative_returned_customers / cohort_size` | cohort × idade | clientes que retornaram ao menos uma vez |
| Receita por cohort | `SUM(recognized_revenue)` | cohort × idade | influenciada pelo tamanho do cohort |

## Produtos, categorias e vendedores

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Receita por produto/categoria/vendedor | `SUM(fact_order_items.recognized_revenue)` | itens de pedidos não cancelados | após reembolsos; reconcilia com pedidos |
| Quantidade vendida | `SUM(quantity)` | item válido | não informa estoque |
| Lucro bruto por item | `SUM(item_margin_value)` | item válido | receita líquida menos custo sintético |
| Margem bruta % por entidade | `SUM(item_margin_value) / SUM(item_net_value)` | entidade | proporção 0–1; exigir volume mínimo |
| Lucro reconhecido por entidade | `SUM(recognized_margin_value)` | item válido | após devoluções concluídas |
| Margem reconhecida % por entidade | `SUM(recognized_margin_value) / SUM(recognized_revenue)` | entidade | recalcular numerador e denominador |
| Participação de receita | receita da entidade / receita total | mesma fotografia | proporção 0–1 |
| Participação acumulada | soma ordenada de `revenue_share` | fotografia | desempate determinístico por chave |
| Classe ABC | A até 80%; B até 95%; C acima de 95% | fotografia | limites configuráveis, não universais |
| Baixa saída | menor volume/receita relativa | produto | sem estoque não implica excesso |
| Avaliação por entidade | média de reviews associados | produto/categoria/vendedor | pedidos multitem exigem cuidado no join |
| Cancelamento por entidade | pedidos cancelados com a entidade / pedidos com a entidade | produto/vendedor | associação não identifica causa |

### Reconciliação de cupom

`fact_order_items.item_coupon_discount` recebe a parcela proporcional do cupom.
Logo:

```text
SUM(item_net_value de pedidos válidos)
= SUM(fact_orders.net_revenue de pedidos válidos)
```

Essa igualdade é um teste obrigatório antes de publicar rankings ou ABC.

A reconciliação pós-devolução também é obrigatória:

```text
SUM(fact_returns.recognized_refund_amount)
= SUM(fact_order_items.refund_amount)
= SUM(fact_orders.refund_amount)
```

## Operações

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Prazo médio de entrega | `AVG(delivery_days)` | entregues | complementar com mediana/P90 |
| Taxa de entregas no prazo | `AVG(is_on_time)` | pedidos entregues com SLA calculável | proporção 0–1 |
| Taxa de entregas atrasadas | `AVG(is_late)` | pedidos entregues com SLA calculável | complemento da taxa no prazo |
| Atraso médio mensal | `AVG(delay_days)` | pedidos válidos com valor disponível | inclui zero para entrega no prazo |
| Atraso médio entre atrasados | `AVG(delay_days) FILTER (WHERE is_late)` | somente atrasados | mede intensidade do atraso |
| Taxa de cancelamento | pedidos cancelados / todos os pedidos criados | data de compra | proporção 0–1 |
| Pedidos pendentes | status aprovado, processamento ou enviado | fotografia | janela recente naturalmente concentra pendências |
| Frete médio por pedido entregue | `SUM(freight_value) / pedidos entregues` | pedidos entregues | frete cobrado, não custo logístico |
| Frete/receita mensal | `SUM(freight_value) / SUM(net_revenue)` | pedidos válidos | proporção 0–1 |
| Conversão entre etapas | `stage_count / previous_stage_count` | mês × categoria × geografia × etapa | proporção 0–1 |
| Perda por etapa | `previous_stage_count - stage_count` | mesmo recorte | não implica perda financeira |
| Universo do funil | pedidos distintos em `vw_operational_funnel_orders` | período e filtros globais | inclui cancelados na entrada; não equivale a pedidos comerciais válidos |
| Conversão acumulada do funil | pedidos na etapa / pedidos criados | mesmo recorte | denominador fixo no primeiro estágio |
| Tempo entre etapas | `avg_hours_from_previous` | pedidos que atingiram ambas | média condicionada ao avanço |

## Experiência

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Avaliação média | `AVG(review_score)` | avaliações válidas | viés de resposta |
| Distribuição de notas | contagem por `review_score` | avaliação | mostrar volume e participação |
| Avaliação negativa | `AVG(is_negative_review)` | notas 1–2 | proporção 0–1 |

Na página Experiência do cliente, esses KPIs usam
`vw_customer_experience_reviews`, sempre no grão único de `review_id` válido.
Agrupamentos são calculados por soma e contagem, nunca por média simples de
médias. Categoria significa a categoria principal do pedido: a de maior valor
líquido, com desempate determinístico por chave.
| Nota por atraso | média por `is_late` | pedidos avaliados | associação, não causalidade |
| Nota por categoria/vendedor | média da avaliação associada | entidade | exigir amostra mínima |
| Frete versus nota | nota por faixa de frete | pedidos avaliados | mix e preço podem confundir |
| Cancelamento por etapa | cancelados ou não avançados / etapa anterior | funil | status não revela motivo |

## Qualidade e pipeline

| KPI | Fórmula no modelo | Grão/filtro | Interpretação e limitação |
|---|---|---|---|
| Aprovação das regras | regras `passed` / regras executadas | `run_id` | proporção 0–1; pesos iguais |
| Regras com ocorrência | contagem onde `occurrence_count > 0` | `run_id` | uma regra pode afetar muitas linhas |
| Ocorrências severas | `SUM(occurrence_count)` para `error`/`critical` | `run_id` | uma linha pode falhar em várias regras |
| Eventos de quarentena | `COUNT(*)` | última execução | pode haver mais de um motivo por chave |
| Chaves distintas rejeitadas | `COUNT(DISTINCT source_table || record_key)` | última execução | não é igual, necessariamente, à queda Raw→Silver |
| Duração | `duration_seconds` | execução | depende de hardware e cache |
| Linhas Raw processadas | `rows_processed` | execução | volume físico de entrada Raw; não soma volumes entre etapas |
| Histórico | `fact_pipeline_runs` | execução | comparar volumes/configurações equivalentes |

O XLSX e `data_quality_results.csv` preservam uma fotografia coerente da última
execução. Use `fact_data_quality` para histórico; filtre por `run_id` ao
reconciliar Power BI, dashboard e relatório executivo.

## Governança da definição

Uma mudança de KPI exige atualização conjunta em:

1. transformação Python;
2. tabela Gold;
3. SQL/view;
4. dashboard;
5. este dicionário;
6. testes de reconciliação.

Qualidade é guardrail: métricas não devem ser publicadas se a definição, o
denominador ou a execução usada estiverem ambíguos.

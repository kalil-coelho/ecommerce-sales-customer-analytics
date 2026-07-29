# Auditoria de receita, lucro e margem

## Resumo técnico

O valor de **R$ 719.593,51** é lucro reconhecido:

```text
Receita reconhecida              R$ 1.864.728,80
- Custo reconhecido              R$ 1.145.135,29
= Lucro reconhecido              R$   719.593,51

Margem reconhecida %
= R$ 719.593,51 / R$ 1.864.728,80
= 38,5897%
```

O dashboard chamava esse valor de `Margem` e passava 38,6% pelo parâmetro
`delta` de `st.metric`. O percentual era o nível atual da margem reconhecida,
mas o componente o apresentava visualmente como variação. A origem numérica
estava correta; os aliases genéricos e a apresentação eram semanticamente
incorretos.

## Definições canônicas

| Conceito | Coluna canônica | Fórmula | Grão e população |
|---|---|---|---|
| Receita bruta | `fact_orders.gross_revenue` | soma de preço × quantidade | pedido não cancelado |
| Descontos | `item_discount_value + coupon_discount` | descontos de item mais cupom rateado | pedido não cancelado |
| Receita líquida | `fact_orders.net_revenue` | receita bruta menos descontos | pedido não cancelado |
| Reembolso | `fact_orders.refund_amount` | devoluções concluídas | pedido não cancelado |
| Receita reconhecida | `fact_orders.recognized_revenue` | receita líquida menos reembolso | pedido não cancelado |
| CPV | `fact_orders.cost_value` | custo sintético integral dos itens | pedido não cancelado |
| Custo reconhecido | `recognized_cost_value` | CPV menos custo das unidades devolvidas | pedido não cancelado |
| Lucro bruto | `margin_value` | receita líquida menos CPV | pedido não cancelado |
| Lucro reconhecido | `recognized_margin_value` | receita reconhecida menos custo reconhecido | pedido não cancelado |
| Margem bruta % | derivada | lucro bruto / receita líquida | total do recorte |
| Margem reconhecida % | derivada | lucro reconhecido / receita reconhecida | total do recorte |
| Ticket médio | derivada | receita líquida / pedidos válidos | total do recorte |

Frete não compõe receita, custo ou lucro. Pedidos cancelados permanecem para
indicadores operacionais, mas suas medidas comerciais são zeradas em
`vw_sales_overview`. Devoluções pendentes ou rejeitadas não reduzem receita nem
custo; apenas devoluções concluídas geram reembolso e reconhecimento reduzido.

## Reconciliação do período completo

| Métrica | Valor | Numerador | Denominador | Fonte principal | Nome no dashboard |
|---|---:|---:|---:|---|---|
| Receita bruta | R$ 1.984.969,15 | R$ 1.984.969,15 | — | `fact_orders` / `vw_sales_overview` | Receita bruta |
| Descontos | R$ 69.066,64 | R$ 69.066,64 | — | `fact_orders` | Descontos |
| Receita líquida | R$ 1.915.902,51 | R$ 1.915.902,51 | — | mesmas | Receita líquida |
| Valor reembolsado | R$ 51.173,71 | R$ 51.173,71 | — | `fact_returns` / fatos reconciliados | Valor reembolsado |
| Receita reconhecida | R$ 1.864.728,80 | R$ 1.864.728,80 | — | mesmas | Receita reconhecida |
| CPV | R$ 1.183.800,42 | R$ 1.183.800,42 | — | mesmas | Custo dos produtos vendidos |
| Custo reconhecido | R$ 1.145.135,29 | R$ 1.145.135,29 | — | mesmas | Custo reconhecido |
| Lucro bruto | R$ 732.102,09 | R$ 732.102,09 | — | mesmas | Lucro bruto |
| Lucro reconhecido | R$ 719.593,51 | R$ 719.593,51 | — | mesmas | Lucro reconhecido |
| Margem bruta % | 38,2119% | R$ 732.102,09 | R$ 1.915.902,51 | derivada | Margem bruta % |
| Margem reconhecida % | 38,5897% | R$ 719.593,51 | R$ 1.864.728,80 | derivada | Margem reconhecida % |
| Ticket médio | R$ 172,23 | R$ 1.915.902,51 | 11.124 pedidos | derivada | Ticket médio |

Reconciliações:

```text
1.984.969,15 - 69.066,64 = 1.915.902,51
1.915.902,51 - 51.173,71 = 1.864.728,80
1.915.902,51 - 1.183.800,42 = 732.102,09
1.864.728,80 - 1.145.135,29 = 719.593,51
719.593,51 / 1.864.728,80 = 38,5897%
```

Os totais reconciliam entre `fact_orders`, `vw_sales_overview`,
`vw_monthly_revenue`, `vw_product_performance`, `vw_category_performance` e
`vw_channel_performance`, respeitando o grão de cada view.

## Variações mensais

As comparações usam os dois últimos meses disponíveis do mesmo frame filtrado:

| Indicador | Maio/2025 | Junho/2025 | Variação |
|---|---:|---:|---:|
| Receita reconhecida | R$ 101.717,32 | R$ 94.552,22 | -7,0% |
| Lucro reconhecido | R$ 39.401,48 | R$ 36.808,54 | -6,6% |
| Margem reconhecida % | 38,7363% | 38,9293% | +0,2 p.p. |

Receita e lucro usam variação relativa. Margem percentual usa diferença em
pontos percentuais, nunca variação relativa da taxa.

## Consistência entre superfícies

- Resumo executivo: receita e lucro reconhecidos; margem reconhecida como
  informação secundária neutra, sem seta.
- Vendas: totais reconhecidos e três comparações mensais separadas.
- Produtos e categorias: receita reconhecida e margem reconhecida recalculada
  por numerador/denominador; não usa média simples de percentuais.
- Regiões e canais: receita reconhecida.
- Operações: valor reembolsado de devoluções concluídas.
- Relatórios executivos: `Lucro reconhecido` para valor monetário e
  `Margem reconhecida percentual` para proporção.
- README, regras de negócio, dicionário de KPIs e `PROJECT_STATUS`: mesma
  nomenclatura.

## Antes e depois

| Componente | Antes | Depois |
|---|---|---|
| Receita executiva | `Receita líquida`, mas valor reconhecido | `Receita reconhecida` |
| R$ 719.593,51 | `Margem` | `Lucro reconhecido` |
| 38,6% | delta verde com seta | texto neutro `Margem reconhecida: 38,6%` |
| Ticket médio | receita reconhecida / pedidos = R$ 167,63 | receita líquida / pedidos = R$ 172,23 |
| Produtos | `Margem %` bruta/ambígua | `Margem reconhecida %` |
| Variação de margem | não diferenciada | pontos percentuais |

## Implementação e testes

O contrato central está em `dashboard/finance.py`. Ele é consumido pelas páginas
afetadas e recalcula taxas a partir dos valores aditivos. Divisão por zero
retorna indisponível, nunca infinito ou percentual fabricado. A tabela
`Reconciliação financeira` está disponível na página Vendas.

Os testes cobrem fórmula do lucro, denominadores, zero, paridade SQL/Python,
moeda pt-BR, percentuais, pontos percentuais, ausência de delta para nível atual
e semântica normal/inversa para deltas.

## Validação executada

- pipeline completo: `RUN_20260728T155748_95D8E97C`;
- Ruff: aprovado;
- testes: 215 aprovados;
- cobertura: 87,90%, acima do gate de 70%;
- SQL: 33 views carregadas e fórmulas mensais executadas;
- `validate`: executado; as 17 linhas em quarentena são defeitos sintéticos
  intencionais previstos pelo projeto;
- Streamlit: Resumo, Vendas, Produtos, Regiões e Operações inicializados sem
  exceções de renderização;
- residual entre `fact_orders` e `vw_sales_overview`: inferior a
  R$ 0,000000001, exclusivamente por ponto flutuante.

## Arquivos alterados

- `sql/views.sql`
- `src/ecommerce_analytics/dashboard/constants.py`
- `src/ecommerce_analytics/dashboard/finance.py`
- `src/ecommerce_analytics/dashboard/formatting.py`
- `src/ecommerce_analytics/dashboard/components.py`
- `src/ecommerce_analytics/dashboard/pages.py`
- `src/ecommerce_analytics/reports.py`
- `tests/unit/test_dashboard_finance.py`
- `tests/integration/test_full_pipeline_cli.py`
- `README.md`
- `docs/BUSINESS_RULES.md`
- `docs/kpi_dictionary.md`
- `docs/PROJECT_STATUS.md`
- `docs/FINANCIAL_METRICS_AUDIT.md`
- `CHANGELOG.md`

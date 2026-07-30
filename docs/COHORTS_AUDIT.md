# Auditoria metodológica de coortes e retenção

## Resultado

Coorte é o mês da primeira compra comercial válida (`fact_orders.is_canceled =
false`) do cliente em todo o histórico disponível. A atribuição acontece antes
dos filtros e cada cliente pertence a uma única coorte.

Foram encontrados dois erros:

1. o mês máximo era sempre marcado como incompleto, mesmo quando a janela
   terminava no último dia do mês;
2. “Retenção observada mais recente” selecionava a última célula não nula da
   matriz, dependendo da ordenação.

Meses já observáveis sem atividade também não eram materializados, ficando
indistinguíveis de meses futuros. Agora os primeiros são zero e os futuros
continuam ausentes.

## Fontes e grãos

| Uso | Fonte/função | Grão e chave | Temporal | Regra |
|---|---|---|---|---|
| coorte | `fact_orders` / `build_cohort_retention` | pedido; `order_id` | `purchase_timestamp` | deduplica pedido e exclui cancelado |
| tamanho inicial | mesma função | coorte; `cohort_month` | primeira compra válida | clientes distintos em M0 |
| ativos | mesma função | coorte × mês relativo | `activity_month` | clientes distintos |
| receita | mesma função | coorte × mês relativo | mês da compra | soma `recognized_revenue` uma vez por pedido |
| persistência | `gold_cohort_retention` | `cohort_month, cohort_index` | mês reconstruível | uma linha por mês observável |
| dashboard/download | `vw_cohort_retention` | mesmo grão | `activity_month` | sem join 1:N |
| matriz | `cohort_matrix` | linha coorte × coluna M | `M0...Mn` | futuro não preenchido |
| retenção recente | `latest_complete_weighted_retention` | último mês completo × coortes M1+ | `activity_month` | soma de numeradores / soma de bases |

Não há join com itens, pagamentos ou reviews.

## Fórmulas

```text
cohort_month = MIN(mês de purchase_timestamp) por cliente, não cancelado
cohort_index = 12 × diferença de anos + diferença de meses
cohort_size = COUNT(DISTINCT customer_id) em M0
active_customers = COUNT(DISTINCT customer_id) por coorte × mês
retention_rate = active_customers / cohort_size
cohort_revenue = SUM(recognized_revenue) dos pedidos válidos
```

M0 é 100%. Vários pedidos do cliente no mesmo mês contam uma vez como cliente
ativo, mas cada pedido contribui uma vez para receita. A transição
dezembro→janeiro é M1; não se usam dias aproximados.

## Meses futuros e incompletos

- mês ocorrido sem retorno: linha com ativos e retenção iguais a zero;
- mês futuro: linha ausente e célula nula;
- mês incompleto: mês máximo quando a data máxima não alcança o último dia.

Meses incompletos ficam na tabela/download e saem dos cards e matriz. A janela
oficial termina em 30/06/2025, logo junho é completo.

## Reconciliação de clientes

Jan/2024 a jun/2025 contém 18 meses e 18 coortes. Antes, as 18 observações de
atividade em junho eram excluídas, removendo o M0 da coorte de junho:

```text
5.779 clientes gerais - 5.595 exibidos = 184 clientes
```

São exatamente os clientes cuja primeira compra válida ocorreu em junho/2025.
A lista integral é reproduzível por:

```sql
SELECT customer_id
FROM fact_orders
WHERE NOT is_canceled
GROUP BY customer_id
HAVING MIN(DATE_TRUNC('month', purchase_timestamp)) = DATE '2025-06-01'
ORDER BY customer_id;
```

Depois: `5.779 - 5.779 = 0`.

## Reconciliação financeira

Antes:

```text
R$ 1.864.728,80 - R$ 1.770.176,58 = R$ 94.552,22
```

O residual era toda a atividade válida de junho:

| Componente | Pedidos | Clientes | Receita reconhecida |
|---|---:|---:|---:|
| coorte nova de junho | 192 | 184 | R$ 26.009,28 |
| coortes anteriores | 432 | 397 | R$ 68.542,94 |
| total | 624 | 581 | R$ 94.552,22 |

Depois, receita geral e receita das coortes são ambas R$ 1.864.728,80, residual
zero. “Receita acumulada por coorte” soma a receita reconhecida de M0 até a
última idade observada de cada coorte.

## Retenção do último mês completo

O valor antigo de 6,7% era a última célula empilhada: coorte abr/2025 em M2,
`13 / 195`. Não era uma agregação temporal.

O card corrigido usa:

```text
SUM(active_customers) / SUM(cohort_size)
```

no último mês completo, para coortes maduras M1+. Em jun/2025:
`397 / 5.595 = 7,1%`, 17 coortes, idades M1 a M17. Não há média simples de
percentuais.

## Filtros

| Filtro | Atribuição da coorte | Atividade/receita |
|---|---|---|
| período | não altera | restringe `activity_month` no grão mensal |
| estado/região | não altera | não aplicável ao agregado; aviso explícito |
| categoria/subcategoria | não altera | não aplicável; aviso explícito |
| vendedor/canal/pagamento | não altera | não aplicável; aviso explícito |
| status | não altera | não aplicável; cancelados já excluídos |
| RFM | não altera | não aplicável; só há fotografia atual |

Filtros incompatíveis não são aplicados silenciosamente. Uma seleção parcial
dentro de um mês seleciona esse mês de atividade completo, sem recalcular a
primeira compra. RFM atual não representa o segmento histórico na aquisição.

## Download, estados vazios e limitações

O CSV contém `cohort_month`, `activity_month`, `month_number`, `cohort_size`,
`active_customers`, `retention_rate`, `cohort_revenue`,
`cumulative_cohort_revenue`, métricas acumuladas e `is_complete_month`.

Frames vazios, coorte única e apenas M0 não geram divisão por zero ou `NaN`
exibido. A primeira compra é a primeira observável na janela sintética; atividade
significa compra, e não visita ou exposição.

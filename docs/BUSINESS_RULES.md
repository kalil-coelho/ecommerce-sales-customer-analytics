# Regras de negócio

Este documento consolida as regras canônicas usadas pelo pipeline, pelo modelo
dimensional, pelas consultas SQL e pelo dashboard. Fórmulas detalhadas estão no
[`kpi_dictionary.md`](kpi_dictionary.md); schemas e grãos estão no
[`data_dictionary.md`](data_dictionary.md).

## Pedidos e receita

- Pedido válido para vendas: `is_canceled = false`.
- Receita bruta: soma de preço × quantidade antes de descontos.
- Receita líquida antes de devoluções:
  `gross_revenue - item_discount_value - coupon_discount`.
- O frete é analisado separadamente e não compõe receita ou margem.
- O cupom do pedido é rateado proporcionalmente entre itens; se o denominador
  for zero, o rateio é uniforme e determinístico.
- Receita reconhecida: `net_revenue - refund_amount` das devoluções concluídas.
- Custo reconhecido reduz proporcionalmente o custo das unidades devolvidas.
- Lucro reconhecido:
  `recognized_revenue - recognized_cost_value`.
- Margem reconhecida %:
  `recognized_margin_value / recognized_revenue`.

## Devoluções e reembolsos

- O grão de `fact_returns` é uma solicitação por item de pedido.
- A referência do item usa a chave composta `order_id + order_item_id`.
- A data da devolução não pode anteceder a entrega.
- A quantidade devolvida deve ser positiva e não pode superar a quantidade do item.
- O reembolso não pode ser negativo nem superar o valor líquido do item.
- Apenas `return_status = 'completed'` reduz receita e custo reconhecidos.
- Solicitações `pending` e `rejected` permanecem auditáveis, sem efeito financeiro.
- `has_return` e taxa de devolução consideram somente devoluções concluídas.

Reconciliações obrigatórias:

```text
SUM(fact_order_items.item_net_value)
= SUM(fact_orders.net_revenue)

SUM(fact_returns.recognized_refund_amount)
= SUM(fact_order_items.refund_amount)
= SUM(fact_orders.refund_amount)

SUM(fact_order_items.recognized_revenue)
= SUM(fact_orders.recognized_revenue)
```

## Clientes

- Cliente novo: primeiro pedido válido observado na janela.
- Cliente recorrente: pedido válido posterior à primeira compra observada.
- RFM usa a data posterior à compra válida mais recente como referência.
- Recência menor recebe score maior; frequência e valor maiores recebem scores maiores.
- O componente monetário, cohorts, ABC e LTV histórico usam receita reconhecida.
- A coorte usa o mês da primeira compra válida em todo o histórico disponível,
  antes dos filtros do dashboard.
- Meses observáveis sem atividade são zero; meses futuros são ausentes. O mês
  máximo só é incompleto quando a cobertura não alcança seu último dia.
- LTV é retrospectivo e truncado pela janela; não é previsão e não inclui CAC.

## Entrega, cancelamento e experiência

- Pedido entregue exige data de entrega válida.
- Pedido no prazo: entrega menor ou igual à data estimada.
- Pedido atrasado: entrega posterior à data estimada.
- Cancelados permanecem no modelo para funil e taxa de cancelamento, mas têm
  medidas comerciais zeradas.
- Avaliação válida tem nota entre 1 e 5.
- Relações entre prazo, frete e avaliação são descritivas, não causais.

## Universos apresentados no dashboard

- “Pedidos comerciais válidos” exclui cancelados; o funil e a taxa de
  cancelamento começam em todos os pedidos criados.
- “Clientes com pedidos válidos” não representa a base total de cadastros.
- “Produtos distintos vendidos” conta `product_id`; “Unidades vendidas” soma
  `quantity`; nenhuma das duas é a contagem de linhas de item.
- Taxas de entrega usam entregues com SLA calculável; a taxa de pedidos com
  devolução concluída usa pedidos comerciais válidos no denominador.
- Avaliações válidas têm uma linha por `review_id` com nota válida; avaliações
  negativas são notas 1 ou 2 divididas pelo mesmo universo.
- Contagens de canal e região indicam presença em pedidos criados; a liderança
  usa receita reconhecida.
- “Linhas Raw processadas” é o volume físico de entrada da execução, não a soma
  de entradas e saídas das etapas.

## Qualidade e publicação

- Raw preserva os defeitos controlados; KPIs não consomem Raw.
- Silver normaliza, tipa, deduplica e envia registros inseguros à quarentena.
- Gold contém fatos, dimensões e agregados reutilizáveis.
- Chaves substitutas são determinísticas; `0` representa membro desconhecido
  nas dimensões, exceto em `dim_date`.
- Nenhum ranking, KPI ou dashboard deve ser publicado se as reconciliações de
  pedido, item, devolução ou integridade referencial falharem.
- Metas não são inventadas: exigem fonte, responsável, vigência e população.

## Limitações

Todos os dados são sintéticos. Não há estoque, impostos, CAC, chargeback,
conciliação contábil ou logística reversa. As regras de devolução demonstram o
fluxo analítico, não um sistema financeiro ou operacional de produção.

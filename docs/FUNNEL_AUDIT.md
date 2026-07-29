# Auditoria do funil operacional

Auditoria concluída em 2026-07-28. Escopo: página **Operações e entregas**.

## Conclusão

O funil antigo não representava todos os pedidos, uma coorte, o último mês nem
pedidos com ciclo completo. Ele representava acidentalmente os pedidos cuja
categoria principal estava no membro desconhecido (`category_key = 0`).

A função de consolidação interpretava a chave `0` como “todas as categorias”.
No modelo, `0` significa “categoria desconhecida”. Isso produzia o subconjunto:

| Etapa | Contagem antiga |
|---|---:|
| Pedido criado | 181 |
| Pagamento aprovado | 181 |
| Enviado | 158 |
| Entregue | 144 |
| Avaliado | 111 |

Logo, `111 / 144 = 77,1%` contra a etapa anterior e
`111 / 181 = 61,3%` desde a entrada. O alerta de 64,1% estava incorreto porque
calculava a média simples das conversões mensais da tabela agregada, em vez da
razão entre as contagens consolidadas exibidas.

## Fonte corrigida

O gráfico agora consome `vw_operational_funnel_orders`, no grão de um pedido.
A view parte de `vw_sales_overview`/`fact_orders` e usa:

- `fact_payments` para existência de pagamento;
- timestamps de `fact_orders` para aprovação, envio e entrega;
- `fact_reviews` com `review_score` preenchido para a etapa Avaliado;
- item principal de `vw_sales_overview` para categoria e vendedor;
- `dim_geography` por meio de `vw_sales_overview`;
- pagamento principal, canal, status e `gold_rfm` para filtros.

`gold_operational_funnel` e `vw_operational_funnel` permanecem como agregados
analíticos por mês × categoria × geografia, mas não são mais a fonte primária do
gráfico. São apenas fallback compatível para bancos antigos.

## Regras das etapas

As etapas são cumulativas e sequenciais:

1. **Pedido criado:** todo pedido aprovado para `fact_orders` após os filtros.
2. **Pagamento aprovado:** criado e com `approved_at` ou transação em
   `fact_payments`.
3. **Enviado:** pagamento aprovado e `shipped_at` preenchido.
4. **Entregue:** enviado e `delivered_at` preenchido.
5. **Avaliado:** entregue e com review cujo `review_score` está preenchido.

Essa definição impede que uma etapa posterior ultrapasse a anterior.

## Universo e números reconciliados

Na seed `20250723`, sem seleção adicional:

| Medida | Valor |
|---|---:|
| Pedidos criados no funil | 11.998 |
| Pedidos comerciais válidos | 11.124 |
| Pagamento aprovado | 11.998 |
| Enviado | 10.415 |
| Entregue | 9.780 |
| Avaliado | 7.518 |
| Linhas em `fact_reviews` | 7.520 |
| Reviews com nota preenchida | 7.518 |

Os 11.124 cards comerciais excluem 874 pedidos cancelados. O funil começa com
todos os 11.998 pedidos criados porque cancelamento é uma saída do processo,
não um critério para remover a entrada.

As 7.518 avaliações exibidas na página de experiência são reviews com nota
preenchida. `fact_reviews` possui 7.520 linhas, mas duas têm `review_score`
nulo. A etapa Avaliado usa a mesma elegibilidade e, portanto, termina em 7.518.

## Filtros

O período do funil usa `purchase_date`; não é limitado ao último mês. A nova
view contém todas as dimensões dos filtros globais:

- período de compra;
- região/UF;
- categoria principal;
- vendedor principal;
- status do pedido;
- segmento RFM;
- tipo principal de pagamento;
- canal de venda.

Na página operacional, cards, gráficos, funil e detalhe de entregas usam a view
no grão de pedido. O detalhe de devoluções usa `vw_return_analysis`, que recebeu
as mesmas dimensões. Assim, os filtros são aplicados antes das contagens e com o
mesmo contrato. Componentes de devolução continuam naturalmente restritos a
pedidos que possuem solicitação de devolução.

## Conversões e alerta

Todas as taxas, o gráfico, as perdas e o alerta são calculados uma única vez por
`_funnel_summary`. O alerta usa `_funnel_alert_text` sobre esse mesmo resultado.

No universo completo:

- Entregue → Avaliado: `7.518 / 9.780 = 76,9%`;
- Pedido criado → Avaliado: `7.518 / 11.998 = 62,7%`.

O título agora é **“Funil de todos os pedidos criados no período filtrado”**.
Dois indicadores deixam visíveis o universo do funil e os pedidos comerciais
válidos no mesmo recorte.

## Testes de regressão

Os testes verificam:

- monotonicidade das cinco etapas;
- denominador da conversão anterior;
- denominador fixo da conversão acumulada;
- igualdade entre texto do alerta e contagens exibidas;
- reconciliação da entrada com pedidos distintos;
- identificação explícita de que a entrada inclui cancelados;
- reconciliação SQL da view no grão de pedido com os fatos.

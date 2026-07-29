# Guia de análise SQL

## Organização

| Arquivo | Nível | Consultas | Conteúdo |
|---|---:|---:|---|
| [`basic_queries.sql`](../sql/basic_queries.sql) | básico | 10 | filtros, ordenação, agrupamento, `HAVING` e agregações |
| [`intermediate_queries.sql`](../sql/intermediate_queries.sql) | intermediário | 10 | joins, CTEs, subqueries, datas e `CASE` |
| [`advanced_queries.sql`](../sql/advanced_queries.sql) | avançado | 14 | janelas, ABC, RFM, cohorts, devoluções, canais, concentração e percentis |

São 34 consultas executáveis. Cada uma declara pergunta de negócio, conceito SQL
e interpretação esperada.

## Como executar sem CLI externa

Depois de `python -m ecommerce_analytics.cli run-all`, o pacote Python `duckdb`
instalado pelo projeto é suficiente. No PowerShell, execute todos os arquivos:

```powershell
@'
from pathlib import Path
import duckdb

project = Path.cwd()
with duckdb.connect(str(project / "database" / "ecommerce_analytics.duckdb"), read_only=True) as con:
    for name in ("basic_queries.sql", "intermediate_queries.sql", "advanced_queries.sql"):
        con.execute((project / "sql" / name).read_text(encoding="utf-8")).fetchall()
        print(f"{name}: OK")
'@ | python -
```

Isso não exige o executável separado `duckdb`. Quem já o instalou opcionalmente
pode usar `.read`, mas ele não faz parte das dependências da demonstração.

Para inspecionar tabelas e views:

```powershell
python -m ecommerce_analytics.cli inspect-db
```

## Mapa de perguntas

### Básico

1. pedidos por status;
2. receita líquida mensal;
3. categorias por receita líquida pós-cupom;
4. entregas no prazo e atrasadas;
5. meios de pagamento;
6. vendas por estado;
7. distribuição de avaliações;
8. vendedores com volume mínimo;
9. produtos de baixa saída;
10. qualidade por severidade.

### Intermediário

1. ticket e margem por região;
2. receita de clientes novos e recorrentes;
3. comparação entre meses;
4. clientes acima da média;
5. desempenho mensal de entrega;
6. sazonalidade semanal;
7. parcelamento por meio;
8. atraso versus avaliação;
9. cancelamento por vendedor;
10. perdas no funil.

### Avançado

1. último pedido com `ROW_NUMBER`;
2. ranking de produtos com `RANK`;
3. top categorias mensais com `DENSE_RANK`;
4. variação mensal com `LAG`;
5. próxima compra com `LEAD`;
6. média móvel;
7. curva ABC;
8. retenção derivada dos fatos;
9. matriz de cohort;
10. RFM por quintis;
11. concentração de receita;
12. percentis de entrega.

## Grão e joins

```mermaid
flowchart LR
    O["fact_orders<br/>1 por pedido"] --> I["fact_order_items<br/>N por pedido"]
    O --> P["fact_payments<br/>N por pedido"]
    O --> R["fact_reviews<br/>0..1 por pedido na demo"]
```

Juntar fatos filhos sem pré-agregar multiplica valores. Use:

- pedido, cliente, região e mês: `fact_orders`;
- produto, categoria e vendedor: `fact_order_items`;
- tipo de pagamento e parcelas: `fact_payments`;
- satisfação: `fact_reviews`, pré-agregando por `order_key` antes de ligar a
  itens.

Duplicidades de pagamentos são retiradas na Silver; `fact_payments` não possui
uma coluna `is_duplicate`.

## Filtros canônicos

| Análise | Filtro/denominador |
|---|---|
| vendas | `NOT fact_orders.is_canceled` |
| produto/categoria/vendedor | `NOT fact_order_items.is_canceled` |
| cancelamento | todos os pedidos criados |
| prazo de entrega | `fact_orders.is_delivered` |
| atraso entre atrasados | `fact_orders.is_late` |
| avaliações | `review_score BETWEEN 1 AND 5` |
| cohort/RFM | pedidos não cancelados |
| qualidade executiva | último `run_id` |

Taxas persistidas ficam entre 0 e 1.

## Reconciliação de receita

`fact_order_items.item_coupon_discount` contém o cupom rateado. Assim, no mesmo
filtro de pedidos válidos:

```sql
SELECT
    (SELECT SUM(net_revenue)
     FROM fact_orders
     WHERE NOT is_canceled) AS order_revenue,
    (SELECT SUM(item_net_value)
     FROM fact_order_items
     WHERE NOT is_canceled) AS item_revenue;
```

Os dois valores devem ser iguais dentro da tolerância de centavos. Rankings,
ABC e views de produto/categoria usam `item_net_value` pós-rateio.

## Views

| View | Uso |
|---|---|
| `vw_sales_overview` | pedido e filtros globais |
| `vw_monthly_revenue` | scorecard temporal |
| `vw_customer_summary` | cliente |
| `vw_product_performance` | produto e ABC |
| `vw_category_performance` | categoria e ABC |
| `vw_seller_performance` | vendedor |
| `vw_delivery_performance` | entrega |
| `vw_customer_retention` | retenção |
| `vw_rfm_segments` | RFM |
| `vw_cohort_retention` | cohort e mês incompleto |
| `vw_cancellation_analysis` | cancelamento |
| `vw_review_analysis` | experiência |
| `vw_data_quality_summary` | regras por execução |
| `vw_pipeline_history` | histórico de runs |
| `vw_operational_funnel` | funil por mês/categoria/geografia |
| `vw_operational_funnel_orders` | um pedido com flags sequenciais e dimensões filtráveis |

`vw_sales_overview` mantém uma linha por pedido. Categoria e vendedor
representam o item de maior `item_net_value`; pagamento representa a maior
transação do pedido. Use os fatos quando precisar de todos os itens ou
pagamentos.

## Interpretação responsável

- resultados são exclusivamente sintéticos;
- arredonde somente na apresentação;
- apresente denominadores junto às taxas;
- não some percentuais ou médias;
- sinalize o mês incompleto;
- atraso e avaliação mostram associação, não causalidade;
- filtre qualidade por `run_id`;
- valide a reconciliação de receita antes de publicar.

## Extensão

Ao adicionar uma consulta:

1. declare pergunta, conceito e interpretação;
2. use o grão correto;
3. proteja divisões com `NULLIF`;
4. aplique cancelamento explicitamente;
5. adicione teste se a lógica for reutilizada;
6. atualize este mapa.

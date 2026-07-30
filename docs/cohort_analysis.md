# Análise de cohorts e retenção

## Definições

- **Cohort:** mês da primeira compra não cancelada do cliente.
- **Cliente ativo:** cliente com ao menos um pedido não cancelado no mês.
- **Retorno:** atividade em um mês posterior ao cohort.
- **Mês 0:** mês da aquisição; `retention_rate = 1`.
- **Idade do cohort:** `cohort_index`, diferença inteira em meses entre o mês de
  atividade e `cohort_month`.
- **Retenção mensal:** clientes ativos na idade N divididos pelo tamanho original.
- **Retorno acumulado:** clientes distintos que retornaram ao menos uma vez
  entre as idades 1 e N, divididos pelo tamanho original.

```text
cohort_index          = diferença mensal(activity_month, cohort_month)
cohort_size           = clientes distintos do cohort
retention_rate        = active_customers / cohort_size
cumulative_return_rate =
    cumulative_returned_customers / cohort_size
```

As taxas são persistidas entre `0` e `1` e formatadas como percentuais somente
na apresentação.

## Processo

```mermaid
flowchart LR
    O["fact_orders não cancelados"] --> F["Primeira compra por customer_key"]
    F --> C["cohort_month"]
    O --> A["Atividade mensal"]
    C --> J["Cliente × cohort × idade"]
    A --> J
    J --> M["Ativos, pedidos e receita"]
    J --> R["Clientes que retornaram alguma vez"]
    M --> G["gold_cohort_retention"]
    R --> G
    G --> H["Matriz e comparações"]
```

## Saída persistida

Grão: uma combinação observada de `cohort_month` e `cohort_index`.

| Campo | Significado |
|---|---|
| `cohort_month` | primeiro mês de compra válida |
| `cohort_index` | idade mensal; aquisição = 0 |
| `active_customers` | clientes ativos nessa idade |
| `cohort_revenue` | receita reconhecida dos pedidos válidos nessa idade |
| `cohort_orders` | pedidos válidos distintos |
| `cohort_size` | tamanho original do cohort |
| `retention_rate` | ativos/tamanho; escala 0–1 |
| `cumulative_returned_customers` | clientes que retornaram ao menos uma vez até N |
| `cumulative_return_rate` | retornados/tamanho; escala 0–1 |
| `is_incomplete_month` | verdadeiro quando a atividade cai no mês máximo da base |

`activity_month` é calculado durante a transformação, mas não é persistido; ele
pode ser reconstruído por `cohort_month + cohort_index`.

## Matriz

Linhas representam `cohort_month` e colunas representam `cohort_index`.
Ausência significa idade ainda não observável, não retenção zero. A célula deve
ser formatada como percentual; por exemplo, `0.127` equivale a `12,7%`.

O mês máximo recebe `is_incomplete_month = true` somente quando a data máxima
disponível não alcança o último dia desse mês. Na demonstração oficial, a janela
termina em 30/06/2025 e junho é completo. Meses observáveis sem compra são
materializados com zero; idades futuras permanecem ausentes.

## Retenção mensal versus acumulada

As duas métricas respondem perguntas diferentes:

- `retention_rate`: quantos clientes compraram exatamente no mês N;
- `cumulative_return_rate`: quantos já retornaram ao menos uma vez até N.

Não some retenções mensais. Receita acumulada pode ser calculada com uma janela
sobre `cohort_revenue`, mas não é uma coluna persistida na Gold atual.

## Validação

- cada cliente possui um único `cohort_month`;
- `cohort_index >= 0`;
- `active_customers <= cohort_size`;
- taxas ficam entre 0 e 1;
- `retention_rate = 1` no mês 0;
- `cumulative_returned_customers = 0` no mês 0;
- retorno acumulado é monotônico;
- receita exclui cancelados;
- meses não observáveis permanecem ausentes;
- células do mês máximo são sinalizadas como incompletas.

## Limitações

- A janela de 18 meses favorece cohorts antigos.
- Uma compra basta para classificar atividade mensal.
- Clientes que compraram antes da janela são tratados conforme o primeiro evento
  observável.
- O período do dashboard restringe meses de atividade e não recalcula
  `cohort_month`; filtros incompatíveis com o agregado são declarados.
- Não há campanha, canal de exposição ou grupo de controle.
- Cohorts recentes possuem menos idades comparáveis.
- Associação entre cohort e comportamento não demonstra causalidade.

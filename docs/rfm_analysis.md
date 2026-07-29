# Análise RFM

## Objetivo

RFM organiza clientes por três sinais históricos:

- **Recência:** dias desde a última compra válida.
- **Frequência:** pedidos não cancelados distintos.
- **Monetário:** receita líquida histórica, já descontados os cupons.

É uma segmentação descritiva para a demonstração. Não estima propensão, não
autoriza contato e não substitui uma política comercial.

## População e referência

Entram clientes com ao menos um pedido não cancelado. Por padrão,
`reference_date` é o dia seguinte à maior `purchase_timestamp` elegível, de modo
que a mesma seed não muda com o relógio do computador.

```text
recency_days  = reference_date - max(purchase_timestamp)
frequency     = count(distinct order_id)
monetary_value = sum(net_revenue)
average_ticket = monetary_value / frequency
```

## Pontuação

Cada dimensão recebe score de 1 a 5 a partir do ranking percentual:

```text
score = ceil(percent_rank * 5), limitado a 1..5
```

Para recência, a escala é invertida: menos dias recebe score maior.
Frequência e monetário crescem com o valor. Empates usam o ranking médio,
produzindo resultado determinístico; isso significa que nem todo score precisa
estar presente quando há muitos valores iguais.

## Segmentos

As regras são avaliadas nesta ordem:

| Segmento | Regra |
|---|---|
| Campeões | R ≥ 4, F ≥ 4 e M ≥ 4 |
| Clientes fiéis | R ≥ 3 e F ≥ 4 |
| Potenciais fiéis | R ≥ 4 e F em 2–3 |
| Novos clientes | R = 5 e F = 1 |
| Promissores | R ≥ 4 e F ≤ 2 |
| Precisam de atenção | R em 2–3 e F ≥ 3 |
| Em risco | R ≤ 2 e F ≥ 3 |
| Hibernando | R = 2 e F ≤ 2 |
| Perdidos | demais combinações |

Esses nomes e limites são convenções deste projeto, não um padrão universal.
Como as regras são ordenadas, a primeira condição satisfeita prevalece. Um
segmento possível pode ter zero clientes em uma fotografia; a execução oficial
possui sete segmentos observados e não gerou linhas para `Novos clientes` ou
`Promissores`.

## Saída

`gold_rfm` possui uma linha por cliente e os campos:

- `customer_key`, `customer_id`;
- `last_purchase`, `reference_date`;
- `frequency`, `monetary_value`, `average_ticket`, `recency_days`;
- `r_score`, `f_score`, `m_score`, `rfm_score`;
- `rfm_segment`;
- `customer_state`, `customer_city`, `geography_key`.

`rfm_score` concatena os três inteiros, por exemplo `545`. A tabela não persiste
ranking de receita nem timestamp de cálculo.

## Fluxo

```mermaid
flowchart LR
    O["fact_orders válidos"] --> A["Agregação por customer_key"]
    A --> R["Recência"]
    A --> F["Frequência"]
    A --> M["Monetário"]
    R --> Q["Ranking percentual 1–5"]
    F --> Q
    M --> Q
    Q --> S["Regras ordenadas"]
    S --> G["gold_rfm / vw_rfm_segments"]
```

## Leituras recomendadas

- clientes e receita por segmento;
- mediana de recência e frequência;
- clientes `Em risco` de maior valor;
- contribuição de `Hibernando` e `Perdidos`;
- concentração de receita dentro dos segmentos.

Downloads contêm somente identificadores fictícios, nunca contatos.

## Validação

- última compra anterior à referência;
- recência não negativa;
- frequência conta pedidos, não itens;
- monetário reconcilia com receita por cliente;
- scores inteiros entre 1 e 5;
- cada cliente aparece uma vez e recebe um segmento;
- soma dos segmentos reconcilia com `gold_customer_summary`;
- mesma seed e configuração geram o mesmo resultado.

## Limitações

- A janela de 18 meses trunca histórico.
- Quintis são relativos à fotografia.
- Frequência e valor são correlacionados.
- Muitos empates podem deixar scores/segmentos vazios.
- Não há consentimento, custo de contato, canal ou experimento.
- Os segmentos não demonstram impacto de campanha.

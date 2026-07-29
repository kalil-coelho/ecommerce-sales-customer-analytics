# Auditoria da página Experiência do cliente

## Resumo técnico

A inconsistência era de granularidade, não dos dados sintéticos. Os quatro cards
usavam `vw_delivery_performance` após `drop_duplicates(order_id)`, enquanto os
gráficos voltavam a agregar a view expandida por categoria e vendedor. Essa view
possuía 10.591 linhas com nota para 7.518 reviews válidas: 2.382 pedidos eram
repetidos, até quatro vezes.

A página passou a usar exclusivamente `vw_customer_experience_reviews`, no grão
de uma linha por `review_id` válido. Cards, gráficos, delta, tendência, tabela e
download recebem o mesmo frame filtrado e a mesma função central
`build_experience_analysis`.

## Fontes e fórmulas

| Componente | Fonte anterior | Fonte corrigida | Fórmula |
|---|---|---|---|
| Avaliação média | `vw_delivery_performance` deduplicada por pedido | `vw_customer_experience_reviews` | `SUM(review_score) / COUNT(review_score)` |
| Avaliações válidas | mesma fonte deduplicada | mesma view canônica | `COUNT(review_score)` |
| Avaliações negativas | notas `<= 2` na fonte deduplicada | mesma view canônica | `COUNT(review_score <= 2) / COUNT(review_score)` |
| Nota com atraso | fonte deduplicada filtrada por `is_late` | mesma view canônica | `SUM(review_score) / COUNT(review_score)` no grupo |
| Delta com atraso | média atrasada menos média geral | mesma função central | `3,087484 - 3,696595 = -0,609110` |
| Situação da entrega | `vw_delivery_performance` expandida | mesma view canônica | soma e contagem por `is_late` |
| Categoria | todas as categorias do pedido | categoria principal do pedido | soma e contagem por categoria principal |
| Tendência | `vw_delivery_performance` expandida | mesma view canônica | soma e contagem por mês de compra |

Uma avaliação válida é uma linha de `fact_reviews` com `review_score` preenchido.
Não há média simples de médias. Todas as médias derivam dos numeradores e
denominadores no grão de review.

## Regra de categoria principal

Para cada pedido, soma-se `fact_order_items.item_net_value` por categoria. A
categoria de maior valor líquido é selecionada; empates são resolvidos por
`category_key`. Cada review recebe exatamente uma categoria, inclusive
`Sem categoria` quando a dimensão não resolve. A mesma regra determinística é
usada para o vendedor principal. O pagamento principal é o de maior valor, com
desempate por `payment_key`.

## Reconciliação matemática

### Total e situação da entrega

| Indicador | Reviews | Soma das notas | Média | Fonte | Filtros | Granularidade |
|---|---:|---:|---:|---|---|---|
| Geral | 7.518 | 27.791 | 3,696595 | `vw_customer_experience_reviews` | globais aplicáveis | review |
| No prazo | 4.306 | 17.874 | 4,150952 | mesma | mesmos | review por situação |
| Com atraso | 3.212 | 9.917 | 3,087484 | mesma | mesmos | review por situação |
| Negativas (notas 1-2) | 7.518 denominador; 1.610 negativas | 27.791 | 21,4153% | mesma | mesmos | review |

Provas:

- contagem: `4.306 + 3.212 = 7.518`;
- soma: `17.874 + 9.917 = 27.791`;
- média ponderada:
  `(17.874 + 9.917) / (4.306 + 3.212) = 3,696595`;
- delta: `3,087484 - 3,696595 = -0,609110`, exibido como `-0,61`;
- nenhum `review_id` aparece mais de uma vez.

### Categoria principal

| Categoria principal | Reviews | Soma das notas | Média |
|---|---:|---:|---:|
| Cama, Mesa E Banho | 339 | 1.202 | 3,545723 |
| Instrumentos Musicais | 349 | 1.255 | 3,595989 |
| Jardim | 461 | 1.666 | 3,613883 |
| Ferramentas | 360 | 1.306 | 3,627778 |
| Moveis | 375 | 1.371 | 3,656000 |
| Moda | 332 | 1.215 | 3,659639 |
| Brinquedos | 349 | 1.278 | 3,661891 |
| Papelaria | 431 | 1.583 | 3,672854 |
| Pet Shop | 393 | 1.444 | 3,674300 |
| Telefonia | 330 | 1.216 | 3,684848 |
| Beleza E Saude | 481 | 1.784 | 3,708940 |
| Sem categoria | 110 | 408 | 3,709091 |
| Automotivo | 337 | 1.251 | 3,712166 |
| Casa E Decoracao | 476 | 1.771 | 3,720588 |
| Alimentos | 451 | 1.684 | 3,733925 |
| Relogios | 439 | 1.645 | 3,747153 |
| Eletronicos | 280 | 1.052 | 3,757143 |
| Informatica | 355 | 1.341 | 3,777465 |
| Esporte E Lazer | 246 | 934 | 3,796748 |
| Livros | 323 | 1.227 | 3,798762 |
| Bebes | 301 | 1.158 | 3,847176 |
| **Total / média ponderada** | **7.518** | **27.791** | **3,696595** |

As 21 categorias são mutuamente exclusivas e cobrem o universo completo.

## Antes e depois

| Cálculo | Antes | Depois |
|---|---:|---:|
| Card geral | 7.518; média 3,696595 | 7.518; média 3,696595 |
| Situação, linhas contabilizadas | 10.591 | 7.518 |
| No prazo | 6.098; média 4,152673 | 4.306; média 4,150952 |
| Com atraso | 4.493; média 3,078344 | 3.212; média 3,087484 |
| Categoria, menções somadas | 10.591 | 7.518 |
| Regra de categoria | todas as categorias do pedido | uma categoria principal |
| Eixo da nota | automático | fixo de 0 a 5 |

Os valores aparentes de aproximadamente 3,2/2,4 e categorias abaixo de 3,0 não
eram os dados calculados: antes da correção, as médias efetivamente enviadas ao
Plotly eram 4,152673/3,078344 e 3,589322-3,801489 por categoria. O gráfico não
exibia rótulos numéricos e usava escala automática. A escala agora é
explicitamente 0-5, eliminando a ambiguidade visual.

## Filtros

A view canônica contém data de compra, UF, região, canal, categoria principal,
vendedor principal, pagamento principal, status do pedido e segmento RFM. O
`filter_frames` aplica o mesmo `GlobalFilters` antes de
`build_experience_analysis`; portanto cards, gráficos, reconciliação, tabela e
download recebem o mesmo recorte. Dimensões ausentes em outras views não alteram
esta página.

## Validação executada

- pipeline completo: `RUN_20260728T153650_A81F6A27`, concluído;
- SQL: criação integral de `sql/views.sql` e presença da nova view confirmadas;
- qualidade: `validate` executado; as 17 quarentenas são anomalias sintéticas
  intencionais e duas notas inválidas permanecem nulas;
- Ruff: aprovado;
- testes: 209 aprovados;
- integridade: 7.518 linhas, 7.518 `review_id` distintos, zero duplicações;
- cobertura: zero nulos em `review_id`, `review_score`, `is_late` e categoria
  principal no universo canônico.

## Arquivos da correção

- `sql/schema.sql`
- `sql/views.sql`
- `src/ecommerce_analytics/dashboard/constants.py`
- `src/ecommerce_analytics/dashboard/experience.py`
- `src/ecommerce_analytics/dashboard/pages.py`
- `src/ecommerce_analytics/dashboard/components.py`
- `tests/unit/test_customer_experience.py`
- `tests/integration/test_full_pipeline_cli.py`
- `docs/CUSTOMER_EXPERIENCE_AUDIT.md`
- `docs/data_dictionary.md`
- `docs/kpi_dictionary.md`

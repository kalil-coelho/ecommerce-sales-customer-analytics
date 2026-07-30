# Auditoria transversal dos filtros

## Escopo e evidência

Auditoria realizada nas dez páginas do Streamlit, tendo como commit-base
`b767b0465b45a42ee7cee1d98faa5aa3963557a8` na branch `main`. O contrato foi
verificado contra o schema real do DuckDB, as funções centrais de filtragem, os
renderizadores, downloads e testes automatizados. Dados sintéticos, KPIs e
identidade visual não foram alterados.

O dashboard oferece dez filtros comerciais globais: período, UF, região,
categoria, subcategoria, vendedor, status do pedido, segmento RFM, tipo de
pagamento e canal. Qualidade possui sete controles locais: execução, período da
execução, quarentena, severidade, entidade, regra e status da regra.

Produto, situação da entrega e transportadora não são filtros disponíveis nesta
versão. Pipeline não expõe controles locais; apresenta a execução mais recente.

## Contrato transversal

- Período comercial usa `purchase_date` ou o mês derivado da compra, com início
  e fim inclusivos.
- Períodos completos de um mês comparam o mês civil anterior. Outras janelas
  comparam a janela imediatamente anterior, com a mesma duração.
- A comparação preserva UF, região, categoria, subcategoria, vendedor, status,
  RFM, pagamento e canal.
- Categoria, vendedor e pagamento no grão de pedido seguem as atribuições
  determinísticas de `vw_sales_overview`,
  `vw_operational_funnel_orders` e
  `vw_customer_experience_reviews`.
- `category_key = 0` é o membro desconhecido, exibido como `Sem categoria`;
  nunca significa “todas”.
- Uma incompatibilidade entre seleção e fonte é registrada em
  `DataFrame.attrs["unapplied_filters"]` e declarada pela interface com o nome
  da view. Não existe mais continuação silenciosa.
- Views técnicas não recebem filtros comerciais. Qualidade usa os sete filtros
  locais; Pipeline mantém seu universo de execução.
- Downloads recebem o mesmo DataFrame já filtrado usado pela tabela ou análise.

## Matriz por página e componente

“Aplicável parcial” significa que a seleção afeta somente as fontes que contêm a
dimensão e a interface identifica nominalmente as fontes incompatíveis.

| Página | Filtro | Componentes | Fonte e coluna | Grão | Aplicável | Comportamento esperado |
|---|---|---|---|---|---|---|
| Resumo executivo | Período, UF, região, categoria, vendedor, status, pagamento, canal | KPIs, tendência, alertas, categorias, download | `vw_sales_overview`; `purchase_date` e dimensões homônimas | pedido | Sim | Mesmo recorte nos cards, tendência e CSV |
| Resumo executivo | Subcategoria, RFM | Componentes comerciais | fontes sem as duas colunas | pedido | Parcial | Fonte incompatível declarada; nunca alegar aplicação |
| Resumo executivo | Avaliação e atraso | alertas | `vw_customer_experience_reviews.review_score`; `vw_sales_overview.is_late` | review/pedido | Sim para dimensões presentes | Uma review válida e um pedido por chave |
| Vendas | Período, UF, região, categoria, vendedor, status, pagamento, canal | KPIs, séries, composição, sazonalidade, tabela e download | `vw_sales_overview` | pedido | Sim | Contagem e receita reconciliadas ao pedido |
| Vendas | Subcategoria, RFM | todos | ausentes na view | pedido | Não | Incompatibilidade explícita |
| Clientes e RFM | Período, UF, região, RFM | KPIs, gráficos, tabela e download | `vw_customer_summary`; `first_order_date`/`last_order_date`; `vw_rfm_segments.reference_date` | cliente | Parcial | Data de referência declarada por fonte |
| Clientes e RFM | Categoria, subcategoria, vendedor, pagamento, canal, status | todos | ausentes das fontes de cliente | cliente | Não | Incompatibilidade explícita |
| Coortes e retenção | Período | heatmap, curvas, tabela e download | `vw_cohort_retention.cohort_month`/`activity_month` | coorte × mês | Sim | Recorte temporal da coorte |
| Coortes e retenção | dimensões comerciais | todos | ausentes da matriz de coorte | coorte × mês | Não | Incompatibilidade explícita; coorte não é expandida por join |
| Produtos e categorias | Categoria | KPIs, rankings, ABC, tabela e download | `vw_product_performance.category_name`; `vw_category_performance.category_name` | produto/categoria | Sim | Categoria principal dimensional |
| Produtos e categorias | demais filtros globais | todos | ausentes das views agregadas | produto/categoria | Não | Incompatibilidade explícita |
| Regiões e canais | Período, UF, região, categoria, vendedor, status, pagamento, canal | KPIs, gráficos, tabela e download | `vw_sales_overview` | pedido | Sim | Um pedido por linha |
| Regiões e canais | Subcategoria, RFM | todos | ausentes da view | pedido | Não | Incompatibilidade explícita |
| Operações e entregas | Período, UF, região, categoria, vendedor, status, pagamento, canal, RFM | funil e ciclo | `vw_operational_funnel_orders` | pedido | Sim | Funil monotônico e sem duplicação |
| Operações e entregas | Período, UF, região, categoria, vendedor, status, pagamento, canal | cancelamento/entrega | `vw_sales_overview` e `vw_operational_funnel_orders` | pedido | Sim | Base de pedido canônica |
| Operações e entregas | Devoluções | tabela e gráfico | `vw_return_analysis.return_date` e `purchase_date` | devolução | Parcial | Período comercial usa compra; retorno permanece no grão de devolução |
| Operações e entregas | Subcategoria | todos | ausente | — | Não | Incompatibilidade explícita |
| Experiência do cliente | Período, UF, região, categoria, vendedor, status, pagamento, canal, RFM | cards, situação da entrega, categoria, tabela e download | `vw_customer_experience_reviews`; `purchase_date` | review | Sim | `review_id` único após qualquer filtro |
| Experiência do cliente | Subcategoria | todos | ausente | review | Não | Incompatibilidade explícita |
| Qualidade dos dados | execução, período, severidade, entidade, regra, status, quarentena | cards, gráficos, tabelas e downloads | `fact_data_quality` e `vw_data_quality_occurrences`; `run_at`/`detected_at` | regra × execução / ocorrência | Sim | Mesma seleção local nas duas fontes |
| Qualidade dos dados | filtros comerciais globais | todos | não pertencem ao domínio técnico | — | Não | Declarados como não aplicáveis |
| Pipeline | execução mais recente | cards, estágios, histórico, tabela e download | `vw_pipeline_history`, `gold_pipeline_stages`; `started_at` | execução/estágio | Regra fixa | Último `run_id`, sem filtro comercial |
| Pipeline | filtros comerciais globais | todos | não pertencem ao domínio técnico | — | Não | Declarados como não aplicáveis |

## Fontes, datas e granularidades

| Fonte | Data de referência | Chave/grão auditado | Dimensões multivaloradas |
|---|---|---|---|
| `vw_sales_overview` | `purchase_date` | `order_id`, uma linha por pedido | categoria, vendedor e pagamento principais |
| `vw_operational_funnel_orders` | `purchase_date` | `order_id`, uma linha por pedido | mesmas atribuições canônicas do pedido |
| `vw_customer_experience_reviews` | `purchase_date` | `review_id`, uma linha por review válida | categoria, vendedor e pagamento principais |
| `vw_return_analysis` | compra no filtro global; `return_date` é atributo do evento | `return_id`, uma linha por devolução | produto/vendedor da linha devolvida |
| `vw_customer_summary` | primeira/última compra | `customer_id`, uma linha por cliente | não aplicável |
| `vw_rfm_segments` | `reference_date` | `customer_key`, uma linha por cliente | não aplicável |
| `vw_cohort_retention` | `cohort_month`/`activity_month` | coorte × idade mensal | não aplicável |
| `vw_product_performance` | sem data | `product_key`, uma linha por produto | categoria do produto |
| `fact_data_quality` | `run_at` | regra × execução | não aplicável |
| `vw_data_quality_occurrences` | `detected_at` | `occurrence_id`, uma linha por violação | não aplicável |
| `vw_pipeline_history` | `started_at` | `run_id`, uma linha por execução | não aplicável |
| `gold_pipeline_stages` | `started_at` | execução × estágio | não aplicável |

## Problemas encontrados e correções

### Importante — filtros silenciosamente ignorados

`apply_global_filters` verificava se a coluna existia e continuava sem filtrar
quando ela não existia. A função agora registra todas as seleções incompatíveis;
`app.py` mostra fonte e filtro ao usuário. As páginas técnicas são
explicitamente não aplicáveis aos filtros comerciais.

### Importante — comparação temporal perdia o período anterior

O frame era filtrado pela janela atual antes do cálculo, portanto a seleção de
um único mês removia o denominador anterior. O aplicativo agora produz um frame
anterior com janela equivalente e as mesmas seleções dimensionais. Resumo e
Vendas unem anterior e atual apenas para o cálculo comparativo.

### Importante — granularidade operacional e executiva

`vw_delivery_performance` possui 13.805 linhas para 11.998 pedidos porque opera
no detalhamento de vendedor/categoria. Usá-la diretamente poderia mudar pesos
após filtros. Alertas executivos e métricas operacionais passaram a usar
`vw_sales_overview` ou `vw_operational_funnel_orders`, ambos no grão de pedido.
Avaliações do resumo usam a fonte canônica de experiência, no grão de review.

### Limitações legítimas

- Views agregadas de produto, categoria, canal, coorte e desempenho de vendedor
  não contêm todas as dimensões globais. A aplicação é explicitamente marcada
  como incompatível; nenhuma ponte multivalorada foi criada para “simular” o
  filtro.
- Coortes usam sua referência temporal própria. Não houve alteração de regra de
  coorte.
- Devoluções permanecem no grão do evento; o período comercial continua
  baseado na compra.
- Produto, situação da entrega e transportadora não possuem widgets globais.

## Testes adicionados

O arquivo `tests/unit/test_dashboard_filters_audit.py` cobre:

- período, região, UF, categoria, vendedor, canal, pagamento, status e RFM
  individualmente, conciliando contagem e receita;
- combinações período + região, região + categoria, categoria + vendedor,
  canal + pagamento + status e combinação de quatro dimensões;
- combinação válida com zero registros, sem reutilização de estado;
- download idêntico ao DataFrame filtrado;
- incompatibilidade registrada, inclusive em fonte técnica;
- preservação de `review_id` único;
- `category_key = 0` tratado como categoria desconhecida;
- mês anterior e janela equivalente preservando filtros não temporais.

Os testes anteriores de funil, experiência, finanças, qualidade e dez
renderizadores continuam fazendo parte da regressão completa.

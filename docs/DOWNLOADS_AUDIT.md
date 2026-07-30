# Auditoria funcional dos downloads do dashboard

## Escopo e resultado

Foram auditados os 11 downloads existentes nas dez páginas. Nenhum download foi
criado. Todos recebem o mesmo DataFrame já filtrado usado pela análise ou tabela
correspondente. O comportamento vazio permanece consistente: o botão é
desabilitado, sem reutilizar dados de uma seleção anterior.

O contrato comum é CSV delimitado por ponto e vírgula (`;`), codificado como
UTF-8 com BOM (`UTF-8-SIG`). Valores monetários e percentuais permanecem
numéricos, sem `R$`, separador de milhar ou `%`. Datas são serializadas como
`YYYY-MM-DD`; timestamps como ISO até segundos, incluindo offset quando houver.
Nulos permanecem campos vazios.

## Inventário

| Página | Botão / arquivo | Fonte e DataFrame | Grão e chave | Filtros | Linhas padrão | Finalidade |
|---|---|---|---|---|---:|---|
| Resumo executivo | Baixar dados filtrados / `resumo_executivo_filtrado.csv` | `vw_sales_overview` (`sales`) | pedido / `order_id` | globais compatíveis | 11.998 | negócio |
| Vendas | Baixar pedidos criados filtrados / `vendas_filtradas.csv` | `vw_sales_overview` (`detail`) | pedido criado / `order_id` | globais compatíveis | 11.998 | negócio/analítica |
| Clientes e RFM | Baixar segmentação filtrada / `segmentacao_rfm_filtrada.csv` | `vw_rfm_segments` (`segment_export`) | cliente no retrato RFM atual / `customer_id` | período de referência, UF e RFM quando compatíveis | 5.779 | negócio/analítica |
| Coortes e retenção | Baixar dados filtrados / `coortes_retencao_filtradas.csv` | `vw_cohort_retention` (`cohorts`) | coorte × mês relativo / `cohort_month + month_number` | mês de atividade; incompatibilidades dimensionais declaradas | 171 | analítica |
| Produtos e categorias | Baixar desempenho completo de produtos / `produtos_categorias_filtrados.csv` | `vw_product_performance` (`product_source`) | produto agregado / `product_id` | globais compatíveis com a view | 400 | negócio/analítica |
| Regiões e canais | Baixar dados filtrados / `regioes_canais_filtrados.csv` | `vw_channel_performance` (`channels`) | canal agregado / `sales_channel` | globais compatíveis com a view | 4 | negócio |
| Operações e entregas | Baixar detalhe filtrado de entregas / `operacoes_entregas_filtradas.csv` | `vw_operational_funnel_orders`, somente `stage_delivered` (`delivery_source`) | pedido entregue / `order_id` | globais compatíveis | 9.780 | negócio/operacional |
| Experiência do cliente | Baixar dados filtrados / `experiencia_cliente_filtrada.csv` | `vw_customer_experience_reviews` (`source`) | avaliação válida / `review_id` | globais compatíveis | 7.518 | negócio/analítica |
| Qualidade dos dados | Baixar dados filtrados / `ocorrencias_qualidade_filtradas.csv` | `vw_data_quality_occurrences` (`filtered_occurrences`) | violação de regra / `occurrence_id` | run, período, quarentena, severidade, entidade e regra | 30.175 no run padrão | técnica |
| Qualidade dos dados | Baixar dados filtrados / `regras_qualidade_filtradas.csv` | `fact_data_quality` (`filtered_rules`) | run × regra / `run_id + rule_id` | run, período, severidade, regra e status | 110 no run padrão | técnica |
| Pipeline | Baixar histórico de execuções / `historico_pipeline.csv` | `vw_pipeline_history` (`history`) | execução / `run_id` | filtros globais não aplicáveis e declarados | 21 | técnica |

O Pipeline não oferece download de etapas. A tabela visível de etapas permanece
no grão `run_id + stage_name`; o único arquivo existente é explicitamente
identificado e posicionado junto ao histórico de execuções.

## Schema e campos internos

Arquivos de negócio preservam IDs naturais úteis para reconciliação, Power BI,
Python e SQL. Foram retiradas apenas chaves substitutas sem significado externo:

- `customer_key` da segmentação RFM;
- `product_key`/`category_key` do desempenho de produtos;
- `order_key`/`customer_key`/`seller_key` do detalhe operacional;
- `review_key` da experiência.

Arquivos técnicos preservam `run_id`, `occurrence_id`, `rule_id` e demais campos
de rastreabilidade. Nenhum arquivo contém caminhos absolutos, usuário do Windows,
tokens, credenciais ou connection strings.

## Reconciliações da execução de referência

| Universo | Prova |
|---|---:|
| Pedidos criados no download de vendas | 11.998 linhas = 11.998 `order_id` distintos |
| Receita reconhecida por pedido | soma = 1.864.728,80 |
| Clientes RFM | 5.779 linhas = 5.779 `customer_id` distintos |
| Produtos | 400 linhas = 400 `product_id` distintos; receita = 1.864.728,80 |
| Coortes | 18 coortes, 171 células observáveis; receita = 1.864.728,80 |
| Pedidos entregues | 9.780 linhas = 9.780 `order_id` distintos |
| Avaliações válidas | 7.518 linhas = 7.518 `review_id` distintos; soma 27.791; média 3,696594839 |
| Ocorrências do run atual | 30.175 linhas = 30.175 `occurrence_id`; 30.096 registros afetados |
| Regras do run atual | 110 linhas = 110 regras |
| Histórico do Pipeline | 21 linhas = 21 `run_id` distintos |
| Etapas atuais, sem download | 14 linhas = 14 pares `run_id + stage_name` |

O download de Vendas contém todos os 11.998 pedidos criados, e não apenas os
11.124 pedidos comerciais válidos. Essa escolha é intencional: permite analisar
os 874 cancelamentos no mesmo detalhe operacional. Os cancelados possuem
`valid_order_count = 0` e receita reconhecida igual a zero; por isso a soma do
arquivo continua reconciliando em 1.864.728,80 sem atribuir receita indevida.
Título, descrição e botão explicitam o universo de pedidos criados.

As 30.175 ocorrências não são chamadas de registros rejeitados. O arquivo
preserva `record_id` e `quarantined_flag` para distinguir violações, registros
afetados e quarentena.

## Coortes

O arquivo mantém a metodologia auditada: 18 coortes, M0 como base inicial,
meses futuros ausentes, meses observáveis sem retorno representados por zero e
`is_complete_month` explícito. A chave é `cohort_month + month_number`; não há
média simples de médias. A receita acumulada deve ser lida no último mês
observável de cada coorte, enquanto `cohort_revenue` pode ser somada entre as
células.

## Testes e severidades

Testes automatizados cobrem filtros combinados, correspondência entre o frame
visível e o CSV, chaves canônicas, encoding, delimitador, datas ISO, medidas
numéricas, nulos, arquivo vazio com cabeçalho no serializador, nomes portáteis,
campos internos e ausência de marcadores sensíveis.

- **BLOQUEADOR:** nenhum.
- **IMPORTANTE — corrigido:** chaves substitutas internas em quatro arquivos de
  negócio.
- **IMPORTANTE — corrigido:** download do histórico do Pipeline visualmente
  associado à tabela de etapas.
- **COSMÉTICA — corrigido:** rótulos ambíguos em Produtos, Operações e Pipeline.
- **OPCIONAL:** oferecer etapas do Pipeline ou quarentena em downloads próprios
  no futuro; não foram criados nesta auditoria.

O maior arquivo existente é o histórico acumulado de ocorrências de qualidade
quando o usuário seleciona esse escopo. Com o volume atual, CSV direto continua
adequado; não há justificativa para paginação ou compactação.

# Auditoria de nomenclaturas e universos analíticos

## Escopo

Auditoria semântica das dez páginas, na branch `main`, commit-base
`b767b0465b45a42ee7cee1d98faa5aa3963557a8`. Foram inventariados 64
cards/comparativos e todos os gráficos, alertas, subtítulos, tabelas e tooltips.
Não foram alterados dados, seed, filtros, SQL, modelo, layout ou fórmulas
reconciliadas.

“Filtros compatíveis” significa que cada filtro global só atua nas relações que
possuem a dimensão correspondente, conforme a auditoria de filtros preservada.

## Inventário completo

| Página | Indicador (título final) | Valor/fórmula | Numerador | Denominador | Universo e grão | Fonte | Filtros | Explicação |
|---|---|---|---|---|---|---|---|---|
| Resumo executivo | Receita reconhecida | `SUM(recognized_revenue)` | receita reconhecida | — | pedidos válidos; pedido | `vw_sales_overview` | compatíveis | caption financeiro |
| Resumo executivo | Pedidos comerciais válidos | `COUNT(DISTINCT order_id)` não cancelado | pedidos não cancelados | — | pedidos criados, excluindo cancelados; pedido | `vw_sales_overview` | compatíveis | diferencia do funil |
| Resumo executivo | Ticket médio | receita líquida / pedidos válidos | receita líquida | pedidos válidos | pedido válido | `vw_sales_overview` | compatíveis | dicionário |
| Resumo executivo | Lucro/margem reconhecidos | receita reconhecida - custo reconhecido; lucro / receita | lucro reconhecido | receita reconhecida | pedidos válidos; pedido | `vw_sales_overview` | compatíveis | título explícito |
| Resumo executivo | Clientes com pedidos válidos | clientes distintos | clientes | — | cliente com pedido não cancelado; cliente | `vw_customer_summary` | compatíveis | caption |
| Resumo executivo | Alertas operacionais/reviews | taxas canônicas abaixo | conforme taxa | conforme taxa | universo de cada domínio | views canônicas | compatíveis | mesmo nome dos cards |
| Vendas | Receita/lucro/margem reconhecidos | contrato financeiro reconhecido | medidas reconhecidas | receita reconhecida na margem | pedido válido | `vw_sales_overview` | compatíveis | caption |
| Vendas | Pedidos comerciais válidos | contagem distinta não cancelada | pedidos válidos | — | pedido | `vw_sales_overview` | compatíveis | título alterado |
| Vendas | Indicadores do último mês | dois últimos meses disponíveis | valor atual | mês anterior na variação | mês calendário | frame de comparação | dimensões não temporais | referência explícita |
| Vendas | Receita por categoria/região/pagamento | `SUM(recognized_revenue)` | receita reconhecida | — | dimensão principal do pedido | `vw_sales_overview` | compatíveis | eixo explícito |
| Vendas | Pedidos por parcelamento | pedidos válidos por faixa | pedidos | — | pedido válido | `vw_sales_overview` | compatíveis | eixo explícito |
| Clientes e RFM | Clientes com pedidos válidos | clientes distintos | clientes | — | cliente com pedido válido | `vw_customer_summary` | compatíveis | não é cadastro |
| Clientes e RFM | Taxa de clientes com recompra | clientes com 2+ pedidos / clientes com pedidos | clientes com recompra | clientes com pedidos válidos | fotografia histórica; cliente | `vw_customer_summary` | compatíveis | denominador explícito |
| Clientes e RFM | Clientes em segmentos de atenção | Em risco + Hibernando + Perdidos + Precisam de atenção | clientes nos quatro segmentos | — | fotografia RFM; cliente | `vw_customer_summary` | compatíveis | segmentos em caption |
| Clientes e RFM | Novos/recorrentes | classificação pela posição do pedido | pedidos por tipo | — | pedido válido | `vw_sales_overview` | compatíveis | pedido não é cliente |
| Clientes e RFM | LTV histórico demonstrativo | soma histórica da receita reconhecida | receita reconhecida | — | cliente | `vw_customer_summary` | compatíveis | não é previsão |
| Coortes e retenção | Tamanho da coorte | clientes na primeira compra válida | clientes | — | coorte; cliente | `vw_cohort_retention` | compatíveis | mês explícito |
| Coortes e retenção | Retenção/retorno acumulado | ativos ou retornados / tamanho da coorte | clientes ativos/retornados | tamanho da coorte | coorte por idade mensal | `vw_cohort_retention` | compatíveis | período disponível |
| Coortes e retenção | Receita por coorte | `SUM(recognized_revenue)` | receita reconhecida | — | coorte por idade | `vw_cohort_retention` | compatíveis | sem mudança metodológica |
| Produtos e categorias | Produtos distintos vendidos | `COUNT(DISTINCT product_id)` | produtos distintos | — | itens válidos; produto | `vw_product_performance` | compatíveis | distingue unidades |
| Produtos e categorias | Unidades vendidas | `SUM(quantity)` | unidades | — | item válido | `vw_product_performance` | compatíveis | não são linhas |
| Produtos e categorias | Receita/margem reconhecidas | soma por entidade; lucro / receita | reconhecidos | receita reconhecida na margem | item válido por entidade | views de produto/categoria | compatíveis | nomes canônicos |
| Produtos e categorias | Avaliação média | média ponderada pelo volume associado | notas ponderadas | volume associado | entidade do portfólio | views de desempenho | compatíveis | associativa |
| Regiões e canais | Canais com pedidos criados | canais distintos presentes | canais | — | pedidos criados; canal | `vw_sales_overview` | compatíveis | “ativo” removido |
| Regiões e canais | Regiões com pedidos criados | regiões distintas presentes | regiões | — | pedidos criados; região | `vw_sales_overview` | compatíveis | não é cobertura |
| Regiões e canais | Canal líder em receita reconhecida | maior soma reconhecida | receita reconhecida | — | pedidos válidos; canal | `vw_sales_overview` | compatíveis | critério explícito |
| Regiões e canais | Receita reconhecida por dimensão | soma reconhecida | receita reconhecida | — | pedido válido por dimensão | `vw_sales_overview` | compatíveis | eixo coerente |
| Operações e entregas | Prazo médio de entrega | `AVG(delivery_days)` | dias de entrega | entregues elegíveis | pedido entregue | `vw_operational_funnel_orders` | compatíveis | título alterado |
| Operações e entregas | Taxa de entregas no prazo | no prazo / entregues | pedidos no prazo | entregues com SLA | pedido entregue | mesma view | compatíveis | caption |
| Operações e entregas | Taxa de entregas atrasadas | atrasados / entregues | pedidos atrasados | entregues com SLA | pedido entregue | mesma view | compatíveis | caption |
| Operações e entregas | Taxa de cancelamento | cancelados / criados | cancelados | todos os pedidos criados | pedido | mesma view | compatíveis | caption |
| Operações e entregas | Frete médio por pedido entregue | frete / entregues | frete | pedidos entregues | pedido entregue | mesma view | compatíveis | denominador no título |
| Operações e entregas | Taxa de pedidos com devolução concluída | pedidos devolvidos concluídos / pedidos válidos | pedidos distintos devolvidos | pedidos comerciais válidos | pedido | `vw_return_analysis` + funil | compatíveis | status/grão explícitos |
| Operações e entregas | Valor reembolsado em devoluções concluídas | `SUM(refund_amount)` concluído | reembolso | — | solicitação por item concluída | `vw_return_analysis` | compatíveis | status explícito |
| Operações e entregas | Funil de todos os pedidos criados | contagem distinta por estágio | pedidos no estágio | anterior ou primeiro estágio | todos os criados; pedido | `vw_operational_funnel_orders` | mesmos do alerta | auditoria anterior preservada |
| Operações e entregas | Taxa de cancelamento por categoria | cancelados / pedidos da categoria | cancelados | pedidos criados da categoria | pedido/categoria principal | view de cancelamentos | compatíveis | “taxa” explícita |
| Experiência do cliente | Avaliação média geral | soma das notas / reviews válidas | soma das notas | reviews válidas | uma linha por `review_id` | `vw_customer_experience_reviews` | compatíveis | 7.518 na referência |
| Experiência do cliente | Avaliações válidas | nota preenchida e válida, deduplicada | reviews válidas | — | review | mesma view | compatíveis | universo canônico |
| Experiência do cliente | Avaliações negativas | notas 1-2 / reviews válidas | reviews negativas | reviews válidas | review | mesma view | compatíveis | denominador central |
| Experiência do cliente | Nota média com atraso | soma atrasada / reviews atrasadas | notas atrasadas | reviews atrasadas | review associada a entrega | mesma view | compatíveis | delta contra geral |
| Experiência do cliente | Médias por entrega/categoria | soma / contagem do grupo | notas do grupo | reviews do grupo | review; categoria principal | mesma view | compatíveis | grupos exclusivos |
| Qualidade dos dados | Regras executadas/aprovadas/reprovadas | contagem de regras por status | regras | executadas na taxa | regra por execução | `fact_data_quality` | locais | conceitos separados |
| Qualidade dos dados | Ocorrências | `COUNT(*)` | falhas registradas | — | ocorrência | fato de ocorrências | locais | não é registro |
| Qualidade dos dados | Registros únicos afetados | chaves distintas | registros | — | registro por entidade | fato de ocorrências | locais | não é ocorrência |
| Qualidade dos dados | Registros em quarentena | chaves distintas marcadas | registros | — | registro físico | fato de ocorrências | locais | não é regra |
| Qualidade dos dados | Histórico | medidas por `run_id` | medidas da execução | regras executadas na taxa | execução | view histórica canônica | histórico | separado do recorte atual |
| Pipeline | Última execução/status/duração/etapas | atributos da execução | atributo | — | execução/etapa | fatos de runs/stages | mais recente | status pt-BR |
| Pipeline | Linhas Raw processadas | `rows_processed` | entrada física Raw | — | execução | `fact_pipeline_runs` | mais recente | não soma etapas |
| Pipeline | Linhas rejeitadas | `rows_rejected` | linhas rejeitadas | — | execução | `fact_pipeline_runs` | mais recente | não é alerta |
| Pipeline | Volumes por etapa | entrada/saída/rejeição da etapa | linhas | — | etapa por execução | `fact_pipeline_stages` | mais recente | nulos preservados |
| Pipeline | Histórico de duração | `duration_seconds` por run | duração | — | execução | `fact_pipeline_runs` | últimas runs | eventos discretos |

## Títulos corrigidos

| Antes | Depois | Causa |
|---|---|---|
| Pedidos | Pedidos comerciais válidos | cancelados excluídos |
| Clientes | Clientes com pedidos válidos | não é cadastro completo |
| Clientes recorrentes | Taxa de clientes com recompra | percentual no grão de cliente |
| Clientes que pedem atenção | Clientes em segmentos de atenção | universo RFM explícito |
| Produtos vendidos | Produtos distintos vendidos | usa `DISTINCT product_id` |
| Unidades | Unidades vendidas | soma `quantity` |
| Canais ativos | Canais com pedidos criados | presença, não regra de atividade |
| Regiões atendidas | Regiões com pedidos criados | presença, não cobertura |
| Canal líder | Canal líder em receita reconhecida | critério financeiro |
| Prazo médio | Prazo médio de entrega | universo entregue |
| Entregue no prazo / Atrasos | Taxa de entregas no prazo / atrasadas | natureza percentual |
| Cancelamentos | Taxa de cancelamento | denominador em criados |
| Frete médio por pedido | Frete médio por pedido entregue | denominador real |
| Pedidos devolvidos | Taxa de pedidos com devolução concluída | taxa, status e grão |
| Valor reembolsado | Valor reembolsado em devoluções concluídas | status real |
| Cancelamento por categoria | Taxa de cancelamento por categoria | natureza percentual |
| Linhas processadas | Linhas Raw processadas | entrada física |
| Rejeitadas | Linhas rejeitadas | unidade explícita |

## Conclusão

As divergências encontradas eram semânticas, não numéricas. Funil e cancelamento
usam pedidos criados; KPIs comerciais usam não cancelados. Presença de canal e
região usa criados; liderança usa receita reconhecida. Produto distinto, linha
de item e unidade não são equivalentes. Devolução concluída está no numerador e
pedido válido no denominador. Review válida, pedido avaliado e review negativa
não são sinônimos. Regra, ocorrência, registro e quarentena continuam separados.
`rows_processed` é a entrada Raw e não uma soma de etapas.

Não foi encontrado erro de fórmula que justificasse mudar SQL, modelo ou dados.

# Case de portfólio

## Contexto

Este projeto responde, com dados inteiramente sintéticos:

> Como uma empresa de e-commerce pode entender vendas, clientes, eficiência
> operacional e experiência para tomar decisões melhores?

A demonstração combina engenharia e análise: geração determinística, ETL em
camadas, qualidade, modelo estrela, SQL, segmentações, dashboard e relatórios.
Nenhum resultado representa pessoa, empresa ou transação real.

## Desafio

Uma visão de e-commerce mistura grãos diferentes: pedido, item, pagamento,
avaliação e evento operacional. Somá-los sem contrato multiplica receita e
distorce taxas. Além disso, dados recebidos podem conter chaves duplicadas,
órfãos, datas impossíveis, valores inválidos e categorias inconsistentes.

O desafio foi construir uma demonstração local que:

- funcione sem credencial, banco externo ou internet em runtime;
- preserve Raw, produza Silver confiável e materialize Gold;
- mantenha a mesma definição entre Python, SQL, dashboard e Power BI;
- exponha defeitos e quarentena em vez de ocultá-los;
- permaneça pequena o suficiente para avaliação por recrutadores.

## Objetivos

1. medir vendas, margem, clientes e operação;
2. explicar retenção com RFM e cohorts;
3. analisar produto/categoria com ABC;
4. observar o funil criado → aprovado → enviado → entregue → avaliado;
5. relacionar atraso e satisfação sem alegar causalidade;
6. produzir evidência técnica reproduzível.

## Dados

Seed oficial: `20250723`.

| Entidade Raw | Linhas |
|---|---:|
| clientes | 6.002 |
| pedidos | 12.000 |
| itens | 16.968 |
| pagamentos | 12.408 |
| avaliações | 7.521 |
| devoluções | 714 |
| produtos | 400 |
| categorias | 20 |
| vendedores | 80 |
| geografias | 27 |
| **Total** | **56.140** |

O período vai de 2024-01-01 a 2025-06-30. IDs, nomes, localidades, preços,
custos e avaliações são fictícios.

## Arquitetura

```mermaid
flowchart LR
    G["Gerador sintético"] --> R["Raw CSV"]
    R --> Q["Qualidade + quarentena"]
    Q --> S["Silver Parquet"]
    S --> M["Modelo estrela"]
    M --> A["Gold"]
    A --> D["DuckDB + views"]
    D --> ST["Streamlit"]
    D --> E["CSV / XLSX / Power BI"]
```

O pipeline usa caminhos relativos e um único contrato de métricas. Tabelas Gold
evitam recalcular toda a lógica em cada interação do dashboard.

## Preparação

As transformações:

- normalizam nomes de colunas, textos, estados, categorias e status;
- convertem datas e valores monetários;
- validam identificadores;
- deduplicam PKs;
- rejeitam órfãos ou registros sem utilidade;
- calculam prazo, atraso, receita, devolução, reembolso, custo e margem;
- criam chaves substitutas e membro desconhecido;
- rateiam o cupom do pedido entre itens;
- classificam primeira compra e recorrência.

O rateio gera `item_coupon_discount`. Depois dele,
`SUM(fact_order_items.item_net_value)` reconcilia exatamente com
`SUM(fact_orders.net_revenue)` em pedidos válidos.

## Qualidade

Na execução final `RUN_20260728T140422_F04D3685`:

- 110 regras;
- 81 aprovadas e 29 com ocorrências;
- aprovação de 73,64%;
- 30.175 ocorrências no total;
- 43 ocorrências `error`/`critical`;
- 17 eventos de quarentena, correspondentes a 15 chaves distintas.

As ocorrências incluem sinais amplos de `info`/`warning`, como zeros esperados e
possíveis duplicidades; não são 30.175 linhas descartadas. Raw totalizou 56.140
linhas e Silver 56.125.

## Modelagem

O modelo estrela possui oito dimensões:

`dim_customer`, `dim_product`, `dim_category`, `dim_seller`, `dim_date`,
`dim_geography`, `dim_payment_type` e `dim_order_status`.

E seis fatos:

`fact_orders`, `fact_order_items`, `fact_payments`, `fact_reviews`,
`fact_pipeline_runs` e `fact_data_quality`.

Receita executiva vem de pedidos; produto, categoria e vendedor usam itens;
pagamento permanece transação; avaliação é pré-agregada antes de joins com
itens. Essa separação é o principal controle contra dupla contagem.

## Análise

A execução final materializou:

- 18 meses em `gold_monthly_kpis`;
- 5.779 clientes em RFM e resumo histórico;
- 171 células de cohort, com idades 0–17;
- ABC de 400 produtos, 21 membros de categoria e 5.999 clientes;
- 34.580 linhas do funil por mês, categoria, geografia e etapa;
- 21 views SQL para exploração, incluindo funil no grão de pedido, devoluções,
  canais, experiência canônica e históricos técnicos.

As taxas são armazenadas entre 0 e 1 e formatadas como percentuais somente na
apresentação.

## Dashboard

O Streamlit possui dez páginas:

1. Resumo executivo;
2. Vendas;
3. Clientes;
4. Cohorts e retenção;
5. Produtos e categorias;
6. Regiões e canais;
7. Operações e entregas;
8. Experiência do cliente;
9. Qualidade dos dados;
10. Pipeline.

Filtros globais cobrem período, estado/região, categoria, vendedor, canal,
status, segmento RFM e pagamento. Consultas usam DuckDB read-only, cache, estados vazios
tratados e downloads em CSV.

## Achados validados

### Resultado executivo

- receita bruta: **R$ 1.984.969,15**;
- receita líquida antes de devoluções: **R$ 1.915.902,51**;
- reembolsos concluídos: **R$ 51.173,71**;
- receita reconhecida: **R$ 1.864.728,80**;
- margem reconhecida: **R$ 719.593,51**, ou **38,59%**;
- 11.124 pedidos válidos e 20.090 unidades;
- ticket médio antes de devoluções: **R$ 172,23**;
- 5.779 clientes ativos; 2.715 com recompra, taxa **46,98%**.

### Vendas e concentração

- agosto de 2024 liderou a receita reconhecida mensal, com **R$ 111.692,49**;
- `Casa E Decoracao` liderou categorias com **R$ 124.402,27** de receita
  reconhecida;
- 15 categorias classe A concentraram **81,40%** da receita de categorias;
- os limites 80%/95% são convenções ajustáveis, não regra universal.

### Clientes

- 2.424 clientes estavam em `Em risco`, `Hibernando` ou `Perdidos`;
- esses segmentos representaram **R$ 447.467,76** de receita histórica;
- a fotografia observou sete dos nove segmentos possíveis.

### Operação e experiência

- cancelamento: **7,28%**;
- entre entregues, **57,23%** ficaram no prazo e **42,77%** atrasaram;
- prazo médio de entrega: **12,01 dias**;
- a maior perda absoluta do funil foi `Avaliado`, com 2.260 pedidos;
- nota média geral: **3,70/5**;
- nota média no prazo: **4,15**; atrasada: **3,09**.

A etapa de avaliação é opcional por natureza. Sua perda indica oportunidade de
investigar adesão, não necessariamente falha logística. A diferença de nota por
atraso é associação descritiva, não efeito causal.

## Recomendações

1. Monitorar atraso e nota juntos, começando por categorias/vendedores com
   volume suficiente e controlando região e mix.
2. Priorizar análise dos 2.444 clientes de risco pelo valor histórico e
   recência, sem tratar os rótulos RFM como decisão automática.
3. Investigar o convite e o tempo até a avaliação; separar pedidos ainda
   imaturos de falta real de feedback.
4. Acompanhar dependência da classe A e testar alternativas de sortimento sem
   sacrificar margem.
5. Manter bloqueios para chaves inválidas e datas impossíveis, e alertas para
   pagamentos ausentes, zeros e variações de volume.
6. Exigir a reconciliação pedido↔item após qualquer mudança em cupom, desconto
   ou margem.

## Limitações

- dados, custos e localidades são sintéticos;
- não há estoque, imposto, CAC, chargeback ou logística reversa;
- 18 meses truncam histórico e cohorts recentes;
- o mês máximo pode estar incompleto;
- LTV é histórico, não previsto;
- rankings não controlam todas as diferenças de mix;
- recomendações não foram testadas experimentalmente;
- o projeto demonstra um fluxo local, não operação de produção.

## Aprendizados

- o grão correto precede o KPI;
- qualidade precisa produzir evidência auditável;
- desconto de pedido deve ser alocado antes de analisar item;
- taxas precisam de escala e denominador explícitos;
- Gold reduz latência sem esconder a origem;
- uma narrativa responsável separa fato, interpretação e causalidade.

O detalhamento numérico está em
[`executive_report.md`](executive_report.md).

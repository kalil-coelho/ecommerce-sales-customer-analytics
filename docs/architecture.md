# Arquitetura

## Objetivo

O projeto implementa um fluxo analítico local e reproduzível para um e-commerce
brasileiro fictício. O modo oficial de demonstração usa somente dados sintéticos
determinísticos, não requer serviços externos e mantém geração, qualidade,
modelagem, análises, exportações e dashboard sob o mesmo contrato de métricas.

## Visão geral

```mermaid
flowchart LR
    A["Gerador sintético<br/>seed configurável"] --> R["Raw<br/>dados como recebidos"]
    O["Adaptador público opcional<br/>arquivos fornecidos pelo usuário"] -.-> R
    R --> V["Validação de schema<br/>e perfil de qualidade"]
    V --> Q["Quarentena<br/>registros críticos"]
    V --> S["Silver<br/>tipagem, normalização,<br/>deduplicação e enriquecimento"]
    S --> G["Gold<br/>dimensões, fatos,<br/>KPIs, RFM, cohorts, ABC e funil"]
    G --> D[("DuckDB")]
    D --> W["Views SQL"]
    W --> B["Dashboard Streamlit"]
    G --> E["CSV/XLSX para análise<br/>e Power BI"]
    D --> N["Notebook e consultas SQL"]
    V --> M["Métricas de qualidade"]
    M --> D
    P["Logs e histórico<br/>do pipeline"] --> D
```

## Camadas

| Camada | Responsabilidade | Pode conter problemas controlados? | Consumidores |
|---|---|---:|---|
| Raw | Preservar a entrada sem transformação analítica | Sim | validação e limpeza |
| Quarentena | Isolar registros que não podem seguir com segurança | Sim, com motivo | auditoria e correção |
| Silver | Normalizar texto, datas, moeda, chaves, status e duplicidades | Não críticos; exceções documentadas | modelagem dimensional |
| Gold | Entregar fatos, dimensões e agregados com grãos estáveis | Não | DuckDB, dashboard, SQL e exportações |

Arquivos gerados em execução não são fontes autoritativas do código. A regra de
negócio vive nos módulos Python, no schema SQL e nos dicionários versionados.

## Fluxo do pipeline

```mermaid
sequenceDiagram
    participant CLI
    participant Source as Geração/extração
    participant DQ as Qualidade
    participant Model as Modelagem
    participant DB as DuckDB
    participant Export as Exportações

    CLI->>Source: carregar configuração e iniciar run_id
    Source->>Source: gerar ou ler Raw
    Source->>DQ: validar schema, tipos e integridade
    DQ-->>Source: registros aprovados
    DQ-->>DQ: registrar regras e quarentena
    Source->>Model: construir Silver
    Model->>Model: dimensões, fatos e agregados Gold
    Model->>DB: transação de carga
    DB->>DB: criar/atualizar views
    DB->>Export: produzir arquivos derivados
    Export-->>CLI: status, volumes e duração
```

As etapas operacionais esperadas são:

1. carregar configuração e criar um identificador de execução;
2. gerar dados sintéticos ou ler o adaptador opcional;
3. validar presença e formato das colunas;
4. padronizar nomes, texto, estados, status, moedas e datas;
5. deduplicar e registrar a decisão aplicada;
6. executar regras de completude, validade, unicidade e integridade;
7. mover falhas críticas para quarentena;
8. enriquecer pedidos com prazo, atraso, receita, custo e margem;
9. criar dimensões e fatos com chaves substitutas;
10. calcular KPIs, RFM, cohorts, ABC e funil;
11. carregar o DuckDB dentro de uma transação;
12. criar as views e exportar arquivos;
13. registrar volumes, rejeições, avisos, status e duração.

## Componentes e fronteiras

| Componente | Papel | Regra de dependência |
|---|---|---|
| `generators/` | dados sintéticos com seed fixa | não consulta rede |
| `extractors/` | leitura local e adaptador opcional | ausência do dataset público não quebra a demo |
| `transformers/` | funções pequenas de limpeza e enriquecimento | não persiste dados diretamente |
| `quality/` | regras, severidade, quarentena e resultados | não altera silenciosamente registros críticos |
| `modeling/` | modelo estrela e tabelas Gold | respeita grãos documentados |
| `metrics/` e `analytics/` | KPIs, RFM, cohorts, ABC e funil | usa somente dados aprovados |
| `loaders/` | carga transacional e views DuckDB | rollback em falha de carga |
| `exports/` | CSV/XLSX/Power BI | saída derivada, nunca fonte principal |
| `dashboard/data.py` | consultas para aplicação | evita SQL duplicado no dashboard |
| `app.py` | apresentação e filtros | não reimplementa regras de negócio |

## Decisões arquiteturais

### DuckDB como padrão

DuckDB reduz o custo de instalação, funciona em Windows sem servidor e oferece
SQL analítico, funções de janela e leitura eficiente de arquivos locais. Um banco
externo não é necessário para executar a demonstração.

### Modelo estrela

O modelo separa eventos mensuráveis de seus contextos. Isso evita misturar o grão
de pedido, item, pagamento e avaliação e permite que cada KPI declare
explicitamente seu denominador.

### Métricas Gold e views

Agregados Gold são calculados uma vez durante o pipeline. Views fornecem uma
interface legível para exploração e dashboard. As definições canônicas estão em
[`kpi_dictionary.md`](kpi_dictionary.md); qualquer mudança deve ser aplicada em
Python, SQL, testes e visualizações no mesmo pull request.

### Falha controlada

- `info` e `warning`: registram evidência e permitem continuidade;
- `error`: pode rejeitar o registro afetado, conforme a regra;
- `critical`: impede que o registro inseguro avance e pode interromper a etapa;
- uma carga incompleta não deve substituir uma versão íntegra do banco;
- mensagens ao usuário indicam etapa, causa e ação corretiva sem expor dados.

## Adaptador Olist opcional

O modo oficial continua sendo sintético. O adaptador apenas lê CSVs colocados
manualmente em `data/olist/` ou em um diretório fornecido por configuração; ele
nunca baixa nem redistribui dados. Com `strict=False`, ausência ou conjunto
incompleto retorna somente as tabelas disponíveis e não quebra a demonstração.

| Tabela | Arquivo | Colunas esperadas |
|---|---|---|
| customers | `olist_customers_dataset.csv` | `customer_id`, `customer_unique_id`, `customer_zip_code_prefix`, `customer_city`, `customer_state` |
| orders | `olist_orders_dataset.csv` | `order_id`, `customer_id`, `order_status`, `order_purchase_timestamp`, `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, `order_estimated_delivery_date` |
| order_items | `olist_order_items_dataset.csv` | `order_id`, `order_item_id`, `product_id`, `seller_id`, `shipping_limit_date`, `price`, `freight_value` |
| products | `olist_products_dataset.csv` | `product_id`, `product_category_name`, `product_weight_g`, `product_length_cm`, `product_height_cm`, `product_width_cm` |
| categories | `product_category_name_translation.csv` | `product_category_name`, `product_category_name_english` |
| sellers | `olist_sellers_dataset.csv` | `seller_id`, `seller_zip_code_prefix`, `seller_city`, `seller_state` |
| payments | `olist_order_payments_dataset.csv` | `order_id`, `payment_sequential`, `payment_type`, `payment_installments`, `payment_value` |
| reviews | `olist_order_reviews_dataset.csv` | `review_id`, `order_id`, `review_score`, `review_creation_date`, `review_answer_timestamp` |
| geography | `olist_geolocation_dataset.csv` | `geolocation_zip_code_prefix`, `geolocation_lat`, `geolocation_lng`, `geolocation_city`, `geolocation_state` |

`validate_schema=True` produz erro claro para colunas ausentes; `strict=True`
exige o conjunto completo. O adaptador é uma fronteira de entrada, não uma
promessa de que o pipeline sintético aceite automaticamente toda variação de um
dataset externo sem mapeamento adicional.

## Reprodutibilidade e privacidade

- todos os identificadores, nomes e transações da demonstração são fictícios;
- a seed e os parâmetros de volume fazem parte da configuração;
- caminhos são resolvidos relativamente à raiz do projeto com `pathlib`;
- a execução não depende de credenciais, APIs pagas ou internet;
- arquivos de terceiros nunca são baixados nem distribuídos automaticamente;
- logs não registram linhas completas de clientes ou caminhos pessoais.

## Observabilidade

Cada etapa registra `run_id`, início, fim, status, linhas processadas e duração.
A execução consolidada registra linhas processadas e rejeitadas. Cada regra de qualidade registra regra, tabela,
coluna, severidade, ocorrências, percentual afetado, status, exemplos limitados e
o `run_id`. Consulte `vw_pipeline_history` e `vw_data_quality_summary`.

## Limitações deliberadas

- o projeto é uma demonstração local, não um orquestrador de produção;
- custos e margens são sintéticos e servem apenas para ilustrar análise;
- não há inventário, impostos, chargeback ou conciliação contábil;
- devoluções/reembolsos são sintéticos e não modelam logística reversa;
- o adaptador público é opcional e requer arquivos fornecidos legalmente pelo
  usuário;
- timestamps são tratados no calendário operacional documentado e não constituem
  uma solução global de fusos horários.

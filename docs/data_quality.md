# Qualidade dos dados

## Objetivo

A camada de qualidade torna defeitos controlados observáveis antes que Raw
alimente KPIs. Cada resultado possui identidade, severidade, contagem, proporção,
status, exemplos limitados e `run_id`.

## Severidades

| Severidade | Significado | Comportamento |
|---|---|---|
| `info` | diagnóstico ou monitoramento | registra; não interrompe |
| `warning` | desvio investigável | registra e continua |
| `error` | quebra de regra relevante | registra; corrige ou rejeita quando possível |
| `critical` | risco de identidade/integridade | rejeita registros afetados; falha apenas se não houver tratamento seguro |

O status persistido é `passed` quando `occurrence_count = 0` e `failed` quando
há ocorrência. Status e severidade são conceitos distintos.

## Contrato do resultado

Grão de `fact_data_quality`: regra × tabela/coluna × execução.

| Campo | Regra |
|---|---|
| `data_quality_key` | chave substituta |
| `rule_id` | código estável |
| `rule_name` | nome legível |
| `description` | expectativa validada |
| `table_name`, `column_name` | objeto avaliado |
| `severity` | `info`, `warning`, `error` ou `critical` |
| `occurrence_count` | quantidade de ocorrências |
| `affected_pct` | ocorrências/linhas avaliadas, escala 0–1 |
| `status` | `passed` ou `failed` |
| `run_at` | instante da regra |
| `examples` | JSON limitado e sanitizado |
| `run_id` | execução |

O detalhe canônico fica em `fact_data_quality_occurrences`, no grão de uma
violação por registro físico e regra. `vw_data_quality_run_summary` reconcilia
ambos os grãos sem tratar ocorrências como registros únicos.

## Catálogo implementado

São executadas 110 regras por run no volume oficial.

### Schema e identidade

- `DQ_SCHEMA_<TABLE>`: colunas obrigatórias por tabela.
- `DQ_NULL_PK_<TABLE>`: chave primária vazia.
- `DQ_DUP_PK_<TABLE>`: chave primária duplicada.
- `DQ_EXACT_DUP_<TABLE>`: linha exatamente duplicada.
- `DQ_POSSIBLE_CUSTOMER_DUPLICATE`: possível duplicidade analítica de cliente.

As famílias são aplicadas a `categories`, `customers`, `geography`, `orders`,
`order_items`, `payments`, `products`, `reviews`, `returns` e `sellers` quando
aplicável.

### Integridade referencial

- `DQ_ORDER_CUSTOMER_ORPHAN`;
- `DQ_ORDER_ITEMS_ORDER_ORPHAN`;
- `DQ_ITEM_PRODUCT_ORPHAN`;
- `DQ_ITEM_SELLER_ORPHAN`;
- `DQ_PAYMENTS_ORDER_ORPHAN`;
- `DQ_REVIEWS_ORDER_ORPHAN`;
- `DQ_RETURNS_ORDER_ORPHAN`;
- `DQ_ORDER_WITHOUT_PAYMENT`;
- `DQ_DIM_CATEGORY_UNKNOWN`.

### Tipos, valores e datas

- `DQ_TYPE_<TABLE>_<COLUMN>` e `DQ_NEG_<TABLE>_<COLUMN>` para monetários,
  quantidade e parcelas;
- `DQ_ZERO_<TABLE>_<COLUMN>` para zeros que precisam ser distinguidos de erro;
- `DQ_DATE_ORDERS_<COLUMN>` para conversão dos marcos temporais;
- `DQ_DELIVERY_BEFORE_PURCHASE`;
- devolução antes da entrega, quantidade devolvida acima do item e reembolso
  acima do valor líquido;
- `DQ_REVIEW_SCORE_RANGE`;
- `DQ_UNKNOWN_ORDER_STATUS`;
- `DQ_PRODUCT_MISSING_CATEGORY`;
- `DQ_ABNORMAL_ITEM_QUANTITY`;
- `DQ_ORDER_TOTAL_MISMATCH`;
- `DQ_UNEXPECTED_DAILY_VOLUME`;
- `DQ_UNUSABLE_RECORDS`.

Os IDs completos, descrições e exemplos executados ficam em
`fact_data_quality`, `data_quality_results` e
`outputs/reports/data_quality_results.csv`.

## Ciclo

```mermaid
flowchart LR
    R["Raw"] --> S["Schema, tipos e identidade"]
    S --> Q["110 regras identificáveis"]
    Q --> C["Limpeza e normalização"]
    C --> I["Integridade e enriquecimento"]
    I --> V["Silver válido"]
    Q --> X["Resultados por run_id"]
    C --> Z["Quarentena"]
    V --> G["Gold / DuckDB"]
    X --> G
    Z --> G
```

Avisos não interrompem. Erros são registrados. Registros críticos são rejeitados
quando existe um tratamento determinístico; o restante continua para preservar
a demonstração.

## Quarentena

Grão: evento de rejeição.

| Campo | Uso |
|---|---|
| `source_table` | origem |
| `reason` | motivo padronizado |
| `record_key` | chave sintética sanitizada |
| `raw_example` | amostra JSON limitada |

Uma chave pode aparecer mais de uma vez se violar mais de uma regra. Portanto:

- `COUNT(*)` mede eventos de quarentena;
- `COUNT(DISTINCT source_table || record_key)` mede chaves distintas;
- queda Raw→Silver mede linhas efetivamente removidas.

As três contagens não são obrigadas a ser iguais.

## Exportações e escopo temporal

- `data_quality_results.csv`: fotografia das regras da última execução;
- `data_quality_report.xlsx`, aba `Regras`: a mesma fotografia, com `run_id`;
- aba `Resumo`: agrega somente as 110 regras dessa execução;
- aba `Quarentena`: fotografia da mesma execução;
- `quarantine.csv`: fotografia da última execução;
- `fact_data_quality`: histórico no DuckDB;
- dashboard: execução mais recente por padrão.

O histórico completo permanece no DuckDB e no CSV `fact_data_quality.csv`
destinado ao Power BI. O relatório XLSX combina apenas artefatos do mesmo
`run_id`, evitando misturar histórico de regras com a quarentena corrente.

## Fotografia oficial validada

Execução `RUN_20260728T182027_7E1027C1`:

- 110 regras;
- 81 `passed` e 29 `failed`;
- taxa de aprovação `0,736364` = 73,64%;
- 30.175 ocorrências;
- 30.096 registros físicos afetados;
- 62 registros físicos com múltiplas ocorrências;
- 43 ocorrências `error`/`critical`;
- 17 registros físicos em quarentena;
- 15 chaves de negócio na quarentena.

| Severidade | Regras | Falhas | Ocorrências |
|---|---:|---:|---:|
| `critical` | 31 | 4 | 11 |
| `error` | 45 | 13 | 32 |
| `info` | 2 | 2 | 6.040 |
| `warning` | 32 | 10 | 24.092 |

Contagens altas em `info` e `warning` incluem heurísticas deliberadamente
amplas, como possíveis duplicidades e valores zero; não equivalem a 30.175
linhas inutilizáveis.

A reconciliação completa, incluindo fontes, filtros, histórico e downloads, está
em [`DATA_QUALITY_PAGE_AUDIT.md`](DATA_QUALITY_PAGE_AUDIT.md).

## Validação da camada

- todos os `rule_id` são únicos dentro de um run;
- `affected_pct` fica entre 0 e 1;
- exemplos têm limite e não contêm PII;
- regras aprovadas têm zero ocorrência;
- a soma por severidade reconcilia com o run;
- quarentena é exportada e carregada;
- a camada Gold não consome diretamente Raw;
- a reconciliação de receita pós-rateio de cupom é testada separadamente.

## Leitura responsável

O pipeline terminar com `success` significa que os defeitos foram
identificados e tratados conforme a política; não significa ausência de
ocorrências. Leia sempre status da execução, severidade, quarentena e definição
do KPI em conjunto.

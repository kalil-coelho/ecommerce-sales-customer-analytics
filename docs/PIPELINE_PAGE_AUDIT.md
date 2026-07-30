# Auditoria funcional da página Pipeline

## Resultado

A área “execução atual” usa `fact_pipeline_runs` por meio de
`vw_pipeline_history`, no grão de uma linha por `run_id`, e
`gold_pipeline_stages`, no grão de uma linha por `run_id × stage_name`.

A seleção atual é determinística por `started_at` e, em empate, `run_id`.
Resumo, cards, duração, volumes, status e etapas ficam vinculados ao mesmo
`run_id`; a ausência de etapas desse run não autoriza usar etapas de outro.

## Inventário

| Elemento | Fonte/campo | Fórmula/grão | Unidade e significado |
|---|---|---|---|
| Última execução | `vw_pipeline_history.started_at` | timestamp do run selecionado | data/hora pt-BR |
| Run atual | `run_id` | identificador do mesmo resumo e etapas | ID técnico, exibido em caption |
| Status | `fact_pipeline_runs.status` | valor persistido, sem inferência | Concluído/Falhou/Em execução/Parcial |
| Duração | `finished_at - started_at` | execução | segundos, formatados |
| Etapas | `COUNT(DISTINCT stage_name)` | etapas do run atual | quantidade |
| Linhas Raw processadas | `fact_pipeline_runs.rows_processed` | soma das linhas físicas das dez tabelas Raw | linhas de entrada, inclui as posteriormente rejeitadas |
| Linhas rejeitadas | `fact_pipeline_runs.rows_rejected` | `len(clean_result.quarantine)` | registros físicos enviados à quarentena |
| Duração por etapa | `gold_pipeline_stages.duration_seconds` | etapa | segundos |
| Soma das etapas | soma das durações não nulas | run | segundos |
| Overhead | duração total - soma das etapas | run | orquestração entre/fora das etapas |
| Volume por etapa | `rows_processed` do `StageTracker` | retorno próprio da função da etapa | volume reportado, com grãos heterogêneos |
| Tabela de etapas | todas as colunas do Gold atual | uma linha por etapa | nomes/valores localizados na apresentação |
| Histórico | `vw_pipeline_history` | uma linha por run, últimas 15 | auditoria histórica preservada |

## Execução de referência

```text
run_id: RUN_20260730T141925_EF1D3CFC
início: 30/07/2026 11:19:25
fim: 30/07/2026 11:19:55
status: success → Concluído
duração total: 30,200625 s
soma das 14 etapas: 29,7217 s
overhead: 0,478925 s
linhas Raw: 56.140
linhas rejeitadas/quarentena: 17
```

`duration_seconds` persistido é 30,2006 s e reconcilia com a diferença entre
timestamps com erro apenas de arredondamento de 0,000025 s.

## Etapas e ordem

| Ordem | `stage_name` | Apresentação | Função/volume reportado |
|---:|---|---|---|
| 1 | `generate_demo` | Geração dos dados sintéticos | linhas físicas geradas nas dez tabelas Raw |
| 2 | `clean_silver` | Transformação Silver | soma das linhas produzidas nas tabelas Silver |
| 3 | `validate_quality` | Validação de qualidade | linhas dos dois DataFrames retornados: regras e ocorrências |
| 4 | `write_silver` | Gravação da camada Silver | função sem retorno tabular; volume 0 |
| 5 | `build_star_model` | Construção do modelo dimensional | soma das linhas das tabelas do modelo |
| 6 | `build_analytics` | Construção das análises | soma das linhas das tabelas analíticas |
| 7 | `write_gold` | Gravação da camada Gold | função sem retorno tabular; volume 0 |
| 8 | `create_schema` | Criação do schema | função sem retorno tabular; volume 0 |
| 9 | `load_duckdb` | Carga no DuckDB | função sem retorno tabular; volume 0 |
| 10 | `create_views` | Criação das views | função sem retorno tabular; volume 0 |
| 11 | `export_outputs` | Geração das exportações | dicionário de caminhos, sem linhas tabulares; volume 0 |
| 12 | `write_executive_report` | Geração do relatório executivo | função sem retorno tabular; volume 0 |
| 13 | `write_insights_report` | Geração do relatório de insights | função sem retorno tabular; volume 0 |
| 14 | `write_executive_summary` | Geração do resumo executivo | função sem retorno tabular; volume 0 |

Na ausência de `stage_order`, a ordem usa `started_at` e `stage_name` como
desempate determinístico. Se `stage_order` existir, ele prevalece. O gráfico
usa “Volume reportado”, pois os valores não possuem um único grão comparável.
Nulos permanecem nulos; zero persistido significa que a função não retornou
objeto tabular contabilizável.

## Raw e rejeições

As dez fontes Raw da execução oficial são:

| Tabela | Linhas |
|---|---:|
| categories | 20 |
| customers | 6.002 |
| geography | 27 |
| order_items | 16.968 |
| orders | 12.000 |
| payments | 12.408 |
| products | 400 |
| returns | 714 |
| reviews | 7.521 |
| sellers | 80 |
| Total | 56.140 |

`rows_processed` é essa soma de entrada, antes da limpeza. Portanto inclui os
17 registros posteriormente rejeitados. `rows_rejected` é
`len(clean_result.quarantine)` e reconcilia 17 = 17.

Não representa regras reprovadas, ocorrências de qualidade nem chaves distintas
afetadas. Esses conceitos permanecem exclusivos da página Qualidade dos dados.

## Status e execuções incompletas

O dashboard não infere sucesso pela presença de dados. Ele apresenta o valor
persistido:

- `success` → Concluído;
- `failed` → Falhou;
- `running` → Em execução;
- `partial` → Parcial.

Sem `finished_at`, a duração total e o overhead ficam ausentes. Etapas sem
duração ou volume também permanecem ausentes. Sem run, a página apresenta o
estado vazio.

O ciclo de vida agora materializa `running` no início e substitui a mesma linha
por `failed` quando uma exceção alcança o orquestrador. O caminho normal continua
substituindo-a pelo resumo `success` produzido ao final. Assim, a página consegue
observar as três situações sem inferir status pela presença de dados. As etapas
detalhadas continuam sendo carregadas em lote no encerramento bem-sucedido; uma
falha antecipada pode, portanto, ter resumo de execução sem etapas persistidas.

## Histórico

A regressão confirmou o contrato já auditado: uma linha por `run_id`, últimas
15 execuções, barras discretas, eixo categórico temporal, ordenação por timestamp
e `run_id`, e timestamps completos no tooltip.

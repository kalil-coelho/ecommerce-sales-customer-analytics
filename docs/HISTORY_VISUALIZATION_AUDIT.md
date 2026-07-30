# Auditoria das visualizações históricas

## Escopo

Auditoria funcional exclusiva dos históricos das páginas Qualidade dos dados e
Pipeline. Foram preservados métricas, dados sintéticos, filtros comerciais,
regras de negócio, modelo dimensional, páginas e identidade visual.

Commit-base: `b767b0465b45a42ee7cee1d98faa5aa3963557a8`, branch `main`.

## Fontes e grãos

| Histórico | Fonte | Grão e chave | Timestamp | Medidas |
|---|---|---|---|---|
| Qualidade | `vw_data_quality_run_summary` | uma linha por `run_id` | `executed_at` | regras executadas/aprovadas/reprovadas, ocorrências, registros únicos afetados, quarentenas, taxa de aprovação e status |
| Pipeline | `vw_pipeline_history` | uma linha por `run_id` | `started_at` / `ended_at` | duração, status, linhas lidas/processadas/rejeitadas |
| Etapas atuais | `gold_pipeline_stages` | uma linha por `run_id` × `stage_name` | `started_at` / `finished_at` | duração e linhas processadas por etapa |
| Detalhe de qualidade | `fact_data_quality` | regra × execução | `run_at` | status, severidade e ocorrências agregadas da regra |
| Ocorrências | `vw_data_quality_occurrences` | uma linha por `occurrence_id` | `detected_at` | registro afetado, regra, severidade e quarentena |

Na evidência anterior à execução final havia 19 execuções nas duas views
históricas, sem `run_id` duplicado. Também não havia duplicação de etapa no run
atual.

## Problemas anteriores

### Qualidade

O histórico era reconstruído com `quality_history(filtered_rules,
filtered_occurrences)`. Quando “Última execução” estava selecionada, a série
histórica continha apenas essa execução. Filtros de severidade, regra e
quarentena também podiam alterar retroativamente o significado do histórico.

Ocorrências, registros afetados e quarentenas compartilhavam um mesmo gráfico,
apesar de ordens de grandeza distintas.

### Pipeline

O histórico era novamente agrupado por `run_id` na camada do gráfico. Essa
agregação poderia ocultar duplicações da fonte. Uma linha contínua conectava
eventos discretos, e o eixo temporal compartilhado formatava apenas mês/ano,
produzindo rótulos repetidos para execuções do mesmo mês.

O card de rejeições ainda exibia “alertas” como texto secundário, misturando
conceitos diferentes.

## Solução

O módulo `dashboard/history.py` centraliza:

- limite visual `HISTORY_DISPLAY_LIMIT = 15`;
- validação de uma observação por `run_id`;
- validação de uma etapa por `run_id` × `stage_name`;
- conversão temporal somente após os cálculos;
- ordenação cronológica por timestamp real;
- rótulo compacto `dd/mm HH:MM`;
- timestamp completo de tooltip `dd/mm/aaaa HH:MM:SS`;
- status traduzido e duração legível;
- tooltips reconciliados.

Duplicações não são somadas no gráfico. Elas geram `HistoryDataError`, tornando a
violação do grão explícita para desenvolvimento e correção na origem.

## Visualizações finais

### Qualidade

A execução atual continua calculada exclusivamente pelo recorte dos filtros
locais. O histórico é uma seção independente, alimentada pela view canônica no
grão de execução.

São usados três visuais discretos:

1. ocorrências por execução;
2. registros únicos afetados e registros em quarentena;
3. taxa de regras aprovadas.

O tooltip de Qualidade contém:

- execução;
- início;
- regras executadas;
- regras reprovadas;
- ocorrências;
- registros afetados;
- quarentenas;
- taxa de aprovação;
- status.

### Pipeline

O histórico de duração usa barras, uma por execução. O eixo é categórico,
cronológico e identificado por dia e horário. O tooltip contém:

- execução;
- início;
- duração;
- status;
- etapas, quando disponíveis;
- linhas processadas;
- rejeições.

O card “Linhas rejeitadas” não usa alertas como delta ou texto secundário.

## Duração e volume por etapa

As etapas são limitadas ao `run_id` atual e validadas contra duplicação. A
ordenação do gráfico de duração é crescente para facilitar a identificação das
etapas mais custosas.

A soma das durações das etapas é exibida ao lado da duração total. Diferenças
podem decorrer de orquestração, operações fora das etapas medidas ou overhead;
nenhuma igualdade é forçada.

“Linhas” representa entradas, saídas ou rejeições próprias de cada etapa. Esses
volumes não são necessariamente aditivos ou comparáveis entre etapas. Valores
ausentes permanecem ausentes; não são convertidos em zero.

## Limite e ordenação

- A base mantém todo o histórico.
- A interface mostra as 15 execuções mais recentes.
- A seleção ocorre depois da ordenação temporal.
- Nos gráficos, o mais antigo do recorte aparece à esquerda.
- O total disponível e o total exibido são informados na página.

## Estados sem histórico

- Nenhuma execução: mensagem neutra, sem gráfico residual.
- Uma execução: uma barra isolada, sem sugerir tendência.
- Duração ausente: permanece nula e é exibida como `—` no tooltip.
- Timestamp ausente: ordenado antes dos timestamps válidos e rotulado como “Sem
  horário”.
- Duplicação de execução ou etapa: erro controlado, sem agregação silenciosa.

## Testes

`tests/unit/test_dashboard_history.py` cobre:

- uma observação por `run_id`;
- ordem cronológica;
- últimas 15 execuções;
- eixo com dia e hora;
- timestamp completo;
- tooltips de Qualidade e Pipeline;
- status traduzido;
- ausência e única execução;
- duração nula;
- ocorrências, registros afetados e quarentenas;
- execução atual das etapas;
- ausência de duplicação de etapa;
- rejeição explícita de fontes duplicadas.

Os testes existentes preservam `occurrence_id` único, cards atuais de Qualidade,
semântica visual, filtros e o smoke test das dez páginas.

# Auditoria da página Qualidade dos dados

## Resultado

A divergência era semântica e de granularidade, não uma falha nos dados
sintéticos. A página somava violações das regras e apresentava o total como se
fosse uma quantidade de registros. Além disso, o histórico agrupava pelo instante
individual de cada regra e o download exportava um universo diferente do
detalhamento exibido.

Na execução `RUN_20260728T182027_7E1027C1`, os números reconciliados são:

| Medida | Valor | Denominador ou grão |
|---|---:|---|
| Regras executadas | 110 | uma regra por execução |
| Regras aprovadas | 81 | `occurrence_count = 0` |
| Regras reprovadas | 29 | `occurrence_count > 0` |
| Taxa de aprovação | 73,64% | 81 / 110 |
| Ocorrências | 30.175 | uma violação de uma regra em um registro |
| Registros físicos afetados | 30.096 | `COUNT(DISTINCT entity, record_id)` |
| Registros com múltiplas ocorrências | 62 | registros com mais de uma violação |
| Registros físicos em quarentena | 17 | registros rejeitados |
| Chaves de negócio em quarentena | 15 | duas chaves aparecem em duas linhas físicas distintas |

Assim, 30.175 não significa 30.175 linhas rejeitadas. Há 30.096 registros físicos
afetados, a maioria apenas sinalizada, e 17 registros físicos bloqueados.

## Fontes e granularidade

| Elemento da página | Fonte canônica | Grão | Cálculo |
|---|---|---|---|
| Status da execução | `fact_pipeline_runs` | uma execução | último `run_id` selecionado |
| Regras, aprovação e reprovação | `fact_data_quality` | regra × execução | contagem por `status` |
| Ocorrências | `vw_data_quality_occurrences` | ocorrência × registro × regra | `COUNT(*)` |
| Registros únicos | `vw_data_quality_occurrences` | registro físico | entidade + chave + fingerprint |
| Quarentena | `vw_data_quality_occurrences` | registro físico rejeitado | `COUNT(DISTINCT ...) FILTER (quarantined_flag)` |
| Resumo por execução | `vw_data_quality_run_summary` | uma execução | reconciliação das fontes anteriores |
| Histórico | `vw_data_quality_run_summary` | uma barra por execução | data/hora e `run_id` explícitos |

`fact_data_quality_occurrences` é a fonte física do detalhe. A view de mesmo
domínio preserva uma linha por ocorrência e expõe `occurrence_id`, `run_id`,
regra, severidade, entidade, registro físico, coluna, valor observado, mensagem,
ação, sinalização de quarentena e instante de detecção.

## Definições

- **Regra executada:** uma linha de `fact_data_quality` no `run_id`.
- **Regra aprovada:** regra cuja contagem de ocorrências é zero.
- **Regra reprovada:** regra com uma ou mais ocorrências.
- **Taxa de aprovação:** regras aprovadas / regras executadas. Não mede qualidade
  de linhas e não é ponderada por ocorrências.
- **Ocorrência:** uma violação de uma regra associada a um registro físico.
- **Registro afetado:** registro físico com pelo menos uma ocorrência.
- **Registro com múltiplas ocorrências:** registro físico associado a mais de uma
  ocorrência no recorte.
- **Quarentena:** registro físico rejeitado pela limpeza determinística.

O identificador físico combina a chave de negócio com um fingerprint
determinístico do conteúdo. Isso separa corretamente duas linhas diferentes que
compartilham a mesma chave. Por isso a quarentena tem 17 registros físicos e 15
chaves de negócio.

## Severidade e ação

| Severidade | Significado | Comportamento atual |
|---|---|---|
| `info` | observação diagnóstica | sinaliza e continua |
| `warning` | desvio investigável | sinaliza e continua |
| `error` | violação relevante | sinaliza; rejeita quando a limpeza a classifica como inutilizável |
| `critical` | risco de integridade | sinaliza; rejeita quando há tratamento seguro |

Severidade, status da regra, ação e status da execução são eixos independentes.
Uma execução pode terminar com sucesso contendo regras reprovadas: sucesso indica
que o pipeline tratou as condições conforme o contrato, não que não houve
violações. A quarentena é determinada pelos predicados de limpeza, e não apenas
pelo rótulo de severidade.

## Filtros e downloads

Os filtros de execução, período, severidade, entidade, regra, status e quarentena
são aplicados pela função central `filter_quality_frames` tanto ao resumo quanto
aos gráficos, tabelas e arquivos baixados. O padrão é a última execução. O modo
histórico acumulado e uma execução específica são escolhas explícitas.

Há dois downloads independentes e coerentes com o recorte visível:

- detalhe de ocorrências, no grão canônico;
- resumo de regras, com contagem e status.

O histórico anterior à introdução da fonte canônica mantém o resumo de regras,
mas não inventa ocorrências retroativas; o detalhe canônico começa nas execuções
que persistiram `fact_data_quality_occurrences`.

## Reconciliação matemática

Na execução auditada:

- `81 + 29 = 110`;
- `81 / 110 = 0,7363636 = 73,64%`;
- soma das ocorrências por severidade:
  `11 + 32 + 6.040 + 24.092 = 30.175`;
- `30.175 / 30.096 = 1,002625` ocorrência por registro afetado;
- `17 <= 30.096 <= 30.175`;
- `COUNT(*) = COUNT(DISTINCT occurrence_id) = 30.175`;
- os 17 registros físicos em quarentena reconciliam com as 17 linhas da tabela
  `quarantine`.

## Antes e depois

| Aspecto | Antes | Depois |
|---|---|---|
| 30.175 | rotulado sem distinguir violações de registros | “Ocorrências”, com 30.096 registros únicos ao lado |
| 17 | eventos da tabela de quarentena | registros físicos reconciliados; 15 chaves de negócio explicadas |
| Histórico | agregado pelo timestamp individual da regra | uma observação discreta por execução |
| Detalhe | resumo de regras | uma linha por ocorrência |
| Download | histórico completo, diferente da tela | exatamente o recorte filtrado da tela |
| Filtros | sem contrato único local | mesma função para cards, gráficos, tabelas e downloads |

Nenhum dado sintético, anomalia ou limiar de qualidade foi alterado.

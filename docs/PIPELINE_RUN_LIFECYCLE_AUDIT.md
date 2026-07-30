# Auditoria do ciclo de vida das execuções do Pipeline

## Diagnóstico exato

Antes da correção, `run_pipeline` criava o `run_id` e o timestamp inicial em
memória, mas `fact_pipeline_runs` só era montada e carregada depois de todas as
etapas, relatórios e exportações. `StageTracker` registrava a falha apenas no
DataFrame em memória. Qualquer exceção anterior à carga final interrompia o
fluxo e não deixava uma execução `failed` consultável no DuckDB.

Isso explica por que a página Pipeline conseguia apresentar um status de falha,
mas o pipeline local nunca fornecia esse registro.

## Implementação

O orquestrador passou a usar `PipelineRunLifecycle`, mantendo um único `run_id`:

1. antes da primeira etapa, faz upsert de `running`, com `started_at` preenchido
   e `finished_at`/`duration_seconds` nulos;
2. no caminho normal, a carga final já existente substitui esse mesmo `run_id`
   pelo resumo `success`, com métricas e término calculados;
3. se o corpo do pipeline propagar uma `Exception`, o bloco externo faz upsert
   de `failed`, preenche término e duração e relança a exceção original.

O upsert é idempotente: remove somente as linhas com o mesmo `run_id` e insere
uma linha. Se já houver `pipeline_run_key`, ele é preservado. O histórico
anterior não é reescrito.

## Transações e falhas

Cada transição usa uma conexão e uma transação DuckDB curta e independente. Não
há uma transação longa envolvendo ETL, arquivos, relatórios ou exportações. A
carga analítica existente continua com sua própria transação.

Se a persistência de `failed` também falhar, o erro de telemetria é registrado
no log e não mascara a exceção operacional original. A mensagem da exceção não
é gravada no banco: o esquema público permanece inalterado e não há risco de
persistir segredos, caminhos ou conteúdo sensível. Tipo e traceback continuam
disponíveis no log controlado pela aplicação.

## Contrato persistido

| Campo | `running` | `success` | `failed` |
|---|---|---|---|
| `run_id` | identificador criado no início | mesmo identificador | mesmo identificador |
| `started_at` | preenchido | preservado | preservado |
| `finished_at` | nulo | preenchido | preenchido |
| `duration_seconds` | nulo | diferença entre timestamps | diferença entre timestamps |
| `status` | `running` | `success` | `failed` |
| volumes/qualidade | nulos | métricas finais existentes | nulos se a execução não as concluiu |

`vw_pipeline_history` expõe imediatamente o resumo, e a página seleciona o run
mais recente de forma determinística. Um run com falha pode legitimamente não
ter linhas em `gold_pipeline_stages`, pois o detalhe das etapas ainda é carregado
em lote apenas no encerramento bem-sucedido.

## Validação controlada

Os testes usam bancos DuckDB temporários e cobrem:

- materialização do estado `running`;
- atualização do mesmo run para `success`;
- atualização idempotente para `failed`;
- falha antes das etapas e falha durante a execução controlada;
- preservação e relançamento da exceção original;
- indisponibilidade da persistência de falha sem mascarar a causa;
- leitura conjunta de uma execução anterior bem-sucedida e uma nova falha;
- rejeição de status final inválido.

Nenhum teste altera os dados sintéticos ou o DuckDB de referência.

## Limites deliberados

Encerramento abrupto do processo, `SIGKILL`, queda da máquina ou
`KeyboardInterrupt` não capturado podem deixar o estado `running`. Uma política
futura pode marcar runs antigos como interrompidos usando um limiar explícito,
mas nenhum timeout foi inventado nesta correção.

Se uma falha ocorrer depois que uma etapa destrutiva de reconstrução do schema
já começou, o resumo `failed` volta a ser criado, mas a preservação integral de
objetos analíticos anteriores continua dependendo da atomicidade própria dessa
etapa. Alterar essa arquitetura ficou fora do escopo.

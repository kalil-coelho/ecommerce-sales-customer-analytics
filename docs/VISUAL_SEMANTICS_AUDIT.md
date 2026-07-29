# Auditoria da semântica visual dos indicadores

## Resultado técnico

A auditoria cobriu as dez páginas do Streamlit e não alterou dados, fórmulas,
denominadores ou regras de negócio. Cinco comparações válidas foram
centralizadas. Um sexto uso visual, no Pipeline, não era uma comparação:
`0 alertas` aparecia no campo de delta do card `Rejeitadas`. Ele passou a ser
uma informação secundária neutra.

A causa da seta incorreta era a ausência de um contrato único que separasse:

- direção matemática do movimento, responsável pela seta;
- direção desejável da métrica, responsável pela cor;
- nível atual, que não deve ser interpretado como variação;
- unidade e referência da comparação.

O contrato passou a ser `dashboard/semantics.py`, consumido exclusivamente pelo
componente compartilhado `MetricSlot.comparison_metric`.

## Inventário das comparações

| Página | Indicador | Valor atual | Comparação | Delta | Unidade | Direção favorável | Cor esperada | Seta esperada | Texto exibido |
|---|---|---:|---:|---:|---|---|---|---|---|
| Resumo executivo | Receita reconhecida · último mês | R$ 94.552,22 | R$ 101.717,32 | −7,0 | % | aumentar | vermelha | para baixo | `−7,0% versus mês anterior` |
| Vendas | Receita reconhecida · último mês | R$ 94.552,22 | R$ 101.717,32 | −7,0 | % | aumentar | vermelha | para baixo | `−7,0% versus mês anterior` |
| Vendas | Lucro reconhecido · último mês | R$ 36.808,54 | R$ 39.401,48 | −6,6 | % | aumentar | vermelha | para baixo | `−6,6% versus mês anterior` |
| Vendas | Margem reconhecida · último mês | 38,93% | 38,74% | +0,2 | p.p. | aumentar | verde | para cima | `+0,2 p.p. versus mês anterior` |
| Experiência do cliente | Nota média com atraso | 3,09 / 5 | 3,70 / 5 | −0,61 | ponto de nota | aumentar | vermelha | para baixo | `−0,61 versus média geral` |
| Pipeline | Rejeitadas | 17 | sem comparação | não aplicável | contagem | reduzir | neutra | nenhuma | `Alertas na execução: 0` em texto secundário |

## Páginas sem delta

| Página | Resultado |
|---|---|
| Clientes | Os cards mostram níveis atuais; nenhum valor é apresentado como delta. |
| Coortes e retenção | Os cards mostram níveis e taxas atuais; a matriz contém comparações por idade de cohort, sem setas semânticas. |
| Produtos e categorias | Os cards mostram níveis atuais; nenhum valor é apresentado como delta. |
| Regiões e canais | Os cards mostram níveis e líderes atuais; nenhum valor é apresentado como delta. |
| Operações e entregas | Prazo, atraso, cancelamento, devolução e reembolso são níveis atuais; nenhum deles possui período anterior no card. |
| Qualidade dos dados | Aprovação, ocorrências e rejeições são níveis da última execução; nenhum delta é exibido. |

Não foram adicionadas comparações artificiais a essas páginas. O contrato
central possui testes para métricas de direção inversa — cancelamentos,
devoluções, prazo e falhas — e será usado quando uma comparação real e
equivalente estiver disponível.

## Antes e depois

| Componente | Antes | Depois |
|---|---|---|
| Receita mensal | Sinal correto no texto, mas sem contrato central que garantisse seta/cor | −7,0%, seta para baixo, vermelho, versus mês anterior |
| Lucro mensal | Regra local da página | −6,6%, seta para baixo, vermelho, versus mês anterior |
| Margem mensal | Regra local e unidade específica | +0,2 p.p., seta para cima, verde, versus mês anterior |
| Nota com atraso | Texto `vs. geral`, usando comportamento padrão do componente | −0,61, seta para baixo, vermelho, versus média geral |
| Pipeline | Quantidade de alertas usada como delta de rejeitadas | Alertas em legenda secundária neutra, sem seta |
| Ausência de referência | `None` dependia de cada chamada | Sem seta/cor e texto `Sem período anterior comparável` |
| Variação arredondada a zero | Sem regra explícita | Estabilidade neutra |

## Regras aplicadas

1. A seta representa apenas aumento, redução ou estabilidade matemática.
2. A cor compara o sinal com `increase` ou `decrease`, informado explicitamente.
3. `%` representa variação relativa; `p.p.` representa diferença entre taxas.
4. Diferenças monetárias, de prazo e contagem preservam suas unidades.
5. Período anterior ausente ou denominador zero não produz `NaN`, infinito,
   seta ou cor de favorabilidade.
6. Movimentos que desaparecem na precisão exibida são tratados como estabilidade.
7. Níveis atuais continuam fora da área de delta.

## Evidência matemática

- Receita: `(94.552,22 / 101.717,32) - 1 = -7,0441%`.
- Lucro: `(36.808,54 / 39.401,48) - 1 = -6,5808%`.
- Margem: `38,9293% - 38,7363% = +0,1930 p.p.`.
- Nota com atraso: `3,087484 - 3,696595 = -0,609110`.

Todos os períodos mensais usam meses completos, a mesma granularidade, o mesmo
frame filtrado e a mesma definição da métrica.

## Testes automatizados

`tests/unit/test_dashboard_semantics.py` cobre:

- aumento favorável e desfavorável;
- redução favorável e desfavorável;
- estabilidade após arredondamento;
- valor atual ou período anterior ausente;
- denominador relativo zero;
- percentual, pontos percentuais, moeda, dias, horas, contagem e nota;
- coerência independente entre seta e cor;
- texto da referência;
- valores negativos;
- os casos exatos de −7,0%, −6,6% e +0,2 p.p.;
- queda de cancelamento, alta de devolução, queda de prazo e alta de falhas;
- integração do contrato com o componente compartilhado.

## Validação final

- pipeline completo: `RUN_20260728T161505_35B00320`;
- linhas brutas: 56.140;
- quarentena intencional: 17 registros;
- views SQL recriadas e carregadas no DuckDB;
- Ruff: aprovado;
- formatação Ruff: aprovada;
- testes: 236 aprovados;
- cobertura: 88,19%, acima do gate de 70%;
- dez páginas do Streamlit inicializadas sem exceções;
- inspeção visual confirmou receita e lucro com seta para baixo/vermelha;
- inspeção visual confirmou margem com seta para cima/verde;
- inspeção visual confirmou nota com atraso com seta para baixo/vermelha;
- inspeção visual confirmou alertas do Pipeline como texto neutro sem seta.

## Componentes alterados

- `src/ecommerce_analytics/dashboard/semantics.py`;
- `src/ecommerce_analytics/dashboard/components.py`;
- `src/ecommerce_analytics/dashboard/finance.py`;
- `src/ecommerce_analytics/dashboard/pages.py`;
- `tests/unit/test_dashboard_semantics.py`;
- `docs/VISUAL_SEMANTICS_AUDIT.md`;
- `docs/kpi_dictionary.md`;
- `README.md`;
- `docs/PROJECT_STATUS.md`;
- `CHANGELOG.md`.

`dashboard/experience.py`, `dashboard/formatting.py`,
`tests/integration/test_full_pipeline_cli.py` e
`tests/unit/test_dashboard_finance.py` receberam apenas a formatação mecânica
exigida pelo gate `ruff format --check`.

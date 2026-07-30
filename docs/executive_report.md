# Relatório executivo — demonstração sintética

## Contexto

Este relatório usa exclusivamente os dados fictícios gerados pela seed documentada do
projeto. Nenhum resultado representa uma empresa, pessoa ou transação real.

| Escopo | Valor |
|---|---|
| Execução | `RUN_20260730T141925_EF1D3CFC` |
| Período analisado | 2024-01-01 a 2025-06-30 |

## Perguntas analisadas

- Como vendas, clientes e margem evoluem?
- Onde estão a concentração comercial e os riscos de retenção?
- Em que etapa do funil e da entrega surgem perdas?
- Qual é a condição de qualidade dos dados recebidos?

## Principais indicadores

| Indicador | Resultado da demonstração |
|---|---:|
| Receita líquida antes de devoluções | R$ 1.915.902,51 |
| Reembolsos concluídos | R$ 51.173,71 |
| Receita reconhecida após devoluções | R$ 1.864.728,80 |
| Pedidos válidos | 11.124 |
| Ticket médio | R$ 172,23 |
| Lucro reconhecido | R$ 719.593,51 |
| Margem reconhecida percentual | 38,6% |
| Taxa de pedidos com devolução concluída | 3,2% |
| Taxa de recompra | 47,0% |
| Entregas no prazo | 57,2% |
| Cancelamento | 7,3% |
| Avaliação média | 3,70 / 5 |

## Achados

1. Na demonstração sintética, **2024-08** foi o mês de maior receita
   reconhecida após devoluções, com **R$ 111.692,49**.
2. A categoria **Casa E Decoracao** liderou a receita analisada, com
   **R$ 124.402,27**.
3. As categorias classe A concentraram **81,4%** da receita de categorias;
   os limites 80%/95% são convenções analíticas deste projeto, não uma regra universal.
4. Foram identificados **2.424** clientes em segmentos de risco/hibernação/perda,
   associados a **R$ 447.467,76** de receita histórica demonstrativa.
5. A maior perda agregada do funil ocorreu na etapa **Avaliado**, com
   **2.262** ocorrências entre grupos analíticos.
6. A camada de qualidade registrou **29** regras com ocorrências e
   **43** ocorrências classificadas como erro ou crítica antes/depois
   do tratamento.

## Problemas e oportunidades

Os dados simulados indicam que concentração comercial, clientes inativos, devoluções e
perda no funil merecem monitoramento conjunto. Os problemas controlados de qualidade
demonstram por que KPIs não devem consumir diretamente a camada Raw.

## Recomendações acionáveis

1. Priorizar investigação comercial da categoria **Casa E Decoracao**,
   comparando sua margem, retenção e nível de concentração antes de ampliar investimento.
2. Criar uma régua de reativação para os **2.424** clientes em risco, começando
   pelos de maior valor monetário e recência intermediária.
3. Revisar a transição para **Avaliado**, segmentando por mês, categoria e
   região para separar gargalo operacional de comportamento esperado.
4. Monitorar dependência da classe A e testar alternativas de sortimento para reduzir
   exposição a poucos produtos/categorias sem sacrificar margem.
5. Manter bloqueios automáticos para chaves inválidas e datas impossíveis, e alertas para
   pagamentos ausentes, valores zerados e variações anormais de volume.
6. Acompanhar atraso e avaliação no mesmo ritual operacional; a análise sugere que
   experiência e logística precisam ser interpretadas em conjunto.
7. Comparar taxa de devolução, reembolso e margem reconhecida por categoria e canal antes
   de ampliar investimento comercial.

## Limitações

- O comportamento foi desenhado para fins educacionais e não estima impacto financeiro real.
- A janela cobre 18 meses sintéticos e o último mês pode estar incompleto.
- LTV é histórico e demonstrativo, sem previsão.
- RFM, cohorts e ABC usam convenções documentadas, ajustáveis por configuração.
- Os achados não devem ser extrapolados para uma empresa real.

## Próximos passos

Validar as definições com uma área de negócio real antes de adaptar o projeto, configurar
metas/benchmarks próprios e substituir o adaptador apenas por dados devidamente autorizados.

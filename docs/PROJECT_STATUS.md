# Status do projeto

Última regressão funcional: **2026-07-30**.

## Estado atual validado

A regressão final em workspace isolado confirmou 31 tabelas e 21 views SQL,
totalizando 52 relações DuckDB; 34 consultas oficiais; notebook com 20 células
(13 de código); 350 testes e 85,57% de cobertura. O run temporário
`RUN_20260730T165111_AEAC992C` reproduziu todos os totais de negócio da execução
oficial. Evidências completas: `docs/FINAL_REGRESSION_AUDIT.md`.

Os números abaixo descrevem a retomada de 28/07 e devem ser lidos como registro
histórico, não como inventário atual.

## Semântica visual auditada

- cinco comparações válidas usam o componente centralizado de deltas;
- receita −7,0% e lucro −6,6% usam seta para baixo e cor desfavorável;
- margem +0,2 p.p. usa seta para cima e cor favorável;
- nota com atraso −0,61 versus média geral usa seta para baixo e cor desfavorável;
- alertas do pipeline deixaram de ser apresentados como delta de rejeições;
- as dez páginas foram inventariadas em `docs/VISUAL_SEMANTICS_AUDIT.md`.

## Estado de publicação

O projeto foi recuperado, auditado e consolidado em uma cópia independente de
caminhos locais. Backups e diretórios temporários não fazem parte da versão
pública.

## Estado encontrado

O projeto já possuía uma arquitetura funcional e coerente: geração sintética
determinística, Raw/Silver/Gold, DuckDB, modelo estrela, 32 consultas SQL,
dashboard Streamlit, notebook, documentação, exportações e Power BI.

Auditoria de base:

- 192 testes passavam;
- cobertura total: 88,14%;
- lint passava, mas 30 arquivos falhavam no gate de formatação;
- README registrava 186 testes e estava desatualizado;
- CI não verificava `ruff format --check`;
- o ambiente virtual original não tinha a instalação editável nem as
  ferramentas de segurança;
- devoluções financeiras, receita após reembolso e canal de venda não estavam
  modelados, apesar de serem necessários para fechar a análise comercial.

## Recuperação e continuidade

A arquitetura existente foi mantida. A retomada adicionou:

- décima fonte Raw/Silver: `returns`;
- `sales_channel` no pedido e a dimensão `dim_channel`;
- `fact_returns` no grão de solicitação por item;
- reembolso, unidades devolvidas, receita/custo/margem reconhecidos nos fatos de
  item e pedido;
- regras de qualidade para status, quantidade, valor e datas de devolução;
- KPIs mensais e snapshot após devoluções;
- RFM, cohorts e ABC baseados em receita reconhecida;
- views `vw_return_analysis` e `vw_channel_performance`;
- duas consultas avançadas para devoluções/canais (34 no total);
- nova página “Regiões e canais” e seção de devoluções nas operações;
- filtro global de canal;
- EDA de devoluções/canais no notebook;
- `outputs/reports/insights.md` e `outputs/reports/executive_summary.md` gerados
  pelo pipeline;
- regras de negócio consolidadas em `docs/BUSINESS_RULES.md`;
- teste de idempotência e reconciliações financeiras;
- gate de formatação na CI e atualização para a API atual do Streamlit.

## Evidências da execução final

Execução determinística de referência:
`RUN_20260728T182027_7E1027C1`.

| Evidência | Resultado |
|---|---:|
| Seed | `20250723` |
| Janela | 18 meses |
| Tabelas Raw | 10 |
| Linhas Raw | 56.140 |
| Linhas em quarentena | 17 |
| Regras de qualidade | 110 |
| Pedidos modelados | 11.998 |
| Pedidos válidos | 11.124 |
| Clientes ativos | 5.779 |
| Solicitações de devolução | 713 |
| Devoluções concluídas | 571 |
| Pedidos válidos com devolução concluída | 565 |
| Receita líquida antes de devoluções | R$ 1.915.902,51 |
| Reembolsos concluídos | R$ 51.173,71 |
| Receita reconhecida | R$ 1.864.728,80 |
| Lucro reconhecido | R$ 719.593,51 |
| Margem reconhecida | 38,6% |
| Views DuckDB | 22 |
| Ocorrências de qualidade | 30.175 |
| Registros físicos afetados | 30.096 |

Reconciliações aprovadas:

- pedido × item para receita antes de devoluções;
- pedido × item para receita reconhecida;
- receita reconhecida × custo reconhecido para lucro reconhecido;
- lucro reconhecido ÷ receita reconhecida para margem reconhecida percentual;
- pedido × item × devolução para reembolsos;
- zero itens, pagamentos ou devoluções órfãos;
- chave natural de pedido e chaves dos fatos sem duplicidade;
- segunda execução preservou todos os totais de negócio e acrescentou somente
  histórico de auditoria.

## Gates finais

| Gate | Resultado |
|---|---|
| `ruff check .` | passou |
| `ruff format --check .` | passou |
| compilação Python | passou |
| pytest | 241 passaram |
| cobertura | 86,63% (mínimo: 70%) |
| SQL | 34/34 consultas passaram |
| views | 22/22 consultáveis |
| notebook | 13 células de código, zero erro |
| Streamlit AppTest | 10/10 páginas, zero exceção/erro |
| Streamlit HTTP | status 200 |
| Bandit | passou |
| detect-secrets | zero achado após exclusão de caches/artefatos gerados |
| pip-audit | nenhuma vulnerabilidade conhecida |
| pip check | nenhuma dependência quebrada |

## Status final

**Pronto para publicação no GitHub.**

O projeto está executável, reproduzível, testado e documentado. Permanecem
limitações deliberadas de um case sintético: não há operação real, estoque,
impostos, CAC, chargeback, conciliação contábil ou logística reversa. O
dashboard usa Streamlit porque já era a interface principal e está plenamente
integrado ao DuckDB; Power BI continua documentado como extensão opcional.

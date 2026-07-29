# Changelog

## 2026-07-28 — Auditoria da página Qualidade dos dados

- Cria a fonte canônica `fact_data_quality_occurrences`, uma linha por violação.
- Separa regras, ocorrências, registros físicos afetados e quarentena.
- Reconcilia 30.175 ocorrências, 30.096 registros afetados e 17 registros físicos
  em quarentena sem alterar os dados sintéticos.
- Corrige o histórico para uma observação por execução e unifica filtros e
  downloads com cards, gráficos e tabelas.
- Adiciona views SQL, testes automatizados e documentação da semântica.

## 2026-07-28 — Auditoria de semântica visual

- Centraliza deltas, unidades, setas, cores, referências e estados nulos em
  `dashboard/semantics.py` e `MetricSlot.comparison_metric`.
- Corrige a apresentação das comparações financeiras mensais e da nota com atraso.
- Remove o uso de alertas como delta do card de rejeições do Pipeline.
- Adiciona inventário das dez páginas e testes de métricas com direção favorável
  normal e inversa.

## 2026-07-28 — Modernização visual do dashboard

- Adiciona navegação oficial agrupada, tema completo e cabeçalhos contextuais.
- Padroniza KPIs como cards e localiza tabelas/valores para português.
- Separa filtros de UF e região, adiciona subcategoria opcional e limpeza.
- Remove a aplicação do CSS dependente de seletores internos do Streamlit.
- Adiciona testes para filtros dimensionais e localização da apresentação.

## 2026-07-28 — Reconciliação da experiência do cliente

- Adiciona `vw_customer_experience_reviews` no grão único de review válida.
- Define categoria, vendedor e pagamento principais com desempates determinísticos.
- Centraliza cards, gráficos, delta e reconciliação em uma função única.
- Fixa os eixos de nota entre 0 e 5 e documenta o universo de cada gráfico.
- Adiciona testes de duplicação, médias ponderadas, negativos, filtros e paridade.

## 2026-07-28 — Semântica financeira do dashboard

- Identifica R$ 719.593,51 como lucro reconhecido e 38,6% como margem reconhecida.
- Separa níveis atuais de variações e usa pontos percentuais para mudança de margem.
- Centraliza receita, custo, lucro, ticket e margens em `dashboard/finance.py`.
- Corrige nomes no Resumo, Vendas, Produtos, Regiões e relatórios executivos.
- Adiciona reconciliação financeira e testes de fórmula, SQL, formatos e deltas.

Todas as mudanças relevantes deste projeto serão documentadas neste arquivo.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento segue [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Não publicado]

### Planejado

- expansão dos testes de regressão visual;
- exemplos adicionais para o adaptador público opcional.

## [1.1.0] — 2026-07-28

### Adicionado

- fonte sintética de devoluções e dimensão de canal de venda;
- `fact_returns` e métricas de reembolso, receita/custo/margem reconhecidos;
- views e consultas SQL para devoluções e canais;
- página “Regiões e canais”, filtro global de canal e análise de devoluções;
- relatórios executivos gerados pelo pipeline e documentação de retomada;
- testes de idempotência e reconciliação financeira pós-devolução.

### Alterado

- RFM, cohorts e ABC passam a usar receita reconhecida;
- dashboard ampliado para dez páginas, 18 views e 34 consultas;
- CI passa a verificar formatação;
- documentação e números de referência atualizados para a seed oficial.
- funil operacional passa ao grão de pedido, com filtros uniformes, etapas
  cumulativas e alerta calculado sobre as mesmas contagens do gráfico.

## [1.0.0] — 2026-07-23

### Adicionado

- gerador determinístico de e-commerce sintético com seed `20250723`;
- pipeline Raw → Silver → Gold → DuckDB;
- regras de qualidade, quarentena e histórico de execução;
- modelo dimensional com oito dimensões e seis fatos centrais;
- KPIs comerciais, RFM, cohorts, curva ABC e funil operacional;
- dashboard Streamlit com nove páginas analíticas;
- capturas reais das principais páginas do dashboard em `docs/images/`;
- notebook exploratório reproduzível;
- exportações CSV/XLSX e tabelas preparadas para Power BI;
- 32 consultas SQL comentadas em três níveis;
- 15 views analíticas DuckDB;
- documentação técnica e de negócio em português;
- scripts para Windows e shell POSIX;
- configuração de CI para Python 3.11, 3.12 e 3.13;
- licença MIT e políticas de contribuição e segurança.

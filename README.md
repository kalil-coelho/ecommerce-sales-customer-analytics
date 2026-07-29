# E-commerce Sales & Customer Analytics

![Python 3.11–3.13](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-analytics-FFF000?logo=duckdb&logoColor=111111)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green.svg)](LICENSE)

Pipeline analítico ponta a ponta para um e-commerce brasileiro fictício:
qualidade e quarentena, camadas Raw/Silver/Gold, modelo dimensional, DuckDB,
SQL, RFM, coortes, curva ABC, funil operacional e dashboard Streamlit. O
pipeline também prepara tabelas para consumo no Power BI; nenhum arquivo
`.pbix` é distribuído.

> **Dados sintéticos:** clientes, vendedores, produtos, localidades, pedidos,
> avaliações, custos e valores são artificiais e determinísticos. Nenhuma
> conclusão representa uma empresa ou pessoa real.

## 1. Visão rápida

| Item | Contrato |
|---|---|
| Modo oficial | demonstração sintética e determinística |
| Seed padrão | `20250723` |
| Janela padrão | 18 meses |
| Python | 3.11–3.13 |
| Banco | DuckDB local |
| Interface | dashboard Streamlit com dez páginas |
| Validação | 241 testes; cobertura de 86,63% |
| Licença | MIT |

## 2. Descrição

O projeto responde a perguntas comerciais, de clientes, produtos, operação e
experiência sem depender de dados privados ou banco externo. O pipeline gera
dados, injeta problemas controlados, valida e limpa os registros, constrói
camadas Raw/Silver/Gold, carrega um modelo dimensional no DuckDB e alimenta
consultas, notebook, exportações e um dashboard com dez páginas.

Os deltas dos cards seguem um contrato visual compartilhado: setas indicam a
direção matemática, cores indicam favorabilidade e a referência temporal ou de
grupo aparece junto ao valor. Níveis atuais não são exibidos como variação.

### English summary

This is a self-contained e-commerce analytics portfolio project built with
synthetic, deterministic data. It demonstrates Python, pandas, data quality,
ETL, dimensional modeling, DuckDB SQL, RFM segmentation, cohort retention, ABC
analysis, an operational funnel, Streamlit dashboards, testing, and
Power BI-ready exports. It contains no real customer or company data and
requires no external database or paid API.

## 3. Problema de negócio

> Como uma empresa de e-commerce pode entender o desempenho de vendas, o
> comportamento dos clientes, a eficiência operacional e a qualidade da
> experiência de compra para tomar decisões melhores?

O projeto permite investigar:

- evolução de receita reconhecida, pedidos, ticket, lucro e margem reconhecidos;
- clientes novos, recorrentes, recompra e retenção;
- produtos, categorias, vendedores e regiões;
- pagamentos, parcelamento, frete, cancelamento, devoluções e reembolsos;
- desempenho por canal de venda e região;
- prazo, atraso e perdas no funil;
- avaliações e associação descritiva com a entrega;
- concentração de receita, RFM, coortes e curva ABC;
- qualidade dos dados e histórico do pipeline.

## 4. Solução

A solução combina três perspectivas:

1. **engenharia:** geração, contratos de schema, limpeza, qualidade, quarentena,
   carga transacional e observabilidade;
2. **analytics:** KPIs canônicos, modelo estrela, SQL em três níveis, RFM,
   coortes, ABC e funil;
3. **comunicação:** dashboard, notebook, exportações, dicionários, case e
   relatório executivo derivado da execução.

Regras de negócio são calculadas no pipeline e reutilizadas. O dashboard não é
uma fonte paralela de métricas.

## 5. Preview visual

As imagens abaixo são capturas reais do Streamlit sobre a seed documentada;
não são mockups nem resultados de empresa.

| Resumo executivo | Vendas |
|---|---|
| ![Dashboard — Resumo executivo](docs/images/dashboard_executivo.jpg) | ![Dashboard — Vendas](docs/images/dashboard_vendas.jpg) |

| Clientes e RFM | Coortes |
|---|---|
| ![Dashboard — Clientes e RFM](docs/images/dashboard_clientes_rfm.jpg) | ![Dashboard — Coortes](docs/images/dashboard_cohorts.jpg) |

| Produtos | Operações |
|---|---|
| ![Dashboard — Produtos](docs/images/dashboard_produtos.jpg) | ![Dashboard — Operações](docs/images/dashboard_operacoes.jpg) |

| Qualidade |
|---|
| ![Dashboard — Qualidade](docs/images/dashboard_qualidade.jpg) |

## 6. Arquitetura

```mermaid
flowchart LR
    G["Gerador sintético<br/>seed 20250723"] --> R["Raw"]
    O["Olist opcional<br/>arquivos locais"] -.-> R
    R --> Q["Validação e qualidade"]
    Q --> X["Quarentena"]
    Q --> S["Silver<br/>limpa e tipada"]
    S --> M["Gold<br/>modelo + analytics"]
    M --> D[("DuckDB")]
    D --> V["Views analíticas"]
    V --> A["Streamlit"]
    D --> N["Notebook / consultas SQL"]
    M --> E["CSV / XLSX / tabelas para Power BI"]
```

Detalhes e decisões estão em
[`docs/architecture.md`](docs/architecture.md). O histórico da auditoria e da
retomada está em [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

## 7. Pipeline

O fluxo executa:

1. geração ou leitura local;
2. validação de schema;
3. normalização de colunas e textos;
4. conversão de moedas e datas;
5. deduplicação;
6. integridade referencial e regras de domínio;
7. quarentena de registros inseguros;
8. enriquecimento de receita, devolução, reembolso, custo, margem, prazo e atraso;
9. criação de dimensões e fatos;
10. KPIs, RFM, coortes, ABC e funil;
11. carga DuckDB e criação de views;
12. exportações e relatório;
13. registro de execução, volume, rejeições e duração.

Cada etapa retorna erro contextualizado. Avisos podem prosseguir; falhas críticas
não são corrigidas por adivinhação.

## 8. Stack

| Área | Tecnologia |
|---|---|
| Linguagem | Python 3.11–3.13 |
| Manipulação | pandas e NumPy |
| Banco analítico | DuckDB |
| Dashboard | Streamlit e Plotly |
| Arquivos | PyArrow e openpyxl |
| Testes | pytest e pytest-cov |
| Qualidade de código | Ruff |
| Segurança | Bandit, detect-secrets, pip-audit e pip check |
| Notebook | Jupyter/nbclient |
| Automação | GitHub Actions |

PostgreSQL, Spark, Airflow, serviços pagos e APIs externas não são necessários.

## 9. Modelo dimensional

```mermaid
flowchart TD
    DC["dim_customer"] --> FO["fact_orders"]
    DG["dim_geography"] --> FO
    DD["dim_date"] --> FO
    DOS["dim_order_status"] --> FO
    DCH["dim_channel"] --> FO
    FO --> FI["fact_order_items"]
    DP["dim_product"] --> FI
    DCA["dim_category"] --> DP
    DS["dim_seller"] --> FI
    FO --> FP["fact_payments"]
    DPT["dim_payment_type"] --> FP
    FO --> FR["fact_reviews"]
    FO --> FRET["fact_returns"]
    FI --> FRET
    FPR["fact_pipeline_runs"] --> FDQ["fact_data_quality"]
    FPR --> FDQO["fact_data_quality_occurrences"]
    FDQ -. "regra + execução" .-> FDQO
```

Grãos centrais:

- `fact_orders`: um pedido;
- `fact_order_items`: um item numerado;
- `fact_payments`: uma transação;
- `fact_reviews`: uma avaliação modelada; análises de experiência exigem nota preenchida;
- `fact_returns`: uma solicitação de devolução em um item;
- `fact_pipeline_runs`: uma execução/registro de pipeline;
- `fact_data_quality`: uma regra executada em uma execução;
- `fact_data_quality_occurrences`: uma violação de regra em um registro físico.

Consulte [`docs/data_model.md`](docs/data_model.md) e
[`docs/data_dictionary.md`](docs/data_dictionary.md).

## 10. KPIs

O contrato cobre:

- **vendas:** receita bruta, descontos, receita líquida, reembolsos, receita
  reconhecida, custos, lucro bruto, lucro reconhecido, margens percentuais,
  pedidos, itens, ticket, crescimento e acumulado;
- **clientes:** únicos, novos, recorrentes, recompra, frequência, intervalo,
  receita por cliente e LTV histórico demonstrativo;
- **produtos:** receita, quantidade, margem, participação, ABC e baixa saída;
- **operações:** entrega, prazo, atraso, cancelamento, devolução, vendedor,
  região, canal e frete;
- **experiência:** nota, avaliações negativas e relações descritivas;
- **dados:** aprovação de regras, erros, rejeições, duração e volume.

Filtros, fórmulas, denominadores e limitações estão em
[`docs/kpi_dictionary.md`](docs/kpi_dictionary.md); a consolidação operacional
está em [`docs/BUSINESS_RULES.md`](docs/BUSINESS_RULES.md).

## 11. RFM

RFM usa:

```text
recência   = data de referência - última compra válida
frequência = pedidos válidos distintos
monetário  = receita reconhecida demonstrativa acumulada
```

Scores de 1 a 5 são relativos à distribuição. Os segmentos — como Campeões,
Clientes fiéis, Em risco e Hibernando — são convenções analíticas deste projeto,
não categorias universais. Veja
[`docs/rfm_analysis.md`](docs/rfm_analysis.md).

## 12. Coortes

A coorte é definida pelo mês da primeira compra válida. Cliente ativo é quem
realiza ao menos uma compra válida no mês; retenção é a proporção da coorte
ativa no mês N. Campos físicos como `cohort_month` preservam a nomenclatura
técnica do modelo.

A saída inclui tamanho, clientes ativos, receita, pedidos, retenção mensal e
retorno acumulado. Meses incompletos são sinalizados e ausências não são
convertidas automaticamente em zero. Metodologia:
[`docs/cohort_analysis.md`](docs/cohort_analysis.md).

## 13. Qualidade dos dados

O gerador injeta pequenas quantidades de:

- nulos, duplicidades e códigos com espaços;
- datas inválidas ou incoerentes;
- valores negativos/zerados e formatos monetários variados;
- categorias/estados inconsistentes;
- chaves órfãs, pagamentos duplicados e pedidos sem pagamento;
- notas fora de 1–5 e totais divergentes.

O modelo separa conceitos que não devem ser confundidos:

- `fact_data_quality`: uma linha por regra executada e `run_id`;
- `fact_data_quality_occurrences`: uma linha por violação em um registro físico;
- registro afetado: registro físico com ao menos uma ocorrência;
- quarentena: registro físico rejeitado pela limpeza determinística;
- `fact_pipeline_runs`: uma linha por execução completa do pipeline.

Uma regra é aprovada quando sua contagem de ocorrências é zero. Uma execução
pode terminar com sucesso e ainda conter regras reprovadas quando as condições
foram sinalizadas ou tratadas conforme o contrato. Consulte
[`docs/data_quality.md`](docs/data_quality.md) e a
[`auditoria da página`](docs/DATA_QUALITY_PAGE_AUDIT.md).

## 14. SQL

O diretório `sql/` contém:

- `schema.sql`;
- `views.sql` com 21 views;
- `basic_queries.sql` com 10 consultas;
- `intermediate_queries.sql` com 10 consultas;
- `advanced_queries.sql` com 14 consultas.

As 34 consultas têm pergunta de negócio, conceito SQL e interpretação esperada.
Incluem joins, CTEs, subqueries, janelas, `ROW_NUMBER`, `RANK`, `DENSE_RANK`,
`LAG`, `LEAD`, média móvel, percentis, ABC, RFM, retenção, coortes, devoluções
e canais.

Guia: [`docs/sql_analysis.md`](docs/sql_analysis.md).

## 15. Dashboard

Execute:

```bash
streamlit run app.py
```

Páginas:

1. Resumo executivo;
2. Vendas;
3. Clientes e RFM;
4. Cohorts e retenção;
5. Produtos e categorias;
6. Regiões e canais;
7. Operações e entregas;
8. Experiência do cliente;
9. Qualidade dos dados;
10. Pipeline.

Filtros globais incluem período, região/UF, categoria, vendedor, canal, status,
RFM e pagamento. A aplicação lê DuckDB/Gold, usa cache de consulta, trata estados
vazios e permite downloads.

O funil começa com todos os pedidos criados no período filtrado, inclusive os
posteriormente cancelados; os cards comerciais excluem cancelamentos. As etapas
seguintes são cumulativas e a etapa Avaliado exige `review_score` preenchido.
A origem e os denominadores estão em
[`docs/FUNNEL_AUDIT.md`](docs/FUNNEL_AUDIT.md).

A página de experiência usa
`vw_customer_experience_reviews`, no grão de uma linha por review válida.
Categoria, vendedor e pagamento principais são escolhidos por regras
determinísticas, evitando multiplicação por itens. Detalhes:
[`docs/CUSTOMER_EXPERIENCE_AUDIT.md`](docs/CUSTOMER_EXPERIENCE_AUDIT.md).

## 16. Instalação

Clone o repositório e, na raiz:

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Ativação:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux/macOS
source .venv/bin/activate
```

Atalho no Windows:

```powershell
.\scripts\setup_windows.ps1
```

A instalação inicial pode usar o índice de pacotes; depois disso a demonstração
não consulta APIs nem bancos externos.

## 17. Demonstração

Execução completa:

```bash
python -m ecommerce_analytics.cli run-all
python scripts/execute_notebook.py
streamlit run app.py
```

Equivalente pelo comando instalado:

```bash
ecommerce-analytics run-all
```

Modo reduzido para smoke test:

```bash
python -m ecommerce_analytics.cli --small run-all
```

Comandos disponíveis:

```bash
python -m ecommerce_analytics.cli generate-demo
python -m ecommerce_analytics.cli run-pipeline
python -m ecommerce_analytics.cli validate
python -m ecommerce_analytics.cli build-model
python -m ecommerce_analytics.cli export
python -m ecommerce_analytics.cli inspect-db
```

Atalhos:

```powershell
.\scripts\run_demo.ps1
```

```bash
sh scripts/run_demo.sh
```

## 18. Testes

```bash
ruff check .
pytest
pytest --cov=ecommerce_analytics --cov-report=term-missing --cov-report=html
```

Na validação mais recente, `241` testes passaram e a cobertura total de
linhas/branches foi de `86,63%`, acima do limite mínimo configurado de
`70%`. Na preparação de publicação, as dez páginas foram carregadas no
Streamlit sem exceções. A instalação limpa foi validada com Python 3.12.10.

Gates de segurança:

```bash
bandit -q -r src app.py -c pyproject.toml
detect-secrets scan --all-files
pip-audit --strict -r requirements.txt -r requirements-dev.txt
python -m pip check
```

A CI executa Python 3.11, 3.12 e 3.13. Consulte
[`CONTRIBUTING.md`](CONTRIBUTING.md). O registro completo dos gates está em
[`docs/PRE_PUBLICATION_AUDIT.md`](docs/PRE_PUBLICATION_AUDIT.md).

## 19. Estrutura

```text
.
├── app.py
├── data/
│   ├── raw/
│   ├── silver/
│   ├── gold/
│   └── quarantine/
├── database/
├── docs/
│   └── images/
├── notebooks/
│   └── exploratory_analysis.ipynb
├── outputs/
│   ├── powerbi/
│   └── reports/
├── scripts/
├── sql/
├── src/ecommerce_analytics/
│   ├── analytics/
│   ├── dashboard/
│   ├── exports/
│   ├── extractors/
│   ├── generators/
│   ├── loaders/
│   ├── metrics/
│   ├── modeling/
│   ├── quality/
│   └── transformers/
└── tests/
    ├── integration/
    └── unit/
```

Dados e bancos gerados são ignorados pelo Git; arquivos `.gitkeep` preservam a
estrutura clonável.

## 20. Resultados sintéticos

A execução de referência `RUN_20260728T192828_3D2937B2`, com a configuração
padrão, produziu:

| Evidência | Resultado |
|---|---:|
| Seed | `20250723` |
| Janela | 18 meses |
| Linhas Raw | 56.140 |
| Pedidos criados modelados | 11.998 |
| Pedidos válidos (não cancelados) | 11.124 |
| Clientes ativos | 5.779 |
| Avaliações válidas | 7.518 |
| Solicitações de devolução modeladas | 713 |
| Devoluções concluídas | 571 |
| Receita bruta | R$ 1.984.969,15 |
| Descontos | R$ 69.066,64 |
| Receita líquida | R$ 1.915.902,51 |
| Reembolsos concluídos | R$ 51.173,71 |
| Receita reconhecida | R$ 1.864.728,80 |
| Lucro bruto | R$ 732.102,09 |
| Lucro reconhecido | R$ 719.593,51 |
| Margem bruta | 38,21% |
| Margem reconhecida | 38,59% |
| Regras de qualidade | 110 |
| Registros em quarentena | 17 |
| Consultas SQL | 34 |
| Views DuckDB | 21 |
| Testes / cobertura | 241 / 86,63% |

Esses valores descrevem a demonstração sintética desta versão. Receita, lucro, margem,
retenção e recomendações devem ser lidas do banco/relatório da mesma execução,
não copiadas como impacto real. O relatório está em
[`docs/executive_report.md`](docs/executive_report.md).

## 21. Limitações

- custos, margens e geografia são simulados;
- não há estoque, impostos, CAC, chargeback ou conciliação contábil;
- devoluções e reembolsos são sintéticos e simplificados, sem fluxo logístico reverso;
- 18 meses truncam LTV e maturidade de coortes;
- relações entre atraso, frete e nota são descritivas, não causais;
- o projeto é local e educacional, não uma plataforma de produção;
- o pipeline exporta tabelas para Power BI, mas não distribui um `.pbix`;
- metas de negócio exigiriam baseline e contexto reais.

## 22. Roadmap

- ampliar testes ponta a ponta de filtros globais e períodos sem dados;
- adicionar cenários configuráveis de sazonalidade;
- documentar exemplo completo do adaptador público;
- avaliar exportação estática do relatório após a execução.

Itens de roadmap não são funcionalidades prontas.

## 23. Dados

### Modo oficial

O gerador usa seed fixa, IDs artificiais e referências geográficas genéricas.
Arquivos Raw/Silver/Gold são recriados localmente e não são versionados.

### Adaptador Olist opcional

O usuário pode colocar arquivos obtidos legalmente em `data/olist/`, como:

- `olist_customers_dataset.csv`;
- `olist_orders_dataset.csv`;
- `olist_order_items_dataset.csv`;
- `olist_products_dataset.csv`;
- `product_category_name_translation.csv`;
- `olist_sellers_dataset.csv`;
- `olist_order_payments_dataset.csv`;
- `olist_order_reviews_dataset.csv`;
- `olist_geolocation_dataset.csv`.

O adaptador apenas inspeciona e lê arquivos locais. Ele não baixa, redistribui ou
torna o dataset público uma dependência da demonstração. Na ausência dos
arquivos, o modo sintético continua funcionando.

## 24. Segurança

- nenhum segredo é necessário;
- `.env` e arquivos de segredo do Streamlit são ignorados;
- logs evitam payloads completos e caminhos pessoais;
- dados de terceiros não entram no Git;
- dependências e código têm gates automatizáveis.

Para divulgação responsável, consulte [`SECURITY.md`](SECURITY.md). Não abra
issue pública contendo vulnerabilidade ou segredo.

## 25. Licença

Código e documentação originais são disponibilizados sob a
[Licença MIT](LICENSE). Datasets de terceiros não fazem parte desta licença nem
do repositório.

## 26. Desenvolvimento assistido por IA

Ferramentas de IA podem ter apoiado planejamento, implementação, testes,
documentação e revisão. A responsabilidade técnica permanece humana:

- código gerado deve ser lido e testado;
- resultados só podem ser afirmados após execução;
- KPIs precisam reconciliar entre Python, SQL e dashboard;
- dados reais ou segredos são proibidos;
- limitações e decisões devem permanecer transparentes.

Contribuições assistidas por IA seguem os mesmos critérios de qualidade,
segurança, autoria e licença descritos em
[`AGENTS.md`](AGENTS.md) e [`CONTRIBUTING.md`](CONTRIBUTING.md).

# Modernização visual do dashboard

Auditoria iniciada em 2026-07-28. Escopo: interface Streamlit; regras de
negócio, dados, métricas, pipeline e arquitetura analítica permanecem
inalterados.

## Estado inicial

### Plataforma e navegação

- Streamlit: `1.59.2`.
- Entrypoint único: `app.py`, com `layout="wide"`.
- Dez renderizadores em `dashboard/pages.py`.
- Navegação antiga: `st.sidebar.radio`, lista linear e sem grupos.
- Filtros, carga, tratamento de erros e despacho das páginas concentrados no
  mesmo arquivo.

### Componentes reutilizáveis existentes

- `page_header`, `section_header`, `plot`, `no_data`;
- `line_figure`, `bar_figure`, `donut_figure`;
- `dataframe_table` e `download_csv`;
- `style_figure` e `PLOTLY_CONFIG`;
- formatadores de moeda, número, percentual, data, data/hora e duração.

Os componentes já centralizavam parte relevante do comportamento, mas o
cabeçalho não mostrava atualização, período ou filtros; os KPIs usavam
`st.metric` diretamente; e a tabela não traduzia campos/valores técnicos nem
aplicava configuração de colunas.

### Tema e CSS inicial

`.streamlit/config.toml` definia somente cinco opções básicas de tema. O
`app.py` injetava CSS para:

- plano de fundo e cabeçalho do aplicativo;
- borda da barra lateral;
- largura e espaçamento do container;
- tipografia de títulos;
- cards `stMetric`;
- containers Plotly;
- marca e aviso de dados sintéticos.

Parte desse CSS dependia de `data-testid` internos do Streamlit. Cores, raios,
bordas e fundos duplicavam opções que o tema oficial da versão instalada já
oferece.

### Gráficos

- Todos os gráficos chegavam a `st.plotly_chart` por meio de `plot`.
- A maioria usava `line_figure`, `bar_figure`, `donut_figure` e
  `style_figure`.
- Quatro visualizações especiais eram construídas diretamente em
  `pages.py` (`px.bar`, `px.scatter` ou `go.Figure`) e estilizadas depois.
- Altura, fonte, margens, legenda, fundo e colorway já eram parcialmente
  centralizados.
- Formatação pt-BR estava nos cards, mas os eixos monetários ainda dependiam do
  prefixo genérico do Plotly e os tooltips não eram uniformes.

### Tabelas e labels

- `dataframe_table` mostrava nomes físicos das colunas.
- Datas eram convertidas para `dd/mm/aaaa`, mas moeda e percentuais não tinham
  configuração visual consistente.
- Identificadores e chaves técnicas permaneciam visíveis.
- Valores como `credit_card`, `mobile_app`, `social_commerce`, `success`,
  `failed` e `passed` podiam chegar ao usuário sem tradução.
- Tabelas extensas eram abertas diretamente em várias páginas.

### Filtros

- Filtros centralizados, porém região e estado apareciam combinados.
- Havia período, geografia, categoria, vendedor, status, RFM, pagamento e canal.
- Não havia resumo de filtros ativos no topo, botão de limpeza ou subcategoria.
- Páginas técnicas já ignoravam parte dos filtros incompatíveis por contrato.

### Inconsistências encontradas

- “Margem” era usada tanto para valor de margem bruta quanto para percentual.
- Cards não declaravam sempre a semântica do delta.
- Status e etapas técnicas podiam aparecer em inglês.
- Cabeçalhos de páginas não tinham contexto temporal/frescor.
- Alertas usavam componentes nativos diferentes sem uma API semântica comum.
- A composição de algumas páginas deixava muitas visualizações e tabelas
  abertas simultaneamente.

## Direção aprovada

1. Migrar para `st.Page` + `st.navigation`, agrupada por área.
2. Expandir o tema oficial e reduzir o CSS a classes próprias estáveis.
3. Criar componentes compartilhados para cabeçalho contextual, KPI,
   filtros ativos, alertas e tabelas localizadas.
4. Manter Plotly como camada visual única e reforçar o tema compartilhado.
5. Reorganizar detalhes extensos em abas/expanders sem alterar cálculos.
6. Validar as dez páginas, filtros, downloads e viewports desktop/notebook/
   reduzido.

## Implementação e validação

### Entregue

- tema claro oficial ampliado em `.streamlit/config.toml`, com paleta, bordas,
  tipografia, raios e estilos de tabela/sidebar;
- navegação agrupada com `st.Page` e `st.navigation` nas áreas Executivo,
  Comercial, Clientes e Operações;
- filtros de estado e região separados, subcategoria opcional, limpeza de
  filtros e resumo do recorte no cabeçalho;
- cabeçalho compartilhado com período, filtros ativos, frescor e badge de dados
  sintéticos;
- KPIs migrados para cards oficiais com `border=True`, mantendo a API usada
  pelas dez páginas;
- tabelas de apresentação com rótulos de negócio em português, tradução de
  valores categóricos e ocultação de chaves substitutas; o CSV continua
  preservando o schema físico;
- CSS baseado em seletores internos deixou de ser executado; a aparência passa
  a depender do tema e dos componentes públicos do Streamlit;
- filtros novos cobertos por testes, sem alteração de consultas, métricas ou
  regras do pipeline.

### Validação

- `pytest -q`: 202 testes aprovados;
- `ruff check app.py src tests`: aprovado após a organização final dos imports;
- renderização real verificada com `streamlit run app.py`;
- páginas Resumo e Operações verificadas no DOM, sem exceções;
- viewport de 768 × 900 verificado sem overflow horizontal
  (`scrollWidth == clientWidth`) e sem componente de exceção;
- funil confirmado visualmente com universo de 11.998 pedidos, 11.124 pedidos
  comerciais válidos e 7.518 avaliações.

### Limitações conhecidas

- subcategoria permanece desabilitada quando nenhuma view Gold fornece essa
  dimensão, evitando sugerir um filtro que não pode ser aplicado;
- traduções de tabelas cobrem os termos de negócio presentes nas views atuais;
  novos valores categóricos devem ser adicionados ao mapa de apresentação;
- o dashboard continua sendo uma aplicação local Streamlit e não foi publicado
  em serviço externo.

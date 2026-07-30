# Redesign do Resumo executivo

## Escopo

Modernização visual restrita à página **Resumo executivo** do dashboard
Streamlit. Nenhuma fonte, fórmula, regra de negócio, filtro, dado sintético,
consulta SQL ou modelo dimensional foi alterado.

## Auditoria visual anterior

A inspeção no Streamlit real, em viewport de 1440 × 1000 px, identificou:

- cabeçalho alto e com hierarquia pouco diferenciada dos demais blocos;
- cartões de KPI grandes, com uso excessivo de espaço vertical;
- margem reconhecida escondida como texto secundário do lucro;
- indicadores gerais e mensais sem agrupamento visual explícito;
- textos metodológicos competindo com a leitura executiva;
- gráficos com margens e altura superiores ao necessário;
- baixa distinção entre indicadores, movimento do negócio e alertas.

Os valores observados antes da mudança foram preservados, incluindo
R$ 1.864.728,80 de receita reconhecida, 11.124 pedidos comerciais válidos,
R$ 172,23 de ticket médio, R$ 719.593,51 de lucro reconhecido, 38,6% de
margem reconhecida e variação mensal de -7,0%.

## Solução aplicada

Foi criado um sistema visual pequeno e exclusivo da rota:

- cabeçalho compacto com título, contexto temporal, filtros, atualização e
  identificação dos dados sintéticos;
- tokens de cor, tipografia, borda, raio e espaçamento em CSS controlado;
- KPIs organizados em três grupos: resultado financeiro, alcance comercial e
  pulso do último mês;
- margem reconhecida promovida de legenda para cartão, sem alterar o cálculo;
- cartões mais compactos e valores com escala tipográfica responsiva;
- seções com títulos e descrições breves;
- gráficos Plotly com altura, margens, fontes e `automargin` específicos para a
  página;
- cartões de gráficos e alertas com acabamento visual coerente;
- breakpoints para notebook e larguras intermediárias.

O CSS é montado somente por `render_executive`; as outras nove rotas continuam
usando os componentes e o tema compartilhados existentes.

## Reconciliação funcional

| Indicador | Antes | Depois | Regra |
|---|---:|---:|---|
| Receita reconhecida | R$ 1.864.728,80 | R$ 1.864.728,80 | preservada |
| Pedidos comerciais válidos | 11.124 | 11.124 | preservada |
| Ticket médio | R$ 172,23 | R$ 172,23 | preservada |
| Lucro reconhecido | R$ 719.593,51 | R$ 719.593,51 | preservada |
| Margem reconhecida | 38,6% | 38,6% | apenas promovida visualmente |
| Clientes com pedidos válidos | 5.779 | 5.779 | preservada |
| Receita do último mês | R$ 94.552,22 | R$ 94.552,22 | preservada |
| Delta mensal | -7,0% | -7,0% | mesmo denominador e semântica |
| Novos clientes no último mês | 169 | 169 | preservada |
| Clientes recorrentes no último mês | 420 | 420 | preservada |

## Validação

- inspeção visual antes e depois no Streamlit real;
- ausência de rolagem horizontal em 1440 px;
- smoke test das nove outras rotas, sem exceções visíveis e sem overflow
  horizontal;
- testes automatizados dos breakpoints, tokens, preservação dos dados Plotly e
  margens automáticas;
- Ruff e suíte completa do projeto.

As capturas foram verificadas durante a execução, mas não foram adicionadas ao
repositório para respeitar a orientação de não atualizar as imagens do README.

## Refinamento pós-inspeção

A rodada curta posterior preservou o layout aprovado e corrigiu somente a camada
de apresentação:

- contratos “Pedidos comerciais válidos” e “Clientes com pedidos válidos”;
- exibição do fechamento em 30/06/2025, mantendo 01/07/2025 como referência RFM
  exclusiva interna;
- acentuação das categorias no gráfico executivo;
- ticks monetários compactos em `mil` e `mi`;
- margem integrada ao card de lucro, sem seta ou julgamento direcional;
- menor altura nos cards simples do pulso mensal;
- alertas descritivos apresentados com semântica neutra;
- menor distância entre download e fonte.
- aviso de compatibilidade oculto na janela padrão e, quando materialmente
  necessário, apresentado em linguagem de negócio com detalhes recolhidos.

## Arquivos

- `src/ecommerce_analytics/dashboard/executive_design.py`
- `src/ecommerce_analytics/dashboard/pages.py`
- `tests/unit/test_executive_design.py`
- `docs/REDESIGN_EXECUTIVE_SUMMARY.md`

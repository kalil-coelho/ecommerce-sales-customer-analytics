# Regressão final funcional

## Veredito

O projeto está funcionalmente correto, consistente, reproduzível e publicável
antes do redesign visual. A regressão foi executada sobre `main`, commit-base
`121d21e623ddabfc758b1ea6851b89f1b5db6b63`, preservando o working tree das
auditorias anteriores. Remote `origin` permaneceu inalterado.

## Ambiente e gates

| Item | Resultado |
|---|---|
| Python | 3.12.10, compatível com `>=3.11,<3.14` |
| Dependências | `pip check`: nenhuma dependência quebrada |
| Imports | projeto, DuckDB, pandas, Streamlit e Plotly aprovados |
| Ruff | check e format check aprovados |
| Whitespace Git | `git diff --check` aprovado |
| Testes | 350 aprovados; 0 falhos, skipped ou xfailed |
| Cobertura | 85,57% (gate 70%) |
| Bandit | aprovado; somente avisos informativos sobre `nosec` auditados |
| detect-secrets | zero achado nos arquivos versionados relevantes |
| pip-audit | nenhuma vulnerabilidade conhecida |
| Portabilidade | nenhuma referência versionada a `C:\Users`, AppData ou usuário local |

Não há dependência funcional de serviço externo depois da instalação.

## Pipeline end-to-end isolado

O pipeline foi executado em workspace temporário, com seed e configuração
oficiais, sem modificar o DuckDB de referência.

| Campo | Resultado |
|---|---|
| `run_id` | `RUN_20260730T165111_AEAC992C` |
| status | `success` |
| início | 30/07/2026 13:51:11 -03:00 |
| fim | 30/07/2026 13:51:53 -03:00 |
| duração | 42,449 s |
| etapas | 14 distintas, todas `success` |
| soma das etapas | 42,2406 s |
| overhead | 0,2084 s |
| linhas Raw | 56.140 |
| rejeitadas/quarentena | 17 |
| linhas do run | exatamente 1 |

O lifecycle `running → success` foi observado no fluxo real. A transição
controlada `running → failed`, com mesmo `run_id`, término, duração, ausência de
duplicação, exceção original propagada e nenhuma mensagem sensível persistida,
permanece coberta pelos testes automatizados.

## Raw e qualidade

| Raw | Linhas |
|---|---:|
| categories | 20 |
| customers | 6.002 |
| geography | 27 |
| order_items | 16.968 |
| orders | 12.000 |
| payments | 12.408 |
| products | 400 |
| returns | 714 |
| reviews | 7.521 |
| sellers | 80 |
| **Total** | **56.140** |

Qualidade do run: 110 regras, 81 aprovadas, 29 reprovadas, 30.175 ocorrências,
30.096 registros físicos únicos afetados e 17 registros em quarentena.
`occurrence_id` é único. Ocorrência, registro afetado e registro rejeitado não
foram confundidos.

## Silver, Gold e modelo

As cargas Silver/Gold concluíram sem erro. As chaves naturais canônicas de
pedido e review são únicas. Não foram encontrados órfãos em:

- item → pedido;
- pagamento → pedido;
- review → pedido;
- devolução → pedido;
- pedido → cliente;
- item → produto.

`vw_operational_funnel_orders` permanece com uma linha por `order_id`;
`vw_customer_experience_reviews`, uma por `review_id` válido; coortes, uma linha
por coorte × mês relativo; histórico de pipeline, uma por `run_id`; etapas, uma
por `run_id × stage_name`.

## Catálogo DuckDB

O catálogo atual possui:

- 31 tabelas físicas;
- 21 views SQL;
- 52 relações no total.

As 21 views são as views analíticas e técnicas criadas por `sql/views.sql`.
Referências anteriores a 22, 33 ou 35 views são evidências históricas de outras
etapas ou contagens informais de relações legíveis, não o catálogo atual. A
contagem vigente e não ambígua é 31 + 21 = 52.

## SQL e notebook

Foram executadas 34 consultas oficiais:

- 10 básicas;
- 10 intermediárias;
- 14 avançadas.

Todas passaram no DuckDB temporário. O notebook
`notebooks/exploratory_analysis.ipynb` possui 20 células — 13 de código e 7
Markdown — e executou de ponta a ponta sem erro em uma cópia temporária. Não há
caminhos absolutos no notebook nem outputs novos versionados.

## KPIs e identidades financeiras

| Métrica | Resultado |
|---|---:|
| Pedidos criados | 11.998 |
| Pedidos comerciais válidos | 11.124 |
| Clientes com pedidos válidos | 5.779 |
| Receita bruta | 1.984.969,15 |
| Descontos | 69.066,64 |
| Receita líquida | 1.915.902,51 |
| Reembolsos | 51.173,71 |
| Receita reconhecida | 1.864.728,80 |
| Lucro reconhecido | 719.593,51 |
| Margem reconhecida | 38,5897139573% |

Identidades aprovadas:

- receita bruta − descontos = receita líquida;
- receita líquida − reembolsos = receita reconhecida;
- receita reconhecida − custo reconhecido = lucro reconhecido;
- lucro reconhecido ÷ receita reconhecida = margem reconhecida.

## Funil e experiência

Funil cumulativo no grão de pedido:

| Estágio | Pedidos |
|---|---:|
| Criado | 11.998 |
| Pagamento aprovado | 11.998 |
| Enviado | 10.415 |
| Entregue | 9.780 |
| Avaliado | 7.518 |

Os 181 pedidos com categoria desconhecida são apenas o recorte
`category_key = 0`/“Sem categoria”; não são total do funil.

Experiência usa exclusivamente `vw_customer_experience_reviews`: 7.518 reviews
únicas, soma 27.791, média 3,696594839 e 21,415270% negativas. Não há expansão
por categoria, vendedor ou pagamento.

## Coortes

Foram confirmadas 18 coortes entre janeiro/2024 e junho/2025, 5.779 clientes nas
bases iniciais, M0 igual a 100% em todas, nenhum período incompleto e receita
atribuída de 1.864.728,80, com residual zero. Meses futuros permanecem ausentes.
A retenção ponderada do último mês completo é 7,095621%. `cohort_month` continua
derivado da primeira compra histórica e não é recalculado pelo filtro da página.

## Filtros, comparações e cache

Testes automatizados e dados reais cobriram filtros individuais, combinações e
zero registros: período, região, UF, categoria, vendedor, canal, pagamento,
status e RFM. KPIs, gráficos, tabelas e downloads recebem os frames filtrados.
Dimensões inexistentes em fontes agregadas/técnicas são declaradas, nunca
silenciosamente ignoradas.

Comparações confirmam mês civil anterior para mês completo, janela anterior
equivalente para período parcial, preservação das dimensões e tratamento seguro
de denominador anterior nulo/zero. Cache de leitura inclui caminho e fingerprint
do DuckDB; filtros são aplicados depois da leitura e não reutilizam resultados
de outro recorte.

## Downloads

Os 11 downloads foram revalidados: grão, filtros, unicidade, schema,
UTF-8-SIG, delimitador `;`, datas/timestamps ISO, medidas numéricas, nomes
portáteis, zero registros e ausência de chaves/caminhos internos.

O download de Vendas contém intencionalmente os 11.998 pedidos criados. Os 874
cancelados permanecem para análise operacional, mas somam zero de receita
reconhecida. O rótulo e a descrição agora explicitam esse universo; o KPI
comercial continua contando 11.124 pedidos válidos.

## Streamlit e apresentação

As dez rotas reais foram carregadas e inspecionadas: cards, gráficos, tabelas,
captions, alertas e 11 downloads presentes, sem traceback, NaN, Infinity ou
termos físicos desnecessários na visão executiva. Testes adicionais executam as
dez páginas com contexto totalmente vazio.

Foi encontrado um aviso cosmético do Streamlit: pesos de fonte 750/650 eram
inválidos e causavam fallback. A configuração foi corrigida isoladamente para
700/600 e uma nova instância carregou sem warnings. As escalas sequencial e
divergente têm sete stops por decisão de paleta; não houve aviso 7/10 nem impacto
em cálculo. A ampliação da paleta fica opcional para o redesign.

## Documentação e arquivos

README foi atualizado para 350 testes e 85,57% de cobertura. O status do projeto
passou a distinguir o catálogo atual das evidências históricas. O case study
agora registra 21 views SQL. Screenshots não foram alterados.

Arquivos modificados especificamente durante esta regressão:

- `.streamlit/config.toml`;
- `README.md`;
- `docs/DOWNLOADS_AUDIT.md`;
- `docs/PROJECT_STATUS.md`;
- `docs/case_study.md`;
- `docs/FINAL_REGRESSION_AUDIT.md`;
- `src/ecommerce_analytics/dashboard/pages.py`;
- `tests/unit/test_dashboard_downloads_audit.py`;
- `tests/unit/test_dashboard_empty_states.py`;
- `tests/unit/test_streamlit_config.py`.

As demais modificações já presentes pertencem às auditorias anteriores e foram
preservadas.

## Pendências

- **BLOQUEADOR:** nenhuma.
- **IMPORTANTE:** nenhuma.
- **COSMÉTICA:** screenshots serão refeitos após o redesign, conforme planejado.
- **OPCIONAL:** avaliar paletas com mais stops durante o redesign; não há bug
  funcional atual.

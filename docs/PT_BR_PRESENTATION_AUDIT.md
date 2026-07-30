# Auditoria de apresentação pt-BR

## Escopo

Auditoria exclusiva da camada visual das dez páginas Streamlit. Foram
preservados dados, seed, métricas, granularidades, filtros, SQL, modelo
dimensional, arquitetura, paleta e layout. O commit-base foi
`b767b0465b45a42ee7cee1d98faa5aa3963557a8`, na branch `main`.

## Contrato central

A apresentação é centralizada em
`src/ecommerce_analytics/dashboard/formatting.py`. Nomes físicos permanecem
inalterados no DuckDB, SQL, DataFrames canônicos e downloads técnicos.

| Tipo | Contrato visual |
|---|---|
| Moeda | `R$ 1.234.567,89`; negativos preservam o sinal; nulo = `—` |
| Percentual em fração | `0.3859` → `38,59%` |
| Percentual escalado | `38.59` → `38,59%`, mediante contrato explícito |
| Ponto percentual | `0.002` → `+0,20 p.p.` |
| Inteiro | `11998` → `11.998` |
| Decimal | nota com duas casas, como `3,70` |
| Data | `29/07/2026` |
| Data e hora | `29/07/2026 18:47` |
| Duração | `6,2 s`; `1 min 32 s`; `1 h 1 min 5 s` |
| Identificador | preservado como texto, sem separador de milhar |
| Nulo | `—` |

## Inventário de correções

### Navegação e textos

- “Cohorts e retenção” passou a “Coortes e retenção”.
- Títulos, mensagens vazias, metodologia, tooltips e arquivo de download da
  página de coortes usam a terminologia portuguesa.
- RFM permanece como sigla e suas regras não foram alteradas.

### Colunas

O mapa central cobre, entre outros:

- pedidos, clientes, produtos, vendedores e avaliações;
- datas de compra, aprovação, envio, entrega e devolução;
- receitas bruta, líquida e reconhecida;
- reembolsos, lucros, margens e taxas;
- canal, pagamento, status, região, UF, categoria e segmento RFM;
- execução, regra, ocorrência, severidade, quarentena e duração;
- coorte, mês de atividade, retenção e receita da coorte.

IDs continuam identificadores: `seller_id`, `customer_id` e `product_id` são
exibidos como “ID do vendedor”, “ID do cliente” e “ID do produto”.

### Valores categóricos

| Valor físico | Exibição |
|---|---|
| `mobile_app` | Aplicativo |
| `web` | Web |
| `marketplace` | Marketplace |
| `social_commerce` | Comércio social |
| `credit_card` / `debit_card` | Cartão de crédito / Cartão de débito |
| `success` / `failed` / `passed` | Concluído / Falhou / Aprovado |
| `delivered` / `shipped` / `canceled` | Entregue / Enviado / Cancelado |
| `warning` / `error` / `critical` / `info` | Aviso / Erro / Crítico / Informativo |

Booleanos são apresentados como “Sim”/“Não”. Em qualidade, a coluna de
quarentena usa “Em quarentena”/“Não está em quarentena”.

### Pipeline

As etapas reais são traduzidas somente na apresentação. Exemplos:

- `generate_demo` → Geração dos dados sintéticos;
- `validate_quality` → Validação de qualidade;
- `build_star_model` → Construção do modelo dimensional;
- `create_views` → Criação das views;
- `export_outputs` → Geração das exportações.

O valor físico continua disponível internamente e nos downloads.

### Tabelas, gráficos e filtros

- `localize_dataframe` aplica labels, moeda, percentuais, inteiros, decimais,
  datas, timestamps, durações e valores categóricos numa cópia visual.
- O DataFrame original não é modificado.
- Eixos, legendas e tooltips dos componentes compartilhados traduzem categorias.
- Tooltips monetários usam texto pt-BR.
- Filtros apresentam valores traduzidos por `format_func`, mantendo o valor
  físico selecionado.
- Downloads preservam conteúdo e granularidade já auditados; apenas nomes
  visuais seguros foram mantidos ou ajustados.

## Testes

`tests/unit/test_dashboard_pt_br.py` cobre:

- moeda positiva, negativa, zero, nula e Series;
- percentual em fração e em escala percentual;
- pontos percentuais;
- inteiros e decimais;
- data, datetime e durações;
- labels de colunas;
- canais, pagamentos, status e severidades;
- IDs preservados;
- tradução sem mutação do valor real;
- etapas do Pipeline traduzidas apenas visualmente.

Os testes preexistentes de semântica dos deltas e os renderizadores das dez
páginas permanecem como regressão.

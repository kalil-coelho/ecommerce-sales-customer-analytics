"""Relatório executivo derivado exclusivamente dos resultados processados."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def _brl(value: float) -> str:
    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%".replace(".", ",")


def _integer(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def write_executive_report(
    path: Path,
    *,
    snapshot: pd.DataFrame,
    monthly: pd.DataFrame,
    rfm: pd.DataFrame,
    abc_categories: pd.DataFrame,
    funnel: pd.DataFrame,
    quality_results: pd.DataFrame,
    run_id: str | None = None,
    period_start: pd.Timestamp | None = None,
    period_end: pd.Timestamp | None = None,
) -> Path:
    """Escreve achados e recomendações ligados à seed executada."""
    metrics = snapshot.iloc[0]
    recognized_column = "recognized_revenue" if "recognized_revenue" in monthly else "net_revenue"
    best_month = monthly.loc[monthly[recognized_column].idxmax()]
    top_category = abc_categories.iloc[0]
    at_risk = rfm.loc[rfm["rfm_segment"].isin(["Em risco", "Hibernando", "Perdidos"])]
    at_risk_value = float(at_risk["monetary_value"].sum())
    risk_count = int(at_risk["customer_key"].nunique())
    funnel_summary = (
        funnel.groupby(["stage_order", "stage_name"], as_index=False)[
            ["stage_count", "stage_loss_count"]
        ]
        .sum()
        .sort_values("stage_order")
    )
    loss_row = funnel_summary.loc[funnel_summary["stage_loss_count"].idxmax()]
    failed_rules = quality_results.loc[quality_results["status"].eq("failed")]
    critical_rows = int(
        quality_results.loc[
            quality_results["severity"].isin(["critical", "error"]), "occurrence_count"
        ].sum()
    )
    top_a_share = float(
        abc_categories.loc[abc_categories["abc_class"].eq("A"), "revenue"].sum()
        / max(abc_categories["revenue"].sum(), 1)
    )
    execution_id = run_id or (
        str(quality_results["run_id"].iloc[0])
        if "run_id" in quality_results and not quality_results.empty
        else "não informado"
    )
    start_label = (
        pd.Timestamp(period_start).date().isoformat()
        if period_start is not None and pd.notna(period_start)
        else f"{monthly['year_month'].min()}-01"
    )
    end_label = (
        pd.Timestamp(period_end).date().isoformat()
        if period_end is not None and pd.notna(period_end)
        else str(monthly["year_month"].max())
    )
    average_review_label = f"{float(metrics['average_review']):.2f}".replace(".", ",")
    report = f"""# Relatório executivo — demonstração sintética

## Contexto

Este relatório usa exclusivamente os dados fictícios gerados pela seed documentada do
projeto. Nenhum resultado representa uma empresa, pessoa ou transação real.

| Escopo | Valor |
|---|---|
| Execução | `{execution_id}` |
| Período analisado | {start_label} a {end_label} |

## Perguntas analisadas

- Como vendas, clientes e margem evoluem?
- Onde estão a concentração comercial e os riscos de retenção?
- Em que etapa do funil e da entrega surgem perdas?
- Qual é a condição de qualidade dos dados recebidos?

## Principais indicadores

| Indicador | Resultado da demonstração |
|---|---:|
| Receita líquida antes de devoluções | {_brl(float(metrics["net_revenue"]))} |
| Reembolsos concluídos | {_brl(float(metrics.get("refund_amount", 0)))} |
| Receita reconhecida após devoluções | {_brl(float(metrics.get("recognized_revenue", metrics["net_revenue"])))} |
| Pedidos válidos | {_integer(int(metrics["orders"]))} |
| Ticket médio | {_brl(float(metrics["average_ticket"]))} |
| Lucro reconhecido | {_brl(float(metrics.get("recognized_margin_value", metrics["margin_value"])))} |
| Margem reconhecida percentual | {_pct(float(metrics.get("recognized_margin_pct", metrics["margin_pct"])))} |
| Taxa de pedidos com devolução concluída | {_pct(float(metrics.get("return_rate", 0)))} |
| Taxa de recompra | {_pct(float(metrics["repeat_rate"]))} |
| Entregas no prazo | {_pct(float(metrics["on_time_rate"]))} |
| Cancelamento | {_pct(float(metrics["cancellation_rate"]))} |
| Avaliação média | {average_review_label} / 5 |

## Achados

1. Na demonstração sintética, **{best_month["year_month"]}** foi o mês de maior receita
   reconhecida após devoluções, com **{_brl(float(best_month[recognized_column]))}**.
2. A categoria **{top_category["category_name"]}** liderou a receita analisada, com
   **{_brl(float(top_category["revenue"]))}**.
3. As categorias classe A concentraram **{_pct(top_a_share)}** da receita de categorias;
   os limites 80%/95% são convenções analíticas deste projeto, não uma regra universal.
4. Foram identificados **{_integer(risk_count)}** clientes em segmentos de risco/hibernação/perda,
   associados a **{_brl(at_risk_value)}** de receita histórica demonstrativa.
5. A maior perda agregada do funil ocorreu na etapa **{loss_row["stage_name"]}**, com
   **{_integer(int(loss_row["stage_loss_count"]))}** ocorrências entre grupos analíticos.
6. A camada de qualidade registrou **{len(failed_rules)}** regras com ocorrências e
   **{_integer(critical_rows)}** ocorrências classificadas como erro ou crítica antes/depois
   do tratamento.

## Problemas e oportunidades

Os dados simulados indicam que concentração comercial, clientes inativos, devoluções e
perda no funil merecem monitoramento conjunto. Os problemas controlados de qualidade
demonstram por que KPIs não devem consumir diretamente a camada Raw.

## Recomendações acionáveis

1. Priorizar investigação comercial da categoria **{top_category["category_name"]}**,
   comparando sua margem, retenção e nível de concentração antes de ampliar investimento.
2. Criar uma régua de reativação para os **{_integer(risk_count)}** clientes em risco, começando
   pelos de maior valor monetário e recência intermediária.
3. Revisar a transição para **{loss_row["stage_name"]}**, segmentando por mês, categoria e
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
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path


def write_executive_summary(
    path: Path,
    *,
    snapshot: pd.DataFrame,
    monthly: pd.DataFrame,
    abc_categories: pd.DataFrame,
    run_id: str,
    period_start: pd.Timestamp,
    period_end: pd.Timestamp,
) -> Path:
    """Escreve um resumo curto, rastreável e pronto para leitura executiva."""
    metrics = snapshot.iloc[0]
    recognized_column = "recognized_revenue" if "recognized_revenue" in monthly else "net_revenue"
    best_month = monthly.loc[monthly[recognized_column].idxmax()]
    top_category = abc_categories.iloc[0]
    report = f"""# Resumo executivo

> Demonstração sintética reproduzível; não representa uma operação real.

| Escopo | Valor |
|---|---|
| Execução | `{run_id}` |
| Período | {pd.Timestamp(period_start).date().isoformat()} a {pd.Timestamp(period_end).date().isoformat()} |
| Pedidos válidos | {_integer(int(metrics["orders"]))} |
| Receita líquida antes de devoluções | {_brl(float(metrics["net_revenue"]))} |
| Reembolsos concluídos | {_brl(float(metrics.get("refund_amount", 0)))} |
| Receita reconhecida | {_brl(float(metrics.get("recognized_revenue", metrics["net_revenue"])))} |
| Lucro reconhecido | {_brl(float(metrics.get("recognized_margin_value", metrics["margin_value"])))} |
| Taxa de devolução | {_pct(float(metrics.get("return_rate", 0)))} |

## Leitura executiva

- **{best_month["year_month"]}** concentrou a maior receita reconhecida mensal:
  **{_brl(float(best_month[recognized_column]))}**.
- **{top_category["category_name"]}** foi a categoria líder no recorte analisado.
- A leitura comercial deve combinar receita reconhecida, margem, devoluções e canal;
  receita antes de devoluções isoladamente superestima o valor retido.

## Decisões sugeridas

1. Investigar categorias e canais com taxa de devolução acima da média antes de escalar mídia.
2. Priorizar clientes de maior valor nos segmentos de risco do RFM.
3. Usar somente as camadas Silver/Gold e as views auditadas para decisões e BI.

Os detalhes, ressalvas e recomendações completas estão em `reports/insights.md`.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path

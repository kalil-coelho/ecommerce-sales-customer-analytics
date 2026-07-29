"""Contrato financeiro compartilhado pelas páginas do dashboard."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ecommerce_analytics.dashboard.filtering import datetime_series
from ecommerce_analytics.dashboard.metrics import count_orders, safe_divide, total_metric


@dataclass(frozen=True, slots=True)
class FinancialMetrics:
    gross_revenue: float
    net_revenue: float
    recognized_revenue: float
    cost_of_goods_sold: float
    recognized_cost: float
    refunds: float
    gross_profit: float
    recognized_profit: float
    gross_margin_rate: float | None
    recognized_margin_rate: float | None
    average_ticket: float | None


@dataclass(frozen=True, slots=True)
class FinancialChanges:
    latest_recognized_revenue: float | None
    previous_recognized_revenue: float | None
    revenue_growth: float | None
    latest_recognized_profit: float | None
    previous_recognized_profit: float | None
    profit_growth: float | None
    latest_recognized_margin_rate: float | None
    previous_recognized_margin_rate: float | None
    margin_change_pp: float | None


def financial_metrics(frame: pd.DataFrame) -> FinancialMetrics:
    """Recalcula valores e taxas a partir de numeradores aditivos."""

    gross_revenue = total_metric(frame, "gross_revenue")
    net_revenue = total_metric(frame, "net_revenue")
    recognized_revenue = total_metric(frame, "recognized_revenue")
    cost = total_metric(frame, "cost_value")
    recognized_cost = total_metric(frame, "recognized_cost_value")
    refunds = total_metric(frame, "refund")
    gross_profit = total_metric(frame, "gross_profit")
    recognized_profit = total_metric(frame, "recognized_profit")
    if recognized_cost == 0 and recognized_revenue and recognized_profit:
        recognized_cost = recognized_revenue - recognized_profit
    return FinancialMetrics(
        gross_revenue=gross_revenue,
        net_revenue=net_revenue,
        recognized_revenue=recognized_revenue,
        cost_of_goods_sold=cost,
        recognized_cost=recognized_cost,
        refunds=refunds,
        gross_profit=gross_profit,
        recognized_profit=recognized_profit,
        gross_margin_rate=safe_divide(gross_profit, net_revenue),
        recognized_margin_rate=safe_divide(recognized_profit, recognized_revenue),
        average_ticket=safe_divide(net_revenue, float(count_orders(frame))),
    )


def monthly_financial_changes(frame: pd.DataFrame) -> FinancialChanges:
    """Compara os dois últimos meses do mesmo frame e da mesma definição."""

    period = datetime_series(frame, "month")
    if period.empty or not period.notna().any():
        period = datetime_series(frame, "date")
    if period.empty or not period.notna().any():
        return FinancialChanges(None, None, None, None, None, None, None, None, None)
    prepared = frame.copy()
    prepared["_finance_month"] = period.dt.to_period("M").dt.to_timestamp()
    monthly_rows: list[dict[str, float | pd.Timestamp | None]] = []
    for month, rows in prepared.groupby("_finance_month", sort=True):
        metrics = financial_metrics(rows)
        monthly_rows.append(
            {
                "month": month,
                "revenue": metrics.recognized_revenue,
                "profit": metrics.recognized_profit,
                "margin": metrics.recognized_margin_rate,
            }
        )
    monthly = pd.DataFrame(monthly_rows).sort_values("month")
    if monthly.empty:
        return FinancialChanges(None, None, None, None, None, None, None, None, None)
    current = monthly.iloc[-1]
    if len(monthly) < 2:
        return FinancialChanges(
            float(current["revenue"]),
            None,
            None,
            float(current["profit"]),
            None,
            None,
            float(current["margin"]) if pd.notna(current["margin"]) else None,
            None,
            None,
        )
    previous = monthly.iloc[-2]
    current_margin = float(current["margin"]) if pd.notna(current["margin"]) else None
    previous_margin = float(previous["margin"]) if pd.notna(previous["margin"]) else None
    return FinancialChanges(
        latest_recognized_revenue=float(current["revenue"]),
        previous_recognized_revenue=float(previous["revenue"]),
        revenue_growth=safe_divide(
            float(current["revenue"] - previous["revenue"]),
            float(previous["revenue"]),
        ),
        latest_recognized_profit=float(current["profit"]),
        previous_recognized_profit=float(previous["profit"]),
        profit_growth=safe_divide(
            float(current["profit"] - previous["profit"]),
            float(previous["profit"]),
        ),
        latest_recognized_margin_rate=current_margin,
        previous_recognized_margin_rate=previous_margin,
        margin_change_pp=(
            current_margin - previous_margin
            if current_margin is not None and previous_margin is not None
            else None
        ),
    )


def delta_color(value: float | None, *, higher_is_better: bool = True) -> str:
    """Escolhe a semântica do delta; níveis atuais não devem chamar esta função."""

    if value is None or value == 0:
        return "off"
    return "normal" if higher_is_better else "inverse"


def financial_reconciliation_table(
    frame: pd.DataFrame,
    *,
    source: str,
    filters: str = "Filtros globais aplicáveis",
) -> pd.DataFrame:
    """Expõe fórmula, numerador e denominador usados nos cards financeiros."""

    metrics = financial_metrics(frame)
    rows = (
        (
            "Receita bruta",
            metrics.gross_revenue,
            "SUM(gross_revenue)",
            metrics.gross_revenue,
            None,
            "Receita bruta",
        ),
        (
            "Receita líquida",
            metrics.net_revenue,
            "SUM(net_revenue)",
            metrics.net_revenue,
            None,
            "Receita líquida",
        ),
        (
            "Valor reembolsado",
            metrics.refunds,
            "SUM(refund_amount)",
            metrics.refunds,
            None,
            "Valor reembolsado",
        ),
        (
            "Receita reconhecida",
            metrics.recognized_revenue,
            "SUM(recognized_revenue)",
            metrics.recognized_revenue,
            None,
            "Receita reconhecida",
        ),
        (
            "Custo dos produtos vendidos",
            metrics.cost_of_goods_sold,
            "SUM(cost_value)",
            metrics.cost_of_goods_sold,
            None,
            "Custo dos produtos vendidos",
        ),
        (
            "Custo reconhecido",
            metrics.recognized_cost,
            "SUM(recognized_cost_value)",
            metrics.recognized_cost,
            None,
            "Custo reconhecido",
        ),
        (
            "Lucro bruto",
            metrics.gross_profit,
            "SUM(margin_value)",
            metrics.gross_profit,
            None,
            "Lucro bruto",
        ),
        (
            "Lucro reconhecido",
            metrics.recognized_profit,
            "SUM(recognized_margin_value)",
            metrics.recognized_profit,
            None,
            "Lucro reconhecido",
        ),
        (
            "Margem bruta %",
            metrics.gross_margin_rate,
            "SUM(margin_value) / SUM(net_revenue)",
            metrics.gross_profit,
            metrics.net_revenue,
            "Margem bruta %",
        ),
        (
            "Margem reconhecida %",
            metrics.recognized_margin_rate,
            "SUM(recognized_margin_value) / SUM(recognized_revenue)",
            metrics.recognized_profit,
            metrics.recognized_revenue,
            "Margem reconhecida %",
        ),
        (
            "Ticket médio",
            metrics.average_ticket,
            "SUM(net_revenue) / COUNT(DISTINCT order_id)",
            metrics.net_revenue,
            float(count_orders(frame)),
            "Ticket médio",
        ),
    )
    return pd.DataFrame(
        [
            {
                "metric": metric,
                "value": value,
                "formula": formula,
                "numerator": numerator,
                "denominator": denominator,
                "source": source,
                "filters": filters,
                "grain": "pedido válido; total do recorte",
                "dashboard_name": dashboard_name,
            }
            for metric, value, formula, numerator, denominator, dashboard_name in rows
        ]
    )

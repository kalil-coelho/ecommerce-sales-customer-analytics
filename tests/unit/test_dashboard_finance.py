"""Contrato financeiro e semântica visual do dashboard."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.components import MetricSlot
from ecommerce_analytics.dashboard.finance import (
    delta_color,
    financial_metrics,
    monthly_financial_changes,
)
from ecommerce_analytics.dashboard.formatting import (
    format_brl,
    format_delta_percent,
    format_percent,
    format_percentage_points,
)


@pytest.fixture
def finance_rows() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["P1", "P2"],
            "purchase_date": pd.to_datetime(["2025-01-10", "2025-02-10"]),
            "gross_revenue": [120.0, 240.0],
            "net_revenue": [100.0, 200.0],
            "recognized_revenue": [90.0, 180.0],
            "cost_amount": [60.0, 120.0],
            "recognized_cost_amount": [54.0, 108.0],
            "refund_amount": [10.0, 20.0],
            "margin_amount": [40.0, 80.0],
            "recognized_margin_amount": [36.0, 72.0],
            "valid_order_count": [1, 1],
        }
    )


def test_financial_formulas_and_denominators(finance_rows: pd.DataFrame) -> None:
    metrics = financial_metrics(finance_rows)
    assert metrics.gross_profit == 120
    assert metrics.recognized_profit == 108
    assert metrics.gross_margin_rate == pytest.approx(120 / 300)
    assert metrics.recognized_margin_rate == pytest.approx(108 / 270)
    assert metrics.average_ticket == pytest.approx(300 / 2)
    assert metrics.recognized_revenue == metrics.net_revenue - metrics.refunds
    assert metrics.recognized_profit == (metrics.recognized_revenue - metrics.recognized_cost)


def test_financial_rates_handle_zero_denominators() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["P0"],
            "net_revenue": [0.0],
            "recognized_revenue": [0.0],
            "margin_amount": [0.0],
            "recognized_margin_amount": [0.0],
        }
    )
    metrics = financial_metrics(frame)
    assert metrics.gross_margin_rate is None
    assert metrics.recognized_margin_rate is None


def test_monthly_changes_distinguish_percent_and_percentage_points(
    finance_rows: pd.DataFrame,
) -> None:
    changes = monthly_financial_changes(finance_rows)
    assert changes.revenue_growth == pytest.approx(1.0)
    assert changes.profit_growth == pytest.approx(1.0)
    assert changes.margin_change_pp == pytest.approx(0.0)


def test_financial_formatting_is_pt_br_and_semantically_explicit() -> None:
    assert format_brl(719593.51) == "R$ 719.593,51"
    assert format_percent(0.385897) == "38,6%"
    assert format_delta_percent(0.014) == "+1,4%"
    assert format_percentage_points(0.014) == "+1,4 p.p."
    assert format_percentage_points(-0.006) == "-0,6 p.p."


def test_metric_level_has_secondary_text_without_delta_arrow() -> None:
    class Container:
        def __init__(self) -> None:
            self.kwargs: dict[str, object] = {}
            self.captions: list[str] = []

        def metric(self, *_args: object, **kwargs: object) -> None:
            self.kwargs = kwargs

        def caption(self, value: str) -> None:
            self.captions.append(value)

    container = Container()
    MetricSlot(container).metric(
        "Lucro reconhecido",
        "R$ 719.593,51",
        secondary="Margem reconhecida: 38,6%",
    )
    assert "delta" not in container.kwargs
    assert container.captions == ["Margem reconhecida: 38,6%"]


def test_delta_semantics_follow_metric_direction() -> None:
    assert delta_color(0.1, higher_is_better=True) == "normal"
    assert delta_color(-0.1, higher_is_better=True) == "normal"
    assert delta_color(-0.1, higher_is_better=False) == "inverse"
    assert delta_color(None) == "off"

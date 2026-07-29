"""Testes do contrato visual compartilhado para comparações."""

from __future__ import annotations

import pytest

from ecommerce_analytics.dashboard.components import MetricSlot
from ecommerce_analytics.dashboard.formatting import format_brl, format_number
from ecommerce_analytics.dashboard.semantics import classify_comparison


@pytest.mark.parametrize(
    ("current", "previous", "direction", "arrow", "color", "streamlit_color"),
    [
        (110, 100, "increase", "up", "green", "normal"),
        (110, 100, "decrease", "up", "red", "inverse"),
        (90, 100, "decrease", "down", "green", "inverse"),
        (90, 100, "increase", "down", "red", "normal"),
    ],
)
def test_direction_and_favorability_are_independent(
    current: float,
    previous: float,
    direction: str,
    arrow: str,
    color: str,
    streamlit_color: str,
) -> None:
    result = classify_comparison(
        current_value=current,
        comparison_value=previous,
        unit="percent",
        calculation="relative",
        favorable_direction=direction,  # type: ignore[arg-type]
        comparison_reference="versus período anterior",
    )
    assert result.arrow == arrow
    assert result.color == color
    assert result.streamlit_delta_color == streamlit_color


def test_stability_after_rounding_is_neutral() -> None:
    result = classify_comparison(
        current_value=100.04,
        comparison_value=100,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus período anterior",
        decimals=1,
    )
    assert result.delta == 0
    assert result.display_delta == "0,0%"
    assert result.arrow == "stable"
    assert result.color == "neutral"
    assert result.streamlit_delta_color == "off"


@pytest.mark.parametrize(
    ("current", "previous"),
    [(100, None), (None, 100), (100, 0)],
)
def test_missing_or_zero_relative_baseline_has_no_delta(
    current: float | None,
    previous: float | None,
) -> None:
    result = classify_comparison(
        current_value=current,
        comparison_value=previous,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    assert result.comparable is False
    assert result.display_delta is None
    assert result.arrow == "none"
    assert result.color == "neutral"
    assert result.neutral_text == "Sem período anterior comparável"


@pytest.mark.parametrize(
    ("unit", "current", "previous", "calculation", "expected"),
    [
        ("percent", 93, 100, "relative", "-7,0%"),
        ("percentage_points", 0.389, 0.387, "difference", "+0,2 p.p."),
        ("currency", 125.5, 100, "difference", "+R$ 25,50"),
        ("days", 4.2, 5, "difference", "-0,8 dias"),
        ("hours", 10, 8, "difference", "+2,0 horas"),
        ("count", 8, 10, "difference", "-2"),
        ("score", 3.09, 3.70, "difference", "-0,61"),
    ],
)
def test_delta_units_are_explicit(
    unit: str,
    current: float,
    previous: float,
    calculation: str,
    expected: str,
) -> None:
    result = classify_comparison(
        current_value=current,
        comparison_value=previous,
        unit=unit,  # type: ignore[arg-type]
        calculation=calculation,  # type: ignore[arg-type]
        favorable_direction="increase",
        comparison_reference="versus referência",
        decimals=0 if unit == "count" else 2 if unit in {"currency", "score"} else 1,
    )
    assert result.display_delta == expected


def test_required_financial_cases() -> None:
    revenue = classify_comparison(
        current_value=94_552.22,
        comparison_value=101_717.32,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    profit = classify_comparison(
        current_value=36_808.54,
        comparison_value=39_401.48,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    margin = classify_comparison(
        current_value=0.389293,
        comparison_value=0.387363,
        unit="percentage_points",
        calculation="difference",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    assert (revenue.display_delta, revenue.arrow, revenue.color) == (
        "-7,0%",
        "down",
        "red",
    )
    assert (profit.display_delta, profit.arrow, profit.color) == (
        "-6,6%",
        "down",
        "red",
    )
    assert (margin.display_delta, margin.arrow, margin.color) == (
        "+0,2 p.p.",
        "up",
        "green",
    )


@pytest.mark.parametrize(
    ("name", "current", "previous", "direction", "arrow", "color"),
    [
        ("cancelamento", 0.08, 0.10, "decrease", "down", "green"),
        ("devolução", 0.07, 0.05, "decrease", "up", "red"),
        ("prazo", 4.2, 5.0, "decrease", "down", "green"),
        ("falhas", 8, 5, "decrease", "up", "red"),
    ],
)
def test_required_inverse_metrics(
    name: str,
    current: float,
    previous: float,
    direction: str,
    arrow: str,
    color: str,
) -> None:
    result = classify_comparison(
        current_value=current,
        comparison_value=previous,
        unit="count" if name == "falhas" else "days" if name == "prazo" else "percentage_points",
        calculation="difference",
        favorable_direction=direction,  # type: ignore[arg-type]
        comparison_reference="versus período anterior",
    )
    assert result.arrow == arrow
    assert result.color == color


def test_comparison_component_uses_exact_text_and_neutral_missing_state() -> None:
    class Container:
        def __init__(self) -> None:
            self.calls: list[dict[str, object]] = []
            self.captions: list[str] = []

        def metric(self, *_args: object, **kwargs: object) -> None:
            self.calls.append(kwargs)

        def caption(self, value: str) -> None:
            self.captions.append(value)

    container = Container()
    slot = MetricSlot(container)
    slot.comparison_metric(
        title="Receita",
        current_value=93,
        comparison_value=100,
        value_formatter=format_brl,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    slot.comparison_metric(
        title="Pedidos",
        current_value=10,
        comparison_value=None,
        value_formatter=format_number,
        unit="count",
        calculation="difference",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    assert container.calls[0]["delta"] == "-7,0%"
    assert container.calls[0]["delta_color"] == "normal"
    assert container.calls[0]["delta_description"] == "versus mês anterior"
    assert "delta" not in container.calls[1]
    assert container.captions == ["Sem período anterior comparável"]

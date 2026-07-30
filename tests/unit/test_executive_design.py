"""Contratos visuais exclusivos do Resumo executivo."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go

from ecommerce_analytics.dashboard.components import DashboardContext
from ecommerce_analytics.dashboard.executive_design import (
    EXECUTIVE_CHART_HEIGHT,
    EXECUTIVE_CSS,
    compact_brl_axis,
    executive_display_end_date,
    format_compact_brl,
    localize_executive_categories,
    style_executive_figure,
)
from ecommerce_analytics.dashboard.models import GlobalFilters


def test_executive_css_has_compact_metric_and_responsive_breakpoints() -> None:
    assert 'div[data-testid="stMetric"]' in EXECUTIVE_CSS
    assert "min-height: 112px" in EXECUTIVE_CSS
    assert "@media (max-width: 1180px)" in EXECUTIVE_CSS
    assert "@media (max-width: 860px)" in EXECUTIVE_CSS


def test_executive_css_is_scoped_by_route_mounting_not_shared_module() -> None:
    assert ".exec-hero" in EXECUTIVE_CSS
    assert ".exec-section" in EXECUTIVE_CSS
    assert "sidebar" not in EXECUTIVE_CSS.casefold()


def test_executive_figure_theme_preserves_trace_data() -> None:
    figure = go.Figure(go.Scatter(x=[1, 2], y=[10, 20], name="Receita"))

    themed = style_executive_figure(figure)

    assert list(themed.data[0].x) == [1, 2]
    assert list(themed.data[0].y) == [10, 20]
    assert themed.layout.height == EXECUTIVE_CHART_HEIGHT
    assert themed.layout.margin.t == 50


def test_executive_figure_theme_enables_axis_automargins() -> None:
    themed = style_executive_figure(go.Figure(go.Bar(x=[1], y=["Categoria extensa"])))

    assert themed.layout.xaxis.automargin is True
    assert themed.layout.yaxis.automargin is True


def test_executive_period_displays_day_before_exclusive_rfm_reference() -> None:
    context = DashboardContext(
        frames={
            "vw_sales_overview": pd.DataFrame(
                {"purchase_date": pd.to_datetime(["2025-06-29", "2025-06-30"])}
            ),
            "vw_rfm_segments": pd.DataFrame(
                {"reference_date": pd.to_datetime(["2025-07-01"])}
            ),
        },
        available_relations=("vw_sales_overview", "vw_rfm_segments"),
        filters=GlobalFilters(
            start_date=date(2024, 1, 1),
            end_date=date(2025, 7, 1),
        ),
    )

    assert executive_display_end_date(context) == date(2025, 6, 30)
    assert context.filters.end_date == date(2025, 7, 1)


def test_executive_period_preserves_regular_inclusive_end_date() -> None:
    context = DashboardContext(
        frames={
            "vw_sales_overview": pd.DataFrame(
                {"purchase_date": pd.to_datetime(["2025-06-30"])}
            ),
            "vw_rfm_segments": pd.DataFrame(
                {"reference_date": pd.to_datetime(["2025-07-01"])}
            ),
        },
        available_relations=("vw_sales_overview", "vw_rfm_segments"),
        filters=GlobalFilters(end_date=date(2025, 6, 30)),
    )

    assert executive_display_end_date(context) == date(2025, 6, 30)


def test_executive_categories_are_localized_on_a_copy() -> None:
    canonical = pd.DataFrame(
        {"dimension": ["Beleza E Saude", "Casa E Decoracao", "Informatica", "Relogios"]}
    )

    localized = localize_executive_categories(canonical)

    assert localized["dimension"].tolist() == [
        "Beleza e Saúde",
        "Casa e Decoração",
        "Informática",
        "Relógios",
    ]
    assert canonical["dimension"].tolist()[0] == "Beleza E Saude"


def test_compact_brl_axis_uses_portuguese_suffix_without_changing_values() -> None:
    figure = go.Figure(go.Bar(x=[55_000, 110_000], y=["A", "B"]))

    localized = compact_brl_axis(figure, axis="x")

    assert list(localized.data[0].x) == [55_000, 110_000]
    assert all("k" not in label for label in localized.layout.xaxis.ticktext)
    assert any("mil" in label for label in localized.layout.xaxis.ticktext)
    assert format_compact_brl(1_500_000) == "R$ 1,5 mi"

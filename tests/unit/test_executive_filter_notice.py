"""Contratos de apresentação do aviso de filtros no Resumo executivo."""

from __future__ import annotations

from datetime import date

from ecommerce_analytics.dashboard.filter_notice import (
    executive_filter_notice_details,
    materially_selected_filters,
    relevant_filter_limitations,
)
from ecommerce_analytics.dashboard.models import GlobalFilters


def test_default_full_period_does_not_trigger_executive_notice() -> None:
    filters = GlobalFilters(
        start_date=date(2024, 1, 1),
        end_date=date(2025, 7, 1),
    )

    active = materially_selected_filters(
        filters,
        default_start=date(2024, 1, 1),
        default_end=date(2025, 7, 1),
    )

    assert active == ()


def test_narrowed_period_remains_materially_selected() -> None:
    filters = GlobalFilters(
        start_date=date(2025, 1, 1),
        end_date=date(2025, 6, 30),
    )

    active = materially_selected_filters(
        filters,
        default_start=date(2024, 1, 1),
        default_end=date(2025, 7, 1),
    )

    assert active == ("period",)


def test_notice_uses_only_incompatibilities_caused_by_active_selection() -> None:
    incompatible = {
        "vw_category_performance": ("period", "region"),
        "vw_customer_summary": ("period",),
    }

    relevant = relevant_filter_limitations(incompatible, ("region",))

    assert relevant == {"vw_category_performance": ("region",)}


def test_notice_details_never_expose_physical_relation_names() -> None:
    limitations = {
        "vw_category_performance": ("period",),
        "vw_customer_summary": ("category",),
        "vw_review_analysis": ("seller",),
    }

    details = executive_filter_notice_details(limitations)
    rendered = " ".join(details)

    assert details == (
        "Análise por categoria: Período",
        "Indicadores de avaliação: Vendedor",
        "Indicadores de clientes: Categoria",
    )
    assert "vw_" not in rendered

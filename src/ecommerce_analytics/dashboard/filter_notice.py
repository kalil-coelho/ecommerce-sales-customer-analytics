"""Apresentação executiva das limitações de filtros, sem expor relações físicas."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from ecommerce_analytics.dashboard.filtering import FILTER_LABELS, selected_filter_names
from ecommerce_analytics.dashboard.models import GlobalFilters

EXECUTIVE_COMPONENT_LABELS = {
    "vw_sales_overview": "Indicadores comerciais",
    "vw_monthly_revenue": "Tendência mensal",
    "vw_customer_summary": "Indicadores de clientes",
    "vw_category_performance": "Análise por categoria",
    "vw_delivery_performance": "Indicadores de entrega",
    "vw_cancellation_analysis": "Indicadores de cancelamento",
    "vw_review_analysis": "Indicadores de avaliação",
    "vw_customer_experience_reviews": "Experiência do cliente",
}


def materially_selected_filters(
    filters: GlobalFilters,
    *,
    default_start: date | None,
    default_end: date | None,
) -> tuple[str, ...]:
    """Desconsidera a janela completa padrão como ação explícita do usuário."""

    selected = list(selected_filter_names(filters))
    is_default_period = (
        filters.start_date == default_start and filters.end_date == default_end
    )
    if is_default_period and "period" in selected:
        selected.remove("period")
    return tuple(selected)


def relevant_filter_limitations(
    incompatible: Mapping[str, tuple[str, ...]],
    active_filters: tuple[str, ...],
) -> dict[str, tuple[str, ...]]:
    """Mantém somente limitações causadas por filtros materialmente ativos."""

    active = set(active_filters)
    return {
        relation: relevant
        for relation, names in incompatible.items()
        if (relevant := tuple(name for name in names if name in active))
    }


def executive_filter_notice_details(
    limitations: Mapping[str, tuple[str, ...]],
) -> tuple[str, ...]:
    """Agrupa detalhes por componente com linguagem de negócio."""

    grouped: dict[str, set[str]] = {}
    for relation, names in limitations.items():
        component = EXECUTIVE_COMPONENT_LABELS.get(relation, "Outros indicadores")
        grouped.setdefault(component, set()).update(
            FILTER_LABELS.get(name, name) for name in names
        )
    return tuple(
        f"{component}: {', '.join(sorted(names))}"
        for component, names in sorted(grouped.items())
    )

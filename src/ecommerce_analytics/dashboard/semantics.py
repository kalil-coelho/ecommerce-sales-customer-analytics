"""Semântica centralizada para comparações visuais do dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from ecommerce_analytics.dashboard.formatting import (
    format_brl,
    format_number,
    format_percentage_points,
)

ComparisonKind = Literal["relative", "difference"]
DeltaUnit = Literal["percent", "percentage_points", "currency", "days", "hours", "count", "score"]
FavorableDirection = Literal["increase", "decrease"]
ArrowDirection = Literal["up", "down", "stable", "none"]
SemanticColor = Literal["green", "red", "neutral"]


@dataclass(frozen=True, slots=True)
class DeltaSemantics:
    """Resultado auditável usado pelo card e pelos testes."""

    current_value: float | None
    comparison_value: float | None
    delta: float | None
    unit: DeltaUnit
    favorable_direction: FavorableDirection
    comparison_reference: str
    display_delta: str | None
    arrow: ArrowDirection
    color: SemanticColor
    streamlit_delta_color: Literal["normal", "inverse", "off"]
    comparable: bool
    neutral_text: str | None = None


def _is_missing(value: float | int | None) -> bool:
    return value is None or bool(pd.isna(value))


def _display_threshold(unit: DeltaUnit, decimals: int) -> float:
    """Menor movimento que sobrevive ao arredondamento configurado."""

    scale = 100.0 if unit in {"percent", "percentage_points"} else 1.0
    return 0.5 * 10 ** (-decimals) / scale


def _format_delta(value: float, unit: DeltaUnit, decimals: int) -> str:
    sign = "+" if value > 0 else ""
    if unit == "percent":
        return f"{sign}{format_number(value * 100, decimals=decimals)}%"
    if unit == "percentage_points":
        return format_percentage_points(value, decimals=decimals)
    if unit == "currency":
        rendered = format_brl(abs(value), decimals=decimals)
        return f"{'+' if value > 0 else '-' if value < 0 else ''}{rendered}"
    if unit == "days":
        suffix = "dia" if round(abs(value), decimals) == 1 else "dias"
        return f"{sign}{format_number(value, decimals=decimals)} {suffix}"
    if unit == "hours":
        suffix = "hora" if round(abs(value), decimals) == 1 else "horas"
        return f"{sign}{format_number(value, decimals=decimals)} {suffix}"
    if unit == "count":
        return f"{sign}{format_number(value, decimals=decimals)}"
    return f"{sign}{format_number(value, decimals=decimals)}"


def classify_comparison(
    *,
    current_value: float | int | None,
    comparison_value: float | int | None,
    unit: DeltaUnit,
    calculation: ComparisonKind,
    favorable_direction: FavorableDirection,
    comparison_reference: str,
    decimals: int = 1,
    null_text: str = "Sem período anterior comparável",
) -> DeltaSemantics:
    """Calcula delta, seta e favorabilidade sem confundir nível com variação."""

    current = None if _is_missing(current_value) else float(current_value)
    previous = None if _is_missing(comparison_value) else float(comparison_value)
    invalid_denominator = calculation == "relative" and previous == 0
    if current is None or previous is None or invalid_denominator:
        return DeltaSemantics(
            current_value=current,
            comparison_value=previous,
            delta=None,
            unit=unit,
            favorable_direction=favorable_direction,
            comparison_reference=comparison_reference,
            display_delta=None,
            arrow="none",
            color="neutral",
            streamlit_delta_color="off",
            comparable=False,
            neutral_text=null_text,
        )

    delta = current - previous
    if calculation == "relative":
        delta /= previous
    if abs(delta) < _display_threshold(unit, decimals):
        delta = 0.0

    if delta == 0:
        arrow: ArrowDirection = "stable"
        color: SemanticColor = "neutral"
        streamlit_color: Literal["normal", "inverse", "off"] = "off"
    else:
        arrow = "up" if delta > 0 else "down"
        favorable = (delta > 0) == (favorable_direction == "increase")
        color = "green" if favorable else "red"
        streamlit_color = "normal" if favorable_direction == "increase" else "inverse"

    return DeltaSemantics(
        current_value=current,
        comparison_value=previous,
        delta=delta,
        unit=unit,
        favorable_direction=favorable_direction,
        comparison_reference=comparison_reference,
        display_delta=_format_delta(delta, unit, decimals),
        arrow=arrow,
        color=color,
        streamlit_delta_color=streamlit_color,
        comparable=True,
    )


__all__ = ["DeltaSemantics", "classify_comparison"]

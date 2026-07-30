"""Sistema visual restrito à página Resumo executivo."""

from __future__ import annotations

from datetime import date, timedelta
from html import escape
from math import ceil, floor, log10
from numbers import Real

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ecommerce_analytics.dashboard.components import DashboardContext, _filter_summary
from ecommerce_analytics.dashboard.constants import COLORS
from ecommerce_analytics.dashboard.filtering import datetime_series
from ecommerce_analytics.dashboard.formatting import format_date

EXECUTIVE_CHART_HEIGHT = 330
EXECUTIVE_CSS = """
<style>
.stMainBlockContainer { max-width: 1480px; padding-top: 1.25rem; padding-bottom: 2rem; }
.exec-hero {
  border: 1px solid rgba(148,163,184,.28); border-radius: 16px;
  padding: 1.05rem 1.2rem; margin: 0 0 .8rem;
  background: radial-gradient(circle at 92% 0%,rgba(37,99,235,.10),transparent 34%),
              linear-gradient(135deg,rgba(248,250,252,.96),rgba(255,255,255,.96));
}
.exec-hero__eyebrow {
  color: #2563eb; font-size: .72rem; font-weight: 750;
  letter-spacing: .09em; margin-bottom: .25rem; text-transform: uppercase;
}
.exec-hero h1 {
  color: #172033; font-size: clamp(1.72rem,2.2vw,2.35rem);
  letter-spacing: -.035em; line-height: 1.08; margin: 0;
}
.exec-hero__subtitle { color: #536177; font-size: .92rem; margin: .36rem 0 .7rem; }
.exec-hero__meta {
  align-items: center; color: #536177; display: flex; flex-wrap: wrap;
  font-size: .75rem; gap: .32rem .7rem;
}
.exec-hero__badge {
  background: #e8f0ff; border: 1px solid #c9dafd; border-radius: 999px;
  color: #1e4fa8; font-weight: 650; padding: .2rem .55rem;
}
.exec-section { margin: 1.1rem 0 .45rem; }
.exec-section h2 {
  color: #1d293d; font-size: 1.06rem; letter-spacing: -.012em;
  line-height: 1.25; margin: 0 0 .12rem;
}
.exec-section p { color: #66758b; font-size: .79rem; margin: 0; }
div[data-testid="stMetric"] {
  min-height: 112px; padding: .78rem .9rem;
  border-color: rgba(148,163,184,.30); border-radius: 13px;
  box-shadow: 0 1px 2px rgba(15,23,42,.035);
}
div[data-testid="stMetricLabel"] { color: #607087; font-size: .78rem; min-height: 1.25rem; }
div[data-testid="stMetricValue"] {
  color: #172033; font-size: clamp(1.28rem,1.75vw,1.72rem); letter-spacing: -.025em;
}
div[data-testid="stMetricDelta"] { font-size: .72rem; }
.st-key-executive_pulse div[data-testid="stMetric"] {
  min-height: 92px; padding-top: .62rem; padding-bottom: .62rem;
}
.st-key-executive_pulse [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(n+2)
div[data-testid="stMetric"] { height: 96px; min-height: 96px; }
.exec-profit-card {
  border: 1px solid rgba(148,163,184,.30); border-radius: 13px;
  box-shadow: 0 1px 2px rgba(15,23,42,.035); min-height: 112px;
  padding: .78rem .9rem;
}
.exec-profit-card__label { color: #607087; font-size: .78rem; margin-bottom: .28rem; }
.exec-profit-card__value {
  color: #172033; font-size: clamp(1.28rem,1.75vw,1.72rem);
  letter-spacing: -.025em; line-height: 1.2;
}
.exec-profit-card__secondary {
  color: #66758b; font-size: .72rem; margin-top: .38rem;
}
div[data-testid="stPlotlyChart"] {
  border: 1px solid rgba(148,163,184,.25); border-radius: 14px; overflow: hidden;
}
div[data-testid="stAlert"] { border-radius: 11px; min-height: 76px; padding: .72rem .82rem; }
div[data-testid="stCaptionContainer"] { color: #66758b; }
.st-key-executive_download { margin-bottom: -1.8rem; }
@media (max-width: 1180px) {
  .stMainBlockContainer { padding-left: 1.15rem; padding-right: 1.15rem; }
  .exec-hero { padding: .9rem 1rem; }
  div[data-testid="stMetric"] { min-height: 106px; padding: .7rem .75rem; }
}
@media (max-width: 860px) {
  .exec-hero__meta { align-items: flex-start; flex-direction: column; }
  div[data-testid="stMetricValue"] { font-size: 1.25rem; }
}
</style>
"""


def apply_executive_styles() -> None:
    """Monta os tokens e ajustes sem alterar as demais rotas."""

    st.html(EXECUTIVE_CSS)


def executive_header(context: DashboardContext) -> None:
    """Renderiza cabeçalho compacto com o contexto operacional visível."""

    period = "todo o histórico"
    if context.filters and context.filters.start_date and context.filters.end_date:
        display_end = executive_display_end_date(context)
        period = (
            f"{format_date(context.filters.start_date)} a "
            f"{format_date(display_end)}"
        )
    st.html(
        f"""
        <header class="exec-hero">
          <div class="exec-hero__eyebrow">Visão gerencial</div>
          <h1>Resumo executivo</h1>
          <p class="exec-hero__subtitle">
            Desempenho comercial, base de clientes e sinais operacionais no recorte atual.
          </p>
          <div class="exec-hero__meta">
            <span class="exec-hero__badge">Dados sintéticos</span>
            <span><strong>Período:</strong> {escape(period)}</span>
            <span><strong>Filtros:</strong> {escape(_filter_summary(context.filters))}</span>
            <span><strong>Atualizado:</strong> {escape(format_date(context.updated_at))}</span>
          </div>
        </header>
        """
    )


def executive_section(title: str, description: str) -> None:
    """Cria títulos compactos e semanticamente hierárquicos."""

    st.html(
        f'<section class="exec-section"><h2>{escape(title)}</h2>'
        f"<p>{escape(description)}</p></section>"
    )


def executive_profit_card(container: object, *, value: str, margin: str) -> None:
    """Integra lucro e margem sem aplicar semântica direcional à margem."""

    container.html(
        f"""
        <div class="exec-profit-card">
          <div class="exec-profit-card__label">Lucro reconhecido</div>
          <div class="exec-profit-card__value">{escape(value)}</div>
          <div class="exec-profit-card__secondary">Margem reconhecida: {escape(margin)}</div>
        </div>
        """
    )


def executive_display_end_date(context: DashboardContext) -> date | None:
    """Converte a data de referência RFM exclusiva no último dia comercial exibível."""

    if context.filters is None or context.filters.end_date is None:
        return None
    selected_end = context.filters.end_date
    sales_dates = datetime_series(context.frame("vw_sales_overview"), "date").dropna()
    rfm_dates = datetime_series(context.frame("vw_rfm_segments"), "date").dropna()
    if sales_dates.empty or rfm_dates.empty:
        return selected_end
    sales_end = sales_dates.max().date()
    is_exclusive_rfm_boundary = (
        rfm_dates.eq(pd.Timestamp(selected_end)).any()
        and sales_end == selected_end - timedelta(days=1)
    )
    return sales_end if is_exclusive_rfm_boundary else selected_end


EXECUTIVE_CATEGORY_LABELS = {
    "beleza e saude": "Beleza e Saúde",
    "casa e decoracao": "Casa e Decoração",
    "informatica": "Informática",
    "relogios": "Relógios",
}


def localize_executive_categories(frame: pd.DataFrame) -> pd.DataFrame:
    """Localiza categorias em uma cópia usada somente pelo gráfico executivo."""

    localized = frame.copy()
    if "dimension" in localized:
        localized["dimension"] = localized["dimension"].map(
            lambda value: EXECUTIVE_CATEGORY_LABELS.get(
                str(value).strip().casefold(),
                value,
            )
        )
    return localized


def format_compact_brl(value: float) -> str:
    """Formata ticks monetários compactos com sufixos pt-BR."""

    absolute = abs(value)
    if absolute >= 1_000_000:
        scaled, suffix = value / 1_000_000, "mi"
    elif absolute >= 1_000:
        scaled, suffix = value / 1_000, "mil"
    else:
        return f"R$ {value:,.0f}".replace(",", ".")
    decimals = 0 if abs(scaled) >= 10 or float(scaled).is_integer() else 1
    rendered = f"{scaled:.{decimals}f}".replace(".", ",")
    return f"R$ {rendered} {suffix}"


def compact_brl_axis(figure: go.Figure, *, axis: str) -> go.Figure:
    """Define ticks monetários pt-BR sem modificar os valores das séries."""

    values: list[float] = []
    for trace in figure.data:
        raw_values = trace.x if axis == "x" else trace.y
        values.extend(
            float(value)
            for value in raw_values
            if isinstance(value, Real) and pd.notna(value)
        )
    if not values or max(values) <= 0:
        return figure
    maximum = max(values)
    rough_step = maximum / 4
    magnitude = 10 ** floor(log10(rough_step))
    normalized = rough_step / magnitude
    nice = next(step for step in (1, 2, 2.5, 5, 10) if step >= normalized)
    step = nice * magnitude
    ceiling = ceil(maximum / step) * step
    ticks = [index * step for index in range(round(ceiling / step) + 1)]
    updater = figure.update_xaxes if axis == "x" else figure.update_yaxes
    updater(tickmode="array", tickvals=ticks, ticktext=[format_compact_brl(v) for v in ticks])
    return figure


def style_executive_figure(figure: go.Figure) -> go.Figure:
    """Compacta uma figura já tematizada, preservando todos os dados."""

    figure.update_layout(
        height=EXECUTIVE_CHART_HEIGHT,
        margin={"l": 14, "r": 14, "t": 50, "b": 18},
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["paper"],
        title_font={"size": 15, "color": COLORS["ink"]},
        font={"family": "Inter, Segoe UI, sans-serif", "size": 11},
        hoverlabel={"font": {"family": "Inter, Segoe UI, sans-serif"}},
    )
    figure.update_xaxes(automargin=True)
    figure.update_yaxes(automargin=True)
    return figure

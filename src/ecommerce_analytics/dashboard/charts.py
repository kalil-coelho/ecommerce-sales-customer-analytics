"""Padrão visual compartilhado para figuras Plotly."""

from __future__ import annotations

from collections.abc import Iterable

import plotly.graph_objects as go

from ecommerce_analytics.dashboard.constants import CHART_SEQUENCE, COLORS

PLOTLY_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d",
        "autoScale2d",
    ],
}


def style_figure(
    figure: go.Figure,
    *,
    title: str,
    height: int = 370,
    show_legend: bool = False,
    hovermode: str = "closest",
) -> go.Figure:
    """Aplica o tema visual do projeto sem alterar os dados."""

    figure.update_layout(
        title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 17}},
        template="plotly_white",
        height=height,
        margin={"l": 18, "r": 18, "t": 58, "b": 24},
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["paper"],
        font={"family": "Inter, Segoe UI, sans-serif", "color": COLORS["ink"]},
        colorway=list(CHART_SEQUENCE),
        showlegend=show_legend,
        hovermode=hovermode,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "xanchor": "right",
            "x": 1,
        },
    )
    figure.update_xaxes(
        showgrid=False,
        linecolor=COLORS["grid"],
        tickfont={"color": COLORS["muted"]},
        title_font={"color": COLORS["muted"]},
    )
    figure.update_yaxes(
        gridcolor=COLORS["grid"],
        zeroline=False,
        tickfont={"color": COLORS["muted"]},
        title_font={"color": COLORS["muted"]},
    )
    return figure


def empty_figure(title: str, message: str = "Sem dados para os filtros selecionados.") -> go.Figure:
    """Figura vazia com mensagem explicativa, sem eixo residual."""

    figure = go.Figure()
    figure.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"size": 14, "color": COLORS["muted"]},
    )
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    return style_figure(figure, title=title, height=300)


def brl_hover(values: Iterable[float]) -> list[str]:
    """Gera rótulos monetários pt-BR para tooltips."""

    labels: list[str] = []
    for value in values:
        rendered = f"{float(value):,.2f}"
        rendered = rendered.replace(",", "\0").replace(".", ",").replace("\0", ".")
        labels.append(f"R$ {rendered}")
    return labels

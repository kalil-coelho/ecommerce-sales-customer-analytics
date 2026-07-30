"""Componentes visuais compartilhados entre as páginas."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from numbers import Real

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ecommerce_analytics.dashboard.charts import PLOTLY_CONFIG, style_figure
from ecommerce_analytics.dashboard.constants import COLORS
from ecommerce_analytics.dashboard.formatting import (
    dataframe_to_csv,
    format_brl,
    format_date,
    format_number,
    format_percent,
    localize_dataframe,
    localize_value,
)
from ecommerce_analytics.dashboard.models import GlobalFilters
from ecommerce_analytics.dashboard.semantics import (
    ComparisonKind,
    DeltaSemantics,
    DeltaUnit,
    FavorableDirection,
    classify_comparison,
)

_DOWNLOAD_FILENAME = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*\.csv$")


@dataclass(frozen=True)
class DashboardContext:
    """Dados filtrados e metadados necessários para renderizar uma página."""

    frames: Mapping[str, pd.DataFrame]
    available_relations: tuple[str, ...]
    previous_frames: Mapping[str, pd.DataFrame] | None = None
    filters: GlobalFilters | None = None
    updated_at: pd.Timestamp | None = None

    def frame(self, relation: str) -> pd.DataFrame:
        """Retorna uma relação ou um frame vazio quando indisponível."""

        return self.frames.get(relation, pd.DataFrame())

    def has_relation(self, relation: str) -> bool:
        """Diferencia uma relação carregada e vazia de uma relação ausente."""

        return relation in self.frames

    def comparison_frame(self, relation: str) -> pd.DataFrame:
        """Une período anterior e atual, já com as mesmas dimensões filtradas."""

        current = self.frame(relation)
        if self.previous_frames is None:
            return current
        previous = self.previous_frames.get(relation, pd.DataFrame())
        if previous.empty:
            return current
        return pd.concat([previous, current], ignore_index=True)


def _filter_summary(filters: GlobalFilters | None) -> str:
    if filters is None:
        return "Visão completa"
    selections = (
        ("UF", filters.states or filters.geography),
        ("região", filters.regions),
        ("categoria", filters.categories),
        ("subcategoria", filters.subcategories),
        ("vendedor", filters.sellers),
        ("status", filters.statuses),
        ("segmento", filters.rfm_segments),
        ("pagamento", filters.payment_types),
        ("canal", filters.sales_channels),
    )
    active = [f"{label}: {len(values)}" for label, values in selections if values]
    return " · ".join(active) if active else "Sem filtros dimensionais"


def page_header(title: str, subtitle: str) -> None:
    """Cria o cabeçalho textual padrão de uma página."""

    context = st.session_state.get("_dashboard_context")
    with st.container(border=True):
        left, right = st.columns([4, 2], vertical_alignment="top")
        left.title(title)
        left.caption(subtitle)
        if isinstance(context, DashboardContext):
            period = ""
            if context.filters and context.filters.start_date and context.filters.end_date:
                period = (
                    f"{format_date(context.filters.start_date)} a "
                    f"{format_date(context.filters.end_date)}"
                )
            right.badge("Dados sintéticos", icon=":material/science:")
            right.caption(
                f"Período: {period or 'todo o histórico'}  \n"
                f"{_filter_summary(context.filters)}  \n"
                f"Atualizado em {format_date(context.updated_at)}"
            )


class MetricSlot:
    """Adapter que mantém a API de ``st.metric`` com o card oficial."""

    def __init__(self, container: object) -> None:
        self.container = container

    def metric(self, *args: object, **kwargs: object) -> object:
        secondary = kwargs.pop("secondary", None)
        kwargs.setdefault("border", True)
        kwargs.setdefault("width", "stretch")
        result = self.container.metric(*args, **kwargs)
        if secondary:
            self.container.caption(str(secondary))
        return result

    def comparison_metric(
        self,
        *,
        title: str,
        current_value: float | int | None,
        comparison_value: float | int | None,
        value_formatter: Callable[[float | int | None], str],
        unit: DeltaUnit,
        calculation: ComparisonKind,
        favorable_direction: FavorableDirection,
        comparison_reference: str,
        decimals: int = 1,
        null_text: str = "Sem período anterior comparável",
    ) -> DeltaSemantics:
        """Renderiza nível e comparação com seta matemática e cor de favorabilidade."""

        semantics = classify_comparison(
            current_value=current_value,
            comparison_value=comparison_value,
            unit=unit,
            calculation=calculation,
            favorable_direction=favorable_direction,
            comparison_reference=comparison_reference,
            decimals=decimals,
            null_text=null_text,
        )
        kwargs: dict[str, object] = {}
        if semantics.comparable:
            kwargs = {
                "delta": semantics.display_delta,
                "delta_color": semantics.streamlit_delta_color,
                "delta_description": semantics.comparison_reference,
            }
        self.metric(title, value_formatter(current_value), **kwargs)
        if not semantics.comparable and semantics.neutral_text:
            self.container.caption(semantics.neutral_text)
        return semantics


def section_header(title: str, description: str | None = None) -> None:
    """Cria um cabeçalho de seção compacto."""

    st.subheader(title)
    if description:
        st.caption(description)


def plot(figure: go.Figure) -> None:
    """Renderiza Plotly com configuração consistente."""

    st.plotly_chart(figure, width="stretch", config=PLOTLY_CONFIG)


def no_data(message: str = "Não há dados para os filtros selecionados.") -> None:
    """Mostra um estado vazio visível e acionável."""

    st.info(f"{message} Ajuste os filtros globais ou execute novamente o pipeline.")


def _localized_chart_data(data: pd.DataFrame) -> pd.DataFrame:
    """Traduz categorias exibidas em eixos, legendas e tooltips."""

    localized = data.copy()
    for column in localized.select_dtypes(include=["object", "string"]).columns:
        localized[column] = localized[column].map(localize_value)
    return localized


def line_figure(
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    title: str,
    y_title: str,
    color: str | None = None,
    money: bool = False,
    percent: bool = False,
) -> go.Figure:
    """Cria uma linha simples ou agrupada."""

    visual_data = _localized_chart_data(data)
    figure = px.line(
        visual_data,
        x=x,
        y=y,
        color=color,
        markers=True,
        color_discrete_sequence=[
            COLORS["blue"],
            COLORS["teal"],
            COLORS["amber"],
            COLORS["purple"],
        ],
    )
    figure = style_figure(
        figure,
        title=title,
        show_legend=color is not None,
        hovermode="x unified",
    )
    figure.update_xaxes(title="")
    figure.update_yaxes(title=y_title)
    if pd.api.types.is_datetime64_any_dtype(visual_data[x]):
        figure.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y")
    if money:
        figure.update_yaxes(tickprefix="R$ ", separatethousands=True)
        for trace in figure.data:
            trace.customdata = [format_brl(value) for value in trace.y]
            trace.hovertemplate = "%{x}<br>%{customdata}<extra>%{fullData.name}</extra>"
    if percent:
        figure.update_yaxes(tickformat=".0%")
        for trace in figure.data:
            trace.customdata = [format_percent(value) for value in trace.y]
            trace.hovertemplate = "%{x}<br>%{customdata}<extra>%{fullData.name}</extra>"
    return figure


def bar_figure(
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    title: str,
    x_title: str = "",
    y_title: str = "",
    color: str | None = None,
    orientation: str = "v",
    money: bool = False,
    percent: bool = False,
    barmode: str = "group",
) -> go.Figure:
    """Cria barras verticais ou horizontais."""

    visual_data = _localized_chart_data(data)
    figure = px.bar(
        visual_data,
        x=x,
        y=y,
        color=color,
        orientation=orientation,
        barmode=barmode,
        color_discrete_sequence=[
            COLORS["blue"],
            COLORS["teal"],
            COLORS["amber"],
            COLORS["purple"],
            COLORS["cyan"],
        ],
    )
    figure = style_figure(figure, title=title, show_legend=color is not None)
    figure.update_xaxes(title=x_title)
    figure.update_yaxes(title=y_title)
    if orientation == "v" and pd.api.types.is_datetime64_any_dtype(visual_data[x]):
        figure.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y")
    value_axis = figure.update_xaxes if orientation == "h" else figure.update_yaxes
    if money:
        value_axis(tickprefix="R$ ", separatethousands=True)
        for trace in figure.data:
            values = trace.x if orientation == "h" else trace.y
            trace.customdata = [format_brl(value) for value in values]
            label_token = "%{y}" if orientation == "h" else "%{x}"
            trace.hovertemplate = (
                f"{label_token}<br>%{{customdata}}<extra>%{{fullData.name}}</extra>"
            )
    if percent:
        value_axis(tickformat=".0%")
        for trace in figure.data:
            values = trace.x if orientation == "h" else trace.y
            trace.customdata = [format_percent(value) for value in values]
            label_token = "%{y}" if orientation == "h" else "%{x}"
            trace.hovertemplate = (
                f"{label_token}<br>%{{customdata}}<extra>%{{fullData.name}}</extra>"
            )
    if not money and not percent:
        for trace in figure.data:
            values = trace.x if orientation == "h" else trace.y
            if all(isinstance(value, Real) for value in values):
                trace.customdata = [format_number(value) for value in values]
    if x_title == "Nota média" or y_title == "Nota média":
        value_axis(range=[0, 5], dtick=1)
    return figure


def donut_figure(
    data: pd.DataFrame,
    *,
    names: str,
    values: str,
    title: str,
) -> go.Figure:
    """Cria uma composição proporcional sem efeito 3D."""

    figure = px.pie(
        _localized_chart_data(data),
        names=names,
        values=values,
        hole=0.58,
        color_discrete_sequence=[
            COLORS["blue"],
            COLORS["teal"],
            COLORS["amber"],
            COLORS["purple"],
            COLORS["red"],
        ],
    )
    figure.update_traces(textposition="inside", textinfo="percent+label")
    return style_figure(figure, title=title, show_legend=False)


def dataframe_table(frame: pd.DataFrame, *, max_rows: int = 300) -> None:
    """Exibe uma tabela limitada, preservando o frame completo para download."""

    if frame.empty:
        no_data()
        return
    display_frame = localize_dataframe(frame.head(max_rows))
    for column in display_frame.columns:
        if pd.api.types.is_datetime64_any_dtype(display_frame[column]):
            has_time = (
                display_frame[column].dropna().dt.time != pd.Timestamp("00:00:00").time()
            ).any()
            date_format = "%d/%m/%Y %H:%M" if has_time else "%d/%m/%Y"
            display_frame[column] = display_frame[column].dt.strftime(date_format)
    st.dataframe(
        display_frame,
        width="stretch",
        hide_index=True,
    )
    if len(frame) > max_rows:
        st.caption(
            f"Visualização limitada às primeiras {max_rows:,} linhas; "
            "o download contém todas as linhas filtradas.".replace(",", ".")
        )


def download_csv(
    frame: pd.DataFrame,
    *,
    filename: str,
    label: str = "Baixar dados filtrados (.csv)",
    key: str,
    exclude_columns: tuple[str, ...] = (),
) -> None:
    """Disponibiliza uma exportação CSV quando há dados."""

    if not _DOWNLOAD_FILENAME.fullmatch(filename):
        raise ValueError(
            "O nome físico do download deve ser portátil, sem caminho, espaços ou acentos."
        )
    if frame.empty:
        st.button(label, disabled=True, key=f"{key}_disabled")
        return
    st.download_button(
        label=label,
        data=dataframe_to_csv(frame, exclude_columns=exclude_columns),
        file_name=filename,
        mime="text/csv",
        key=key,
    )

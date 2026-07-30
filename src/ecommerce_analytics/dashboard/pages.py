"""Renderização das dez páginas do dashboard."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ecommerce_analytics.dashboard.charts import style_figure
from ecommerce_analytics.dashboard.cohorts import latest_complete_weighted_retention
from ecommerce_analytics.dashboard.components import (
    DashboardContext,
    MetricSlot,
    bar_figure,
    dataframe_table,
    donut_figure,
    download_csv,
    line_figure,
    no_data,
    page_header,
    plot,
    section_header,
)
from ecommerce_analytics.dashboard.constants import COLORS
from ecommerce_analytics.dashboard.executive_design import (
    apply_executive_styles,
    compact_brl_axis,
    executive_header,
    executive_profit_card,
    executive_section,
    localize_executive_categories,
    style_executive_figure,
)
from ecommerce_analytics.dashboard.experience import (
    build_experience_analysis,
)
from ecommerce_analytics.dashboard.filtering import (
    datetime_series,
    numeric_series,
    resolve_column,
    text_series,
)
from ecommerce_analytics.dashboard.finance import (
    financial_metrics,
    financial_reconciliation_table,
    monthly_financial_changes,
)
from ecommerce_analytics.dashboard.formatting import (
    format_brl,
    format_datetime,
    format_duration,
    format_number,
    format_percent,
    localize_value,
)
from ecommerce_analytics.dashboard.history import (
    HISTORY_DISPLAY_LIMIT,
    HistoryDataError,
    pipeline_tooltip_frame,
    prepare_pipeline_history,
    prepare_quality_history,
    quality_tooltip_frame,
    validate_pipeline_stages,
)
from ecommerce_analytics.dashboard.metrics import (
    average_metric,
    average_rate,
    boolean_rate,
    cohort_matrix,
    count_customers,
    count_distinct,
    count_orders,
    grouped_metric,
    last_run_frame,
    latest_value,
    normalise_rate,
    safe_divide,
    time_series,
    total_metric,
)
from ecommerce_analytics.dashboard.pipeline_page import (
    PipelinePageDataError,
    optional_numeric_value,
    pipeline_timing,
    select_current_pipeline_run,
)
from ecommerce_analytics.dashboard.quality import (
    filter_quality_frames,
    quality_metrics,
    quality_reconciliation,
    severity_contract,
)
from ecommerce_analytics.dashboard.terminology import metric_title


def _first_frame(context: DashboardContext, *relations: str) -> pd.DataFrame:
    for relation in relations:
        if context.has_relation(relation):
            return context.frame(relation)
    return pd.DataFrame()


def _metric_columns(count: int, *, max_per_row: int = 3) -> list:
    """Cria slots de KPI em linhas curtas para preservar legibilidade responsiva."""

    slots = []
    for start in range(0, count, max_per_row):
        slots.extend(MetricSlot(column) for column in st.columns(min(max_per_row, count - start)))
    return slots


def _unique_orders(frame: pd.DataFrame) -> pd.DataFrame:
    """Remove multiplicação causada por pedidos com mais de um item analítico."""

    order_column = resolve_column(frame, "order_id")
    if frame.empty or order_column is None:
        return frame.copy()
    return frame.drop_duplicates(subset=[order_column]).copy()


FUNNEL_STAGE_SPECS = (
    (1, "Pedido criado", "stage_created", "purchase_date", None),
    (2, "Pagamento aprovado", "stage_paid", "approved_at", "purchase_date"),
    (3, "Enviado", "stage_shipped", "shipped_at", "approved_at"),
    (4, "Entregue", "stage_delivered", "delivered_at", "shipped_at"),
    (5, "Avaliado", "stage_reviewed", "reviewed_at", "delivered_at"),
)
FUNNEL_UNIVERSE_TITLE = "Funil de todos os pedidos criados no período filtrado"
FUNNEL_UNIVERSE_DESCRIPTION = (
    "Universo no grão de pedido após os filtros globais. Inclui cancelados na "
    "entrada; cada etapa posterior exige ter alcançado todas as anteriores."
)


def _funnel_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Resume o funil e calcula todas as taxas a partir das contagens exibidas."""

    columns = [
        "stage_order",
        "stage_name",
        "reached_orders",
        "previous_stage_orders",
        "lost_orders",
        "conversion_from_previous",
        "conversion_from_start",
        "avg_hours_from_previous",
    ]
    if frame.empty:
        return pd.DataFrame(columns=columns)

    if all(flag in frame for _, _, flag, _, _ in FUNNEL_STAGE_SPECS):
        rows = []
        for stage_order, stage_name, flag, timestamp, previous_timestamp in FUNNEL_STAGE_SPECS:
            reached = frame[flag].fillna(False).astype(bool)
            average_hours = 0.0 if previous_timestamp is None else np.nan
            if (
                previous_timestamp is not None
                and timestamp in frame
                and previous_timestamp in frame
            ):
                elapsed = (
                    pd.to_datetime(frame.loc[reached, timestamp], errors="coerce")
                    - pd.to_datetime(frame.loc[reached, previous_timestamp], errors="coerce")
                ).dt.total_seconds() / 3_600
                elapsed = elapsed.loc[elapsed.ge(0)]
                average_hours = float(elapsed.mean()) if elapsed.notna().any() else np.nan
            rows.append(
                {
                    "stage_order": stage_order,
                    "stage_name": stage_name,
                    "reached_orders": int(frame.loc[reached, "order_id"].nunique()),
                    "avg_hours_from_previous": average_hours,
                }
            )
        summary = pd.DataFrame(rows)
    else:
        stage_column = resolve_column(frame, "stage")
        count_column = resolve_column(frame, "stage_count")
        order_column = resolve_column(frame, "stage_order")
        if stage_column is None or count_column is None:
            return pd.DataFrame(columns=columns)
        summary = frame[[stage_column, count_column]].copy()
        summary["stage_order"] = (
            pd.to_numeric(frame[order_column], errors="coerce")
            if order_column is not None
            else range(len(frame))
        )
        hours_column = resolve_column(frame, "stage_hours")
        summary["avg_hours_from_previous"] = (
            pd.to_numeric(frame[hours_column], errors="coerce")
            if hours_column is not None
            else np.nan
        )
        summary = (
            summary.groupby(stage_column, as_index=False)
            .agg(
                reached_orders=(count_column, "sum"),
                stage_order=("stage_order", "min"),
                avg_hours_from_previous=("avg_hours_from_previous", "mean"),
            )
            .rename(columns={stage_column: "stage_name"})
            .sort_values("stage_order")
        )

    summary = summary.sort_values("stage_order").reset_index(drop=True)
    summary["reached_orders"] = (
        pd.to_numeric(summary["reached_orders"], errors="coerce").fillna(0).astype(int)
    )
    summary["previous_stage_orders"] = summary["reached_orders"].shift(
        fill_value=summary["reached_orders"].iloc[0]
    )
    summary["lost_orders"] = (summary["previous_stage_orders"] - summary["reached_orders"]).clip(
        lower=0
    )
    summary["conversion_from_previous"] = summary["reached_orders"] / summary[
        "previous_stage_orders"
    ].replace(0, np.nan)
    summary["conversion_from_start"] = summary["reached_orders"] / max(
        int(summary["reached_orders"].iloc[0]), 1
    )
    return summary[columns]


def _funnel_alert_text(summary: pd.DataFrame) -> str | None:
    """Usa exatamente as contagens do gráfico para identificar o gargalo."""

    eligible = summary.loc[summary["stage_order"].gt(1)].dropna(subset=["conversion_from_previous"])
    if eligible.empty:
        return None
    bottleneck = eligible.loc[eligible["conversion_from_previous"].idxmin()]
    return (
        f"Maior gargalo observado: **{bottleneck['stage_name']}**, com "
        f"{format_percent(bottleneck['conversion_from_previous'])} de conversão "
        f"contra a etapa anterior "
        f"({format_number(bottleneck['reached_orders'])}/"
        f"{format_number(bottleneck['previous_stage_orders'])}); "
        f"conversão acumulada de {format_percent(bottleneck['conversion_from_start'])} "
        f"({format_number(bottleneck['reached_orders'])}/"
        f"{format_number(summary.iloc[0]['reached_orders'])})."
    )


def _weighted_average(
    frame: pd.DataFrame,
    value_name: str,
    weight_name: str,
) -> float | None:
    value_column = resolve_column(frame, value_name)
    weight_column = resolve_column(frame, weight_name)
    if frame.empty or value_column is None:
        return None
    values = pd.to_numeric(frame[value_column], errors="coerce")
    if weight_column is None:
        return float(values.mean()) if values.notna().any() else None
    weights = pd.to_numeric(frame[weight_column], errors="coerce").fillna(0)
    valid = values.notna() & weights.gt(0)
    if not valid.any():
        return float(values.mean()) if values.notna().any() else None
    return float(np.average(values[valid], weights=weights[valid]))


def _cancel_rate(frame: pd.DataFrame) -> float | None:
    order_level = _unique_orders(frame)
    order_flag_rate = boolean_rate(order_level, "is_canceled")
    if order_flag_rate is not None:
        return order_flag_rate
    orders = total_metric(frame, "orders")
    cancelled = total_metric(frame, "cancelled_orders")
    calculated = safe_divide(cancelled, orders)
    return calculated if calculated is not None else average_rate(frame, "cancellation_rate")


def _valid_order_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Mantém apenas a população comercial válida de uma view no grão de pedido."""

    if frame.empty:
        return frame.copy()
    valid_orders = numeric_series(frame, "orders")
    if not valid_orders.empty:
        return frame.loc[valid_orders.fillna(0).gt(0)].copy()

    cancellation_column = resolve_column(frame, "is_canceled")
    if cancellation_column is None:
        return frame.copy()
    cancellation_flag = frame[cancellation_column]
    if pd.api.types.is_bool_dtype(cancellation_flag):
        return frame.loc[~cancellation_flag.fillna(False)].copy()
    normalized = cancellation_flag.astype("string").str.strip().str.casefold()
    return frame.loc[~normalized.isin({"true", "1", "yes", "sim", "canceled", "cancelled"})].copy()


def _review_summary(frame: pd.DataFrame) -> tuple[float | None, int, float | None]:
    score = _weighted_average(frame, "review_score", "reviews")
    review_count = round(total_metric(frame, "reviews"))
    if review_count == 0:
        score_column = resolve_column(frame, "review_score")
        review_count = int(frame[score_column].notna().sum()) if score_column else 0

    negative_rate = average_rate(frame, "negative_review_rate")
    score_column = resolve_column(frame, "review_score")
    if negative_rate is None and score_column is not None and not frame.empty:
        scores = pd.to_numeric(frame[score_column], errors="coerce")
        weights = numeric_series(frame, "reviews")
        negative = scores.le(2)
        if not weights.empty and weights.fillna(0).sum() > 0:
            negative_rate = safe_divide(
                float(weights.where(negative, 0).fillna(0).sum()),
                float(weights.fillna(0).sum()),
            )
        elif scores.notna().any():
            negative_rate = float(negative[scores.notna()].mean())
    return score, review_count, negative_rate


def _customer_mix(
    sales: pd.DataFrame,
    monthly: pd.DataFrame,
    customers: pd.DataFrame,
) -> tuple[int, int]:
    sales_period = datetime_series(sales, "date")
    sales_has_contract = (
        resolve_column(sales, "date") is not None
        and resolve_column(sales, "customer_type") is not None
    )
    if sales_has_contract:
        if sales.empty or not sales_period.notna().any():
            return 0, 0
        latest_period = sales_period.dt.to_period("M").max()
        latest = sales.loc[sales_period.dt.to_period("M") == latest_period].copy()
        valid_orders = numeric_series(latest, "orders")
        if not valid_orders.empty:
            latest = latest.loc[valid_orders.fillna(0).gt(0)]
        latest_type = text_series(latest, "customer_type").str.casefold()
        recurring_mask = latest_type.str.contains("recorr|repeat|return|fiel", regex=True, na=False)
        customer_column = resolve_column(latest, "customer_id")
        if customer_column is not None:
            recurring = latest.loc[recurring_mask, customer_column].nunique()
            new = latest.loc[~recurring_mask, customer_column].nunique()
            return int(new), int(recurring)
        return int((~recurring_mask).sum()), int(recurring_mask.sum())

    new_customers = latest_value(monthly, "new_customers")
    recurring_customers = latest_value(monthly, "recurring_customers")
    if new_customers is not None or recurring_customers is not None:
        return int(new_customers or 0), int(recurring_customers or 0)

    customer_type = text_series(customers, "customer_type").str.casefold()
    if customer_type.empty:
        return 0, 0
    recurring_mask = customer_type.str.contains("recorr|repeat|return|fiel", regex=True, na=False)
    return int((~recurring_mask).sum()), int(recurring_mask.sum())


def _metric_source(context: DashboardContext) -> pd.DataFrame:
    return _first_frame(context, "vw_sales_overview", "vw_monthly_revenue")


def _render_trend(
    frame: pd.DataFrame,
    metric_name: str,
    *,
    title: str,
    y_title: str,
    money: bool = False,
) -> None:
    trend = time_series(frame, metric_name)
    if trend.empty:
        no_data(f"A série temporal de {title.lower()} não está disponível.")
        return
    plot(
        line_figure(
            trend,
            x="period",
            y="value",
            title=title,
            y_title=y_title,
            money=money,
        )
    )


def render_executive(context: DashboardContext) -> None:
    """Página 1 — visão de gestão e alertas."""

    apply_executive_styles()
    executive_header(context)
    metric_source = _metric_source(context)
    monthly = context.frame("vw_monthly_revenue")
    sales = context.frame("vw_sales_overview")
    customers = context.frame("vw_customer_summary")
    delivery = sales
    cancellations = sales
    reviews = context.frame("vw_customer_experience_reviews")

    if metric_source.empty:
        no_data("A visão executiva precisa de `vw_monthly_revenue` ou `vw_sales_overview`.")
        return

    finance = financial_metrics(metric_source)
    comparison_source = context.comparison_frame(
        "vw_sales_overview" if context.has_relation("vw_sales_overview") else "vw_monthly_revenue"
    )
    changes = monthly_financial_changes(comparison_source)
    revenue = finance.recognized_revenue
    orders = count_orders(metric_source)
    ticket = finance.average_ticket
    customer_source = (
        _valid_order_rows(sales) if context.has_relation("vw_sales_overview") else customers
    )
    customer_count = count_customers(customer_source)
    growth = changes.revenue_growth

    executive_section(
        "Indicadores essenciais",
        "Resultado financeiro e alcance comercial no período selecionado.",
    )
    finance_cards = _metric_columns(5)
    finance_cards[0].metric("Receita reconhecida", format_brl(revenue))
    executive_profit_card(
        finance_cards[1].container,
        value=format_brl(finance.recognized_profit),
        margin=format_percent(finance.recognized_margin_rate),
    )
    finance_cards[2].metric("Pedidos comerciais válidos", format_number(orders))
    finance_cards[3].metric("Clientes com pedidos válidos", format_number(customer_count))
    finance_cards[4].metric("Ticket médio", format_brl(ticket))

    executive_section(
        "Pulso do último mês",
        "Comparação de receita e composição recente da base de clientes.",
    )
    with st.container(key="executive_pulse"):
        pulse_cards = _metric_columns(3)
        pulse_cards[0].comparison_metric(
            title="Receita reconhecida · último mês",
            current_value=changes.latest_recognized_revenue,
            comparison_value=changes.previous_recognized_revenue,
            value_formatter=format_brl,
            unit="percent",
            calculation="relative",
            favorable_direction="increase",
            comparison_reference="versus mês anterior",
        )

        new_customers, recurring_customers = _customer_mix(sales, monthly, customers)
        pulse_cards[1].metric("Novos clientes · último mês", format_number(new_customers))
        pulse_cards[2].metric(
            "Clientes recorrentes · último mês",
            format_number(recurring_customers),
        )
    st.caption(
        "Receita reconhecida é líquida de reembolsos concluídos; lucro reconhecido "
        "é receita reconhecida menos custo reconhecido. "
        "Pedidos comerciais válidos excluem cancelados; clientes são distintos com "
        "ao menos um pedido válido. Os cards respeitam as dimensões disponíveis."
    )

    executive_section(
        "Movimento do negócio",
        "A tendência antecede os recortes que ajudam a explicar a variação.",
    )
    left, right = st.columns([1.55, 1])
    with left:
        trend = time_series(metric_source, "recognized_revenue")
        if trend.empty:
            no_data("A série temporal de receita reconhecida não está disponível.")
        else:
            plot(
                compact_brl_axis(
                    style_executive_figure(
                        line_figure(
                            trend,
                            x="period",
                            y="value",
                            title="Receita reconhecida por mês",
                            y_title="Receita reconhecida",
                            money=True,
                        )
                    ),
                    axis="y",
                )
            )
    with right:
        category = sales
        if resolve_column(category, "category") is None:
            category = context.frame("vw_category_performance")
        category_data = grouped_metric(
            category,
            "category",
            "recognized_revenue",
            top_n=8,
        ).sort_values("value")
        if category_data.empty:
            no_data("O detalhamento por categoria ainda não está disponível.")
        else:
            plot(
                compact_brl_axis(
                    style_executive_figure(
                        bar_figure(
                            localize_executive_categories(category_data),
                            x="value",
                            y="dimension",
                            title="Categorias com maior receita reconhecida",
                            x_title="Receita reconhecida",
                            orientation="h",
                            money=True,
                        )
                    ),
                    axis="x",
                )
            )

    executive_section(
        "Leitura executiva",
        "Alertas são descritivos e não substituem metas operacionais definidas pelo negócio.",
    )
    delivery_orders = _unique_orders(delivery)
    late_rate = boolean_rate(delivery_orders, "is_late")
    if late_rate is None:
        on_time = average_rate(metric_source, "on_time_rate")
        late_rate = 1 - on_time if on_time is not None else None
    cancellation_rate = _cancel_rate(cancellations)
    review_source = reviews
    review_score, _, negative_rate = _review_summary(review_source)

    alert_columns = st.columns(3)
    with alert_columns[0]:
        if late_rate is None:
            st.info("A taxa de atraso não está disponível neste recorte.")
        else:
            st.info(f"Taxa de entregas atrasadas: {format_percent(late_rate)}.")
    with alert_columns[1]:
        if cancellation_rate is None:
            st.info("A taxa de cancelamento não está disponível neste recorte.")
        else:
            st.info(f"Taxa de cancelamento: {format_percent(cancellation_rate)}.")
    with alert_columns[2]:
        if review_score is None:
            st.info("A avaliação média não está disponível neste recorte.")
        else:
            detail = (
                f" · {format_percent(negative_rate)} negativas" if negative_rate is not None else ""
            )
            st.info(f"Avaliação média: {format_number(review_score, decimals=2)} / 5{detail}.")

    if growth is not None:
        direction = "cresceu" if growth >= 0 else "recuou"
        st.markdown(
            f"Nos dados sintéticos filtrados, a receita **{direction} "
            f"{format_percent(abs(growth))}** frente ao mês anterior. "
            "Use as páginas temáticas para separar composição comercial, retenção e "
            "gargalos operacionais."
        )
    with st.container(key="executive_download"):
        download_csv(
            sales if not sales.empty else metric_source,
            filename="resumo_executivo_filtrado.csv",
            key="download_executive",
        )


def render_sales(context: DashboardContext) -> None:
    """Página 2 — vendas, mix e sazonalidade."""

    page_header(
        "Vendas",
        "Evolução da receita, composição comercial, pagamento e sazonalidade.",
    )
    monthly = context.frame("vw_monthly_revenue")
    sales = context.frame("vw_sales_overview")
    source = sales if context.has_relation("vw_sales_overview") else monthly
    if source.empty:
        no_data("A análise de vendas precisa das views de receita ou pedidos.")
        return

    finance = financial_metrics(source)
    changes = monthly_financial_changes(
        context.comparison_frame(
            "vw_sales_overview"
            if context.has_relation("vw_sales_overview")
            else "vw_monthly_revenue"
        )
    )
    revenue = finance.recognized_revenue
    orders = count_orders(source)
    ticket = finance.average_ticket
    kpis = _metric_columns(5)
    kpis[0].metric("Receita reconhecida", format_brl(revenue))
    kpis[1].metric(metric_title("valid_orders"), format_number(orders))
    kpis[2].metric("Ticket médio", format_brl(ticket))
    kpis[3].metric("Lucro reconhecido", format_brl(finance.recognized_profit))
    kpis[4].metric(
        metric_title("recognized_margin_rate"),
        format_percent(finance.recognized_margin_rate),
    )
    monthly_kpis = _metric_columns(3, max_per_row=3)
    monthly_kpis[0].comparison_metric(
        title="Receita reconhecida · último mês",
        current_value=changes.latest_recognized_revenue,
        comparison_value=changes.previous_recognized_revenue,
        value_formatter=format_brl,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    monthly_kpis[1].comparison_metric(
        title="Lucro reconhecido · último mês",
        current_value=changes.latest_recognized_profit,
        comparison_value=changes.previous_recognized_profit,
        value_formatter=format_brl,
        unit="percent",
        calculation="relative",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    monthly_kpis[2].comparison_metric(
        title="Margem reconhecida · último mês",
        current_value=changes.latest_recognized_margin_rate,
        comparison_value=changes.previous_recognized_margin_rate,
        value_formatter=format_percent,
        unit="percentage_points",
        calculation="difference",
        favorable_direction="increase",
        comparison_reference="versus mês anterior",
    )
    st.caption(
        "Pedidos comerciais válidos excluem cancelados. Receita, lucro e margem "
        "usam o universo financeiro reconhecido após devoluções concluídas."
    )

    trend = time_series(source, "recognized_revenue")
    if not trend.empty:
        trend["variation"] = trend["value"].pct_change()
    left, right = st.columns([1.55, 1])
    with left:
        if trend.empty:
            no_data("A receita não possui uma dimensão temporal.")
        else:
            plot(
                line_figure(
                    trend,
                    x="period",
                    y="value",
                    title="Evolução da receita reconhecida",
                    y_title="Receita reconhecida",
                    money=True,
                )
            )
    with right:
        if trend.empty or trend["variation"].dropna().empty:
            no_data("São necessários ao menos dois períodos para calcular a variação.")
        else:
            variation = trend.dropna(subset=["variation"]).copy()
            variation["direction"] = np.where(variation["variation"].ge(0), "Alta", "Queda")
            figure = px.bar(
                variation,
                x="period",
                y="variation",
                color="direction",
                color_discrete_map={"Alta": COLORS["teal"], "Queda": COLORS["red"]},
            )
            figure = style_figure(
                figure,
                title="Variação contra o mês anterior",
                show_legend=False,
            )
            figure.update_xaxes(title="")
            figure.update_yaxes(title="Variação", tickformat=".0%")
            plot(figure)

    section_header(
        "Composição da receita",
        "A dimensão principal do pedido é usada em pedidos com múltiplos itens ou pagamentos.",
    )
    composition_columns = st.columns(3)
    dimensions = (
        ("category", "Receita reconhecida por categoria"),
        ("region", "Receita reconhecida por região"),
        ("payment_type", "Receita reconhecida por pagamento"),
    )
    for container, (dimension, title) in zip(composition_columns, dimensions, strict=True):
        with container:
            data = grouped_metric(
                sales,
                dimension,
                "recognized_revenue",
                top_n=10,
            ).sort_values("value")
            if data.empty:
                no_data(f"{title} não está disponível.")
            else:
                plot(
                    bar_figure(
                        data,
                        x="value",
                        y="dimension",
                        title=title,
                        x_title="Receita reconhecida",
                        orientation="h",
                        money=True,
                    )
                )

    section_header(
        "Sazonalidade e parcelamento",
        "A sazonalidade compara a receita média de cada mês do ano na janela disponível.",
    )
    installment_data = grouped_metric(
        sales,
        "installments",
        "orders",
        top_n=18,
    )
    season_column, installment_column = st.columns(2)
    with season_column:
        season_dates = datetime_series(source, "date")
        if season_dates.empty or not season_dates.notna().any():
            season_dates = datetime_series(source, "month")
        season_revenue = numeric_series(source, "recognized_revenue")
        if season_dates.empty or season_revenue.empty:
            no_data("A sazonalidade não pode ser calculada sem data e receita.")
        else:
            seasonal = pd.DataFrame({"period": season_dates, "revenue": season_revenue}).dropna(
                subset=["period"]
            )
            seasonal["period"] = seasonal["period"].dt.to_period("M")
            seasonal = seasonal.groupby("period", as_index=False)["revenue"].sum()
            seasonal["month_number"] = seasonal["period"].dt.month
            seasonal = (
                seasonal.groupby("month_number", as_index=False)["revenue"]
                .mean()
                .sort_values("month_number")
            )
            month_labels = (
                "Jan",
                "Fev",
                "Mar",
                "Abr",
                "Mai",
                "Jun",
                "Jul",
                "Ago",
                "Set",
                "Out",
                "Nov",
                "Dez",
            )
            seasonal["month"] = seasonal["month_number"].map(
                lambda number: month_labels[int(number) - 1]
            )
            plot(
                bar_figure(
                    seasonal,
                    x="month",
                    y="revenue",
                    title="Receita média por mês do ano",
                    x_title="Mês",
                    y_title="Receita reconhecida",
                    money=True,
                )
            )
    with installment_column:
        if installment_data.empty:
            no_data("O parcelamento não está disponível na visão de pedidos.")
        else:
            installment_data = installment_data.sort_values("dimension")
            plot(
                bar_figure(
                    installment_data,
                    x="dimension",
                    y="value",
                    title="Pedidos por número de parcelas",
                    x_title="Parcelas",
                    y_title="Pedidos comerciais válidos",
                )
            )

    with st.expander("Reconciliação financeira", expanded=False):
        dataframe_table(
            financial_reconciliation_table(
                source,
                source=(
                    "vw_sales_overview"
                    if context.has_relation("vw_sales_overview")
                    else "vw_monthly_revenue"
                ),
            )
        )

    section_header(
        "Pedidos criados",
        "Uma linha por pedido criado. Pedidos cancelados permanecem para análise "
        "operacional, com receita reconhecida igual a zero.",
    )
    detail = sales if context.has_relation("vw_sales_overview") else monthly
    dataframe_table(detail)
    download_csv(
        detail,
        filename="vendas_filtradas.csv",
        key="download_sales",
        label="Baixar pedidos criados filtrados (.csv)",
    )


def render_customers(context: DashboardContext) -> None:
    """Página 3 — comportamento, recorrência e RFM."""

    page_header(
        "Clientes",
        "Recorrência, valor, concentração de receita e segmentos analíticos RFM.",
    )
    customers = context.frame("vw_customer_summary")
    rfm = context.frame("vw_rfm_segments")
    retention = context.frame("vw_customer_retention")
    if customers.empty and rfm.empty:
        no_data("As views de clientes e RFM ainda não estão disponíveis.")
        return

    customer_source = customers if context.has_relation("vw_customer_summary") else rfm
    customer_count = count_customers(customer_source)
    revenue = total_metric(customer_source, "revenue")
    revenue_per_customer = safe_divide(revenue, float(customer_count))
    customer_type = text_series(customers, "customer_type").str.casefold()
    if not customer_type.empty:
        repeat_mask = customer_type.str.contains("recorr|repeat|return|fiel", regex=True, na=False)
        repeat_rate = float(repeat_mask.mean())
    else:
        orders_per_customer = numeric_series(customers, "orders")
        repeat_rate = (
            float(orders_per_customer.gt(1).mean())
            if not orders_per_customer.empty
            else average_rate(retention, "repeat_rate")
        )
    segment = text_series(rfm, "rfm_segment")
    at_risk = (
        int(
            segment.str.casefold()
            .str.contains("risco|hibern|perdid|atenção", regex=True, na=False)
            .sum()
        )
        if not segment.empty
        else 0
    )
    frequency = average_metric(rfm, "frequency")

    kpis = _metric_columns(5)
    kpis[0].metric(metric_title("active_customers"), format_number(customer_count))
    kpis[1].metric("Receita por cliente", format_brl(revenue_per_customer))
    kpis[2].metric(metric_title("repeat_customer_rate"), format_percent(repeat_rate))
    kpis[3].metric("Frequência média", format_number(frequency, decimals=2))
    kpis[4].metric("Clientes em segmentos de atenção", format_number(at_risk))
    st.caption(
        "Segmentos de atenção: Em risco, Hibernando, Perdidos e Precisam de atenção. "
        "A taxa de recompra usa clientes com dois ou mais pedidos válidos."
    )

    left, right = st.columns([1, 1.3])
    with left:
        segment_data = grouped_metric(
            rfm,
            "rfm_segment",
            "customer_id",
            aggregation="count",
            top_n=12,
        )
        if segment_data.empty:
            no_data("A distribuição RFM não está disponível.")
        else:
            plot(
                bar_figure(
                    segment_data.sort_values("value"),
                    x="value",
                    y="dimension",
                    title="Distribuição dos segmentos RFM",
                    x_title="Clientes",
                    orientation="h",
                )
            )
    with right:
        frequency_column = resolve_column(rfm, "frequency")
        monetary_column = resolve_column(rfm, "monetary")
        segment_column = resolve_column(rfm, "rfm_segment")
        recency_column = resolve_column(rfm, "recency")
        if frequency_column is None or monetary_column is None or rfm.empty:
            no_data("Frequência e valor monetário são necessários para o mapa RFM.")
        else:
            hover_name = resolve_column(rfm, "customer_id")
            figure = px.scatter(
                rfm,
                x=frequency_column,
                y=monetary_column,
                color=segment_column,
                size=monetary_column,
                hover_name=hover_name,
                hover_data=[recency_column] if recency_column else None,
                size_max=28,
                color_discrete_sequence=px.colors.qualitative.Safe,
                opacity=0.72,
            )
            figure = style_figure(
                figure,
                title="Frequência versus valor monetário",
                show_legend=segment_column is not None,
                height=410,
            )
            figure.update_xaxes(title="Pedidos")
            figure.update_yaxes(
                title="Valor monetário",
                tickprefix="R$ ",
                separatethousands=True,
            )
            plot(figure)

    section_header(
        "Concentração e retenção",
        "A concentração usa a participação acumulada da receita por cliente.",
    )
    concentration_column, retention_column = st.columns(2)
    with concentration_column:
        revenue_series = numeric_series(customers, "revenue").dropna()
        if revenue_series.empty or revenue_series.sum() <= 0:
            no_data("A receita por cliente não está disponível.")
        else:
            ordered = revenue_series.sort_values(ascending=False).reset_index(drop=True)
            concentration = pd.DataFrame(
                {
                    "customers_share": (np.arange(len(ordered)) + 1) / len(ordered),
                    "revenue_share": ordered.cumsum() / ordered.sum(),
                }
            )
            figure = line_figure(
                concentration,
                x="customers_share",
                y="revenue_share",
                title="Concentração acumulada da receita",
                y_title="Receita acumulada",
                percent=True,
            )
            figure.update_xaxes(title="Clientes acumulados", tickformat=".0%")
            plot(figure)
    with retention_column:
        retention_trend = time_series(retention, "retention_rate", aggregation="mean")
        if retention_trend.empty:
            no_data("A retenção mensal não está disponível.")
        else:
            retention_trend["value"] = retention_trend["value"].map(normalise_rate)
            plot(
                line_figure(
                    retention_trend,
                    x="period",
                    y="value",
                    title="Retenção mensal",
                    y_title="Retenção",
                    percent=True,
                )
            )

    section_header("Segmentação exportável")
    segment_export = rfm if context.has_relation("vw_rfm_segments") else customers
    dataframe_table(segment_export)
    download_csv(
        segment_export,
        filename="segmentacao_rfm_filtrada.csv",
        key="download_customers",
        label="Baixar segmentação filtrada (.csv)",
        exclude_columns=("customer_key",),
    )


def render_cohorts(context: DashboardContext) -> None:
    """Página 4 — cohorts mensais e retenção."""

    page_header(
        "Coortes e retenção",
        "Retorno de clientes por mês da primeira compra e idade relativa da coorte.",
    )
    cohorts = _first_frame(
        context,
        "vw_cohort_retention",
        "vw_customer_retention",
    )
    if cohorts.empty:
        no_data("A view de retenção por coorte ainda não está disponível.")
        return

    complete_column = resolve_column(cohorts, "complete_month")
    analytical_cohorts = cohorts
    incomplete_rows = 0
    if complete_column is not None:
        complete_mask = cohorts[complete_column].fillna(False).astype(bool)
        incomplete_rows = int((~complete_mask).sum())
        analytical_cohorts = cohorts.loc[complete_mask]
    matrix = cohort_matrix(analytical_cohorts)
    cohort_count = len(matrix)
    latest_retention = latest_complete_weighted_retention(cohorts)
    cohort_size_data = grouped_metric(
        analytical_cohorts,
        "cohort_month",
        "cohort_size",
        aggregation="max",
    )
    initial_customers = round(cohort_size_data["value"].sum()) if not cohort_size_data.empty else 0
    cohort_revenue = total_metric(analytical_cohorts, "cohort_revenue")

    kpis = st.columns(4)
    kpis[0].metric("Coortes", format_number(cohort_count))
    kpis[1].metric("Clientes nas bases iniciais", format_number(initial_customers))
    kpis[2].metric(
        "Retenção ponderada · último mês completo",
        format_percent(latest_retention.rate),
    )
    kpis[3].metric("Receita das coortes", format_brl(cohort_revenue))
    if incomplete_rows:
        st.caption(
            f"{format_number(incomplete_rows)} observações de meses incompletos "
            "foram mantidas no download, mas excluídas dos indicadores e da matriz."
        )
    if latest_retention.activity_month is not None:
        st.caption(
            f"Retenção ponderada de {format_number(latest_retention.active_customers)} "
            f"clientes ativos sobre {format_number(latest_retention.eligible_customers)} "
            f"clientes nas bases de {format_number(latest_retention.cohort_count)} coortes "
            f"maduras no mês {latest_retention.activity_month:%m/%Y} "
            f"(idades M{latest_retention.minimum_age}-M{latest_retention.maximum_age})."
        )

    section_header("Matriz de retenção")
    if matrix.empty:
        no_data("A coorte, o mês relativo e a taxa de retenção não puderam ser resolvidos.")
    else:
        figure = go.Figure(
            data=go.Heatmap(
                z=matrix.to_numpy(),
                x=[f"M{int(column)}" for column in matrix.columns],
                y=matrix.index.tolist(),
                colorscale=[
                    [0.0, "#F2F6FA"],
                    [0.35, "#A8DADC"],
                    [1.0, COLORS["blue"]],
                ],
                zmin=0,
                zmax=1,
                colorbar={"title": "Retenção", "tickformat": ".0%"},
                hovertemplate=("Coorte %{y}<br>Mês %{x}<br>Retenção %{z:.1%}<extra></extra>"),
            )
        )
        figure = style_figure(
            figure,
            title="Retenção mensal por coorte",
            height=max(390, 28 * len(matrix) + 150),
        )
        figure.update_xaxes(title="Meses desde a primeira compra", side="top")
        figure.update_yaxes(title="Mês da primeira compra", autorange="reversed")
        plot(figure)

    left, right = st.columns(2)
    with left:
        if cohort_size_data.empty:
            no_data("O tamanho inicial das coortes não está disponível.")
        else:
            cohort_size_data["dimension"] = pd.to_datetime(
                cohort_size_data["dimension"], errors="coerce"
            )
            cohort_size_data = cohort_size_data.sort_values("dimension")
            plot(
                bar_figure(
                    cohort_size_data,
                    x="dimension",
                    y="value",
                    title="Tamanho inicial das coortes",
                    y_title="Clientes",
                )
            )
    with right:
        cohort_revenue_data = grouped_metric(
            analytical_cohorts,
            "cohort_month",
            "cohort_revenue",
        )
        if cohort_revenue_data.empty:
            no_data("A receita por coorte não está disponível.")
        else:
            cohort_revenue_data["dimension"] = pd.to_datetime(
                cohort_revenue_data["dimension"], errors="coerce"
            )
            cohort_revenue_data = cohort_revenue_data.sort_values("dimension")
            plot(
                bar_figure(
                    cohort_revenue_data,
                    x="dimension",
                    y="value",
                    title="Receita acumulada por coorte",
                    y_title="Receita",
                    money=True,
                )
            )

    with st.expander("Metodologia e limitações", expanded=True):
        st.markdown(
            """
            - **Coorte:** mês da primeira compra comercial válida do cliente em todo o
              histórico; filtros da página não recalculam essa atribuição.
            - **Cliente ativo:** cliente com ao menos um pedido válido no mês de atividade.
            - **Retorno:** nova compra em um mês posterior ao mês inicial.
            - **Retenção mensal:** clientes ativos no mês relativo divididos pelo tamanho
              inicial da coorte; M0 representa a base inicial.
            - **Retenção ponderada do último mês completo:** soma de clientes ativos
              dividida pela soma das bases das coortes maduras (M1+), sem média simples.
            - Meses já observáveis sem retorno são 0%; meses futuros permanecem ausentes.
              Meses incompletos são marcados por `is_complete_month`, excluídos dos KPIs
              e matriz e preservados na tabela e no download.
            - O período restringe meses de atividade. Demais filtros dimensionais não
              são aplicáveis à view agregada e são declarados no aviso da página.
            """
        )
    dataframe_table(cohorts)
    download_csv(
        cohorts,
        filename="coortes_retencao_filtradas.csv",
        key="download_cohorts",
    )


def render_products(context: DashboardContext) -> None:
    """Página 5 — portfólio, curva ABC e baixa saída."""

    page_header(
        "Produtos e categorias",
        "Contribuição de receita, margem, volume, avaliações e concentração do portfólio.",
    )
    products = context.frame("vw_product_performance")
    categories = context.frame("vw_category_performance")
    if products.empty and categories.empty:
        no_data("As views de desempenho de produtos e categorias não estão disponíveis.")
        return

    product_count = count_distinct(products, "product")
    product_source = products if context.has_relation("vw_product_performance") else categories
    finance = financial_metrics(product_source)
    revenue = finance.recognized_revenue
    units = total_metric(product_source, "quantity")
    review_score = _weighted_average(
        product_source,
        "review_score",
        "orders",
    )
    kpis = _metric_columns(5)
    kpis[0].metric(metric_title("distinct_products_sold"), format_number(product_count))
    kpis[1].metric("Receita reconhecida", format_brl(revenue))
    kpis[2].metric(metric_title("units_sold"), format_number(units))
    kpis[3].metric(
        metric_title("recognized_margin_rate"),
        format_percent(finance.recognized_margin_rate),
    )
    kpis[4].metric(
        "Avaliação média",
        f"{format_number(review_score, decimals=2)} / 5",
    )
    st.caption(
        "Produtos distintos contam product_id uma única vez; unidades vendidas "
        "somam quantity nos itens de pedidos comerciais válidos."
    )

    left, right = st.columns([1.4, 1])
    with left:
        ranking = grouped_metric(
            products,
            "product",
            "recognized_revenue",
            top_n=15,
        ).sort_values("value")
        if ranking.empty:
            no_data("O ranking de produtos não está disponível.")
        else:
            plot(
                bar_figure(
                    ranking,
                    x="value",
                    y="dimension",
                    title="Produtos com maior receita reconhecida",
                    x_title="Receita reconhecida",
                    orientation="h",
                    money=True,
                )
            )
    with right:
        abc = grouped_metric(products, "abc_class", "recognized_revenue")
        if abc.empty:
            abc = grouped_metric(categories, "abc_class", "recognized_revenue")
        if abc.empty:
            no_data("A classificação ABC não está disponível.")
        else:
            plot(
                donut_figure(
                    abc,
                    names="dimension",
                    values="value",
                    title="Receita reconhecida por classe ABC",
                )
            )
            st.caption(
                "As classes ABC seguem limites analíticos configurados no projeto; "
                "não representam um padrão universal."
            )

    category_left, category_right = st.columns(2)
    with category_left:
        category_revenue = grouped_metric(
            categories,
            "category",
            "recognized_revenue",
            top_n=12,
        ).sort_values("value")
        if category_revenue.empty:
            no_data("A receita por categoria não está disponível.")
        else:
            plot(
                bar_figure(
                    category_revenue,
                    x="value",
                    y="dimension",
                    title="Categorias por receita reconhecida",
                    x_title="Receita reconhecida",
                    orientation="h",
                    money=True,
                )
            )
    with category_right:
        category_column = resolve_column(categories, "category")
        recognized_revenue_column = resolve_column(categories, "recognized_revenue")
        recognized_profit_column = resolve_column(categories, "recognized_profit")
        category_margin = pd.DataFrame(columns=["dimension", "value"])
        if (
            category_column is not None
            and recognized_revenue_column is not None
            and recognized_profit_column is not None
        ):
            category_margin = (
                pd.DataFrame(
                    {
                        "dimension": categories[category_column],
                        "value": pd.to_numeric(
                            categories[recognized_profit_column], errors="coerce"
                        )
                        / pd.to_numeric(
                            categories[recognized_revenue_column], errors="coerce"
                        ).replace(0, np.nan),
                    }
                )
                .nlargest(12, "value")
                .sort_values("value")
            )
        if category_margin.empty:
            no_data("A margem percentual por categoria não está disponível.")
        else:
            category_margin["value"] = category_margin["value"].map(normalise_rate)
            plot(
                bar_figure(
                    category_margin,
                    x="value",
                    y="dimension",
                    title="Margem reconhecida por categoria",
                    x_title="Margem reconhecida",
                    orientation="h",
                    percent=True,
                )
            )

    section_header(
        "Produtos de baixa saída",
        "Itens com menor quantidade vendida no recorte; receita e margem dão contexto.",
    )
    quantity_column = resolve_column(products, "quantity")
    if products.empty or quantity_column is None:
        no_data("A quantidade vendida por produto não está disponível.")
    else:
        low_movement = products.assign(
            _dashboard_quantity=pd.to_numeric(products[quantity_column], errors="coerce")
        ).sort_values("_dashboard_quantity")
        dataframe_table(low_movement.drop(columns=["_dashboard_quantity"]).head(30))
    download_csv(
        product_source,
        filename="produtos_categorias_filtrados.csv",
        key="download_products",
        label="Baixar desempenho completo de produtos (.csv)",
        exclude_columns=("product_key", "category_key"),
    )


def render_regions_channels(context: DashboardContext) -> None:
    """Página 6 — desempenho geográfico e por canal de venda."""

    page_header(
        "Regiões e canais",
        "Receita reconhecida, ticket, lucro e cancelamentos por mercado e canal.",
    )
    sales = _unique_orders(context.frame("vw_sales_overview"))
    channels = context.frame("vw_channel_performance")
    if sales.empty and channels.empty:
        no_data("As views de regiões e canais ainda não estão disponíveis.")
        return

    channel_values = text_series(
        channels if not channels.empty else sales,
        "sales_channel",
    )
    region_values = text_series(sales, "region")
    channel_count = int(channel_values.dropna().nunique()) if not channel_values.empty else 0
    region_count = int(region_values.dropna().nunique()) if not region_values.empty else 0
    channel_revenue = grouped_metric(
        channels if not channels.empty else sales,
        "sales_channel",
        "recognized_revenue",
        aggregation="sum",
    ).sort_values("value", ascending=False)
    top_channel = str(channel_revenue.iloc[0]["dimension"]) if not channel_revenue.empty else "—"
    top_channel_revenue = (
        float(channel_revenue.iloc[0]["value"]) if not channel_revenue.empty else None
    )
    kpis = st.columns(4)
    kpis[0].metric("Canais com pedidos criados", format_number(channel_count))
    kpis[1].metric("Regiões com pedidos criados", format_number(region_count))
    kpis[2].metric("Canal líder em receita reconhecida", top_channel)
    kpis[3].metric("Receita reconhecida do canal líder", format_brl(top_channel_revenue))
    st.caption(
        "Canais e regiões contam dimensões presentes em pedidos criados; a liderança "
        "é determinada pela receita reconhecida de pedidos comerciais válidos."
    )

    left, right = st.columns(2)
    with left:
        if channel_revenue.empty:
            no_data("A receita por canal não está disponível.")
        else:
            plot(
                bar_figure(
                    channel_revenue.sort_values("value"),
                    x="value",
                    y="dimension",
                    title="Receita reconhecida por canal",
                    x_title="Receita reconhecida",
                    orientation="h",
                    money=True,
                )
            )
    with right:
        region_revenue = grouped_metric(
            sales,
            "region",
            "recognized_revenue",
            aggregation="sum",
        ).sort_values("value")
        if region_revenue.empty:
            no_data("A receita por região não está disponível.")
        else:
            plot(
                bar_figure(
                    region_revenue,
                    x="value",
                    y="dimension",
                    title="Receita reconhecida por região",
                    x_title="Receita reconhecida",
                    orientation="h",
                    money=True,
                )
            )

    section_header("Indicadores por canal")
    dataframe_table(channels)
    download_csv(
        channels if not channels.empty else sales,
        filename="regioes_canais_filtrados.csv",
        key="download_regions_channels",
    )


def render_operations(context: DashboardContext) -> None:
    """Página 6 — entregas, cancelamentos, devoluções, vendedores e funil."""

    page_header(
        "Operações e entregas",
        "Prazo, atrasos, cancelamentos, devoluções, frete, vendedores e perdas no funil.",
    )
    sales = context.frame("vw_sales_overview")
    order_cycle = context.frame("vw_operational_funnel_orders")
    delivery = order_cycle if context.has_relation("vw_operational_funnel_orders") else sales
    cancellations = sales
    returns = context.frame("vw_return_analysis")
    sellers = context.frame("vw_seller_performance")
    funnel = _first_frame(
        context,
        "vw_operational_funnel_orders",
        "vw_operational_funnel",
        "gold_operational_funnel",
    )
    has_order_funnel = context.has_relation("vw_operational_funnel_orders")
    if delivery.empty and cancellations.empty and returns.empty and sellers.empty and funnel.empty:
        no_data("As views operacionais ainda não estão disponíveis.")
        return

    delivery_source = (
        funnel.loc[funnel["stage_delivered"].fillna(False)]
        if has_order_funnel and "stage_delivered" in funnel
        else delivery
    )
    delivery_orders = _unique_orders(delivery_source)
    delivery_days = average_metric(delivery_orders, "delivery_days")
    late_rate = boolean_rate(delivery_orders, "is_late")
    if late_rate is None:
        late_rate = average_rate(sellers, "late_rate")
    on_time_rate = 1 - late_rate if late_rate is not None else None
    cancellation_source = funnel if has_order_funnel else cancellations
    cancellation_rate = _cancel_rate(cancellation_source)
    freight = total_metric(delivery_orders, "freight")
    avg_freight = safe_divide(freight, float(count_orders(delivery_orders)))
    completed_return_column = resolve_column(returns, "quality_status")
    completed_returns = returns
    if "is_completed_return" in returns:
        completed_returns = returns.loc[returns["is_completed_return"].fillna(False)]
    elif completed_return_column is not None:
        completed_returns = returns.loc[
            returns[completed_return_column].astype("string").str.lower().eq("completed")
        ]
    returned_orders = count_orders(completed_returns)
    valid_order_source = funnel if has_order_funnel else sales
    canceled_column = resolve_column(valid_order_source, "is_canceled")
    valid_orders = count_orders(
        valid_order_source.loc[~valid_order_source[canceled_column].fillna(False)]
        if canceled_column is not None
        else valid_order_source
    )
    returned_order_rate = safe_divide(float(returned_orders), float(valid_orders))
    refund_amount = total_metric(completed_returns, "refund")
    kpis = _metric_columns(7)
    kpis[0].metric(
        "Prazo médio de entrega",
        f"{format_number(delivery_days, decimals=1)} dias",
    )
    kpis[1].metric(metric_title("on_time_delivery_rate"), format_percent(on_time_rate))
    kpis[2].metric(metric_title("late_delivery_rate"), format_percent(late_rate))
    kpis[3].metric(metric_title("cancellation_rate"), format_percent(cancellation_rate))
    kpis[4].metric("Frete médio por pedido entregue", format_brl(avg_freight))
    kpis[5].metric(
        metric_title("completed_return_order_rate"),
        format_percent(returned_order_rate),
    )
    kpis[6].metric("Valor reembolsado em devoluções concluídas", format_brl(refund_amount))
    st.caption(
        "Taxas de prazo usam pedidos entregues; cancelamento usa todos os pedidos "
        "criados; devolução usa pedidos comerciais válidos."
    )

    left, right = st.columns(2)
    with left:
        seller_source = delivery_source
        if (
            not has_order_funnel and not context.has_relation("vw_delivery_performance")
        ) or resolve_column(seller_source, "seller") is None:
            seller_source = sellers
        else:
            order_column = resolve_column(seller_source, "order_id")
            seller_column = resolve_column(seller_source, "seller")
            if order_column is not None and seller_column is not None:
                seller_source = seller_source.drop_duplicates(subset=[order_column, seller_column])
        seller_data = grouped_metric(
            seller_source,
            "seller",
            ("is_late" if resolve_column(seller_source, "is_late") is not None else "late_rate"),
            aggregation="mean",
            top_n=12,
        ).sort_values("value")
        if seller_data.empty:
            no_data("A taxa de atraso por vendedor não está disponível.")
        else:
            seller_data["value"] = seller_data["value"].map(normalise_rate)
            plot(
                bar_figure(
                    seller_data,
                    x="value",
                    y="dimension",
                    title="Vendedores com maior taxa de atraso",
                    x_title="Atraso",
                    orientation="h",
                    percent=True,
                )
            )
    with right:
        region_data = grouped_metric(
            delivery_orders,
            "region",
            "delivery_days",
            aggregation="mean",
        ).sort_values("value")
        if region_data.empty:
            no_data("O prazo de entrega por região não está disponível.")
        else:
            plot(
                bar_figure(
                    region_data,
                    x="value",
                    y="dimension",
                    title="Prazo médio por região",
                    x_title="Dias",
                    orientation="h",
                )
            )
    section_header(
        FUNNEL_UNIVERSE_TITLE,
        FUNNEL_UNIVERSE_DESCRIPTION,
    )
    funnel_data = _funnel_summary(funnel)
    if funnel_data.empty:
        no_data("As etapas e contagens do funil não estão disponíveis.")
    else:
        universe = int(funnel_data.iloc[0]["reached_orders"])
        valid_funnel_orders = count_orders(
            funnel.loc[~funnel["is_cancelled"].fillna(False)]
            if "is_cancelled" in funnel
            else funnel
        )
        universe_columns = _metric_columns(2, max_per_row=2)
        universe_columns[0].metric(
            "Universo do funil",
            format_number(universe),
            help="Pedidos criados no período e nos filtros selecionados, incluindo cancelados.",
        )
        universe_columns[1].metric(
            "Pedidos comerciais válidos",
            format_number(valid_funnel_orders),
            help="Mesmo recorte, excluindo cancelados; é o universo usado pelos KPIs de vendas.",
        )
        figure = go.Figure(
            go.Funnel(
                y=funnel_data["stage_name"],
                x=funnel_data["reached_orders"],
                textinfo="value+percent initial+percent previous",
                marker={
                    "color": [
                        COLORS["blue"],
                        COLORS["cyan"],
                        COLORS["teal"],
                        COLORS["green"],
                        COLORS["amber"],
                    ][: len(funnel_data)]
                },
            )
        )
        plot(style_figure(figure, title="Conversão entre etapas", height=420))

        alert_text = _funnel_alert_text(funnel_data)
        if alert_text is not None:
            st.warning(alert_text)

        loss_column, time_column = st.columns(2)
        with loss_column:
            loss_data = funnel_data[["stage_name", "lost_orders"]].rename(
                columns={"stage_name": "dimension", "lost_orders": "value"}
            )
            loss_data = loss_data.sort_values("value")
            if loss_data.empty:
                no_data("A perda por etapa não está disponível.")
            else:
                plot(
                    bar_figure(
                        loss_data,
                        x="value",
                        y="dimension",
                        title="Perda por etapa",
                        x_title="Pedidos",
                        orientation="h",
                    )
                )
        with time_column:
            raw_stage_hours = pd.to_numeric(funnel_data["avg_hours_from_previous"], errors="coerce")
            if raw_stage_hours.empty or not raw_stage_hours.notna().any():
                no_data("O tempo médio entre etapas não está disponível.")
            else:
                time_data = funnel_data[["stage_name", "avg_hours_from_previous"]].rename(
                    columns={
                        "stage_name": "dimension",
                        "avg_hours_from_previous": "value",
                    }
                )
                time_data = time_data.sort_values("value")
                plot(
                    bar_figure(
                        time_data,
                        x="value",
                        y="dimension",
                        title="Tempo médio desde a etapa anterior",
                        x_title="Horas",
                        orientation="h",
                    )
                )

    cancellation_left, detail_right = st.columns(2)
    with cancellation_left:
        cancellation_data = grouped_metric(
            cancellation_source,
            "category",
            (
                "is_canceled"
                if resolve_column(cancellation_source, "is_canceled") is not None
                else "cancellation_rate"
            ),
            aggregation="mean",
            top_n=12,
        ).sort_values("value")
        if cancellation_data.empty:
            no_data("O cancelamento por categoria não está disponível.")
        else:
            cancellation_data["value"] = cancellation_data["value"].map(normalise_rate)
            plot(
                bar_figure(
                    cancellation_data,
                    x="value",
                    y="dimension",
                    title="Taxa de cancelamento por categoria",
                    x_title="Taxa",
                    orientation="h",
                    percent=True,
                )
            )
    with detail_right:
        section_header("Detalhe de entregas")
        dataframe_table(delivery_source)

    return_left, return_right = st.columns(2)
    with return_left:
        reason_column = "return_reason" if "return_reason" in completed_returns else None
        if completed_returns.empty or reason_column is None:
            no_data("As devoluções concluídas por motivo não estão disponíveis.")
        else:
            reason_data = (
                completed_returns.groupby(reason_column, as_index=False)
                .agg(refund_amount=("recognized_refund_amount", "sum"))
                .sort_values("refund_amount")
            )
            plot(
                bar_figure(
                    reason_data,
                    x="refund_amount",
                    y=reason_column,
                    title="Reembolsos por motivo de devolução",
                    x_title="Valor reembolsado",
                    orientation="h",
                    money=True,
                )
            )
    with return_right:
        section_header("Detalhe de devoluções")
        dataframe_table(returns)
    download_csv(
        (delivery_source if not delivery_source.empty else sellers),
        filename="operacoes_entregas_filtradas.csv",
        key="download_operations",
        label="Baixar detalhe filtrado de entregas (.csv)",
        exclude_columns=("order_key", "customer_key", "seller_key"),
    )


def render_experience(context: DashboardContext) -> None:
    """Página 7 — avaliações e relação com a entrega."""

    page_header(
        "Experiência do cliente",
        "Avaliações, sinais negativos e relação entre atraso, categoria e satisfação.",
    )
    analysis = build_experience_analysis(context.frame("vw_customer_experience_reviews"))
    source = analysis.reviews
    if source.empty:
        no_data("A view canônica de experiência ainda não está disponível.")
        return

    overall = analysis.overall
    late_column = resolve_column(source, "is_late")
    late = analysis.late
    delivery_days = average_metric(source, "delivery_days")
    kpis = _metric_columns(4, max_per_row=4)
    kpis[0].metric(
        "Avaliação média",
        f"{format_number(overall.average_score, decimals=2)} / 5",
    )
    kpis[1].metric("Avaliações válidas", format_number(overall.review_count))
    kpis[2].metric(metric_title("negative_review_rate"), format_percent(overall.negative_rate))
    kpis[3].comparison_metric(
        title="Nota média com atraso",
        current_value=late.average_score,
        comparison_value=overall.average_score,
        value_formatter=lambda value: f"{format_number(value, decimals=2)} / 5",
        unit="score",
        calculation="difference",
        favorable_direction="increase",
        comparison_reference="versus média geral",
        decimals=2,
        null_text="Sem média geral comparável",
    )
    if delivery_days is not None:
        st.caption(f"Prazo médio observado na base de avaliações: {delivery_days:.1f} dias.")

    delay_left, category_right = st.columns(2)
    with delay_left:
        if late_column is None:
            no_data("A flag de atraso e a nota são necessárias para a comparação.")
        else:
            grouped = analysis.by_delivery
            if grouped.empty:
                no_data()
            else:
                plot(
                    bar_figure(
                        grouped.rename(columns={"average_score": "value"}),
                        x="dimension",
                        y="value",
                        title="Nota média das reviews válidas por situação da entrega",
                        x_title="",
                        y_title="Nota média",
                    )
                )
                st.caption(
                    f"Partição completa: {int(grouped['reviews'].sum()):,} reviews; "
                    "cada review aparece uma única vez.".replace(",", ".")
                )
    with category_right:
        category_score = analysis.by_category.sort_values("average_score")
        if category_score.empty:
            no_data("A avaliação média por categoria não está disponível.")
        else:
            plot(
                bar_figure(
                    category_score.rename(columns={"average_score": "value"}),
                    x="value",
                    y="dimension",
                    title="Nota média por categoria principal do pedido",
                    x_title="Nota média",
                    orientation="h",
                )
            )
            st.caption(
                "Categoria principal = maior valor líquido no pedido, com desempate "
                "pela chave da categoria. A classificação é mutuamente exclusiva."
            )

    trend = time_series(source, "review_score", aggregation="mean")
    if not trend.empty:
        plot(
            line_figure(
                trend,
                x="period",
                y="value",
                title="Tendência da avaliação média",
                y_title="Nota média",
            )
        )
    else:
        st.info(
            "A view agregada de avaliações não possui dimensão temporal; "
            "o gráfico de tendência usa entregas quando a nota está disponível."
        )

    delay_groups = analysis.by_delivery
    reconciliation = pd.concat(
        [
            pd.DataFrame(
                [
                    {
                        "indicador": "Média geral",
                        "reviews": overall.review_count,
                        "score_sum": overall.score_sum,
                        "average_score": overall.average_score,
                        "source": "vw_customer_experience_reviews",
                        "filters": "Filtros globais aplicáveis",
                        "grain": "review_id",
                    },
                    {
                        "indicador": "Avaliações negativas (notas 1-2)",
                        "reviews": overall.review_count,
                        "score_sum": overall.score_sum,
                        "average_score": overall.average_score,
                        "source": "vw_customer_experience_reviews",
                        "filters": "Filtros globais aplicáveis",
                        "grain": "review_id",
                    },
                ]
            ),
            delay_groups.rename(
                columns={
                    "dimension": "indicador",
                    "average_score": "average_score",
                }
            ).assign(
                indicador=lambda data: "Entrega: " + data["indicador"].astype(str),
                source="vw_customer_experience_reviews",
                filters="Filtros globais aplicáveis",
                grain="review_id por situação",
            ),
            category_score.rename(
                columns={
                    "dimension": "indicador",
                    "average_score": "average_score",
                }
            ).assign(
                indicador=lambda data: "Categoria principal: " + data["indicador"].astype(str),
                source="vw_customer_experience_reviews",
                filters="Filtros globais aplicáveis",
                grain="review_id por categoria principal",
            ),
        ],
        ignore_index=True,
    )
    with st.expander("Reconciliação dos indicadores", expanded=False):
        dataframe_table(reconciliation)

    section_header("Dados de avaliações válidas")
    dataframe_table(source)
    download_csv(
        source,
        filename="experiencia_cliente_filtrada.csv",
        key="download_experience",
        exclude_columns=("review_key",),
    )


def _frame_for_run(frame: pd.DataFrame, run_id: object | None) -> pd.DataFrame:
    """Seleciona um run específico sem assumir a ordem lexical do identificador."""

    if frame.empty or run_id is None:
        return frame.copy()
    run_column = resolve_column(frame, "run_id")
    if run_column is None:
        return frame.copy()
    return frame.loc[frame[run_column].eq(run_id)].copy()


def _quality_run_details(
    context: DashboardContext,
) -> tuple[pd.DataFrame, pd.Timestamp | None, float, int]:
    """Reconcilia regras, horário e quarentena da execução mais recente."""

    quality = context.frame("fact_data_quality")
    if quality.empty:
        quality = context.frame("vw_data_quality_summary")
    if quality.empty:
        return quality.copy(), None, 0.0, 0

    run_column = resolve_column(quality, "run_id")
    checked_column = resolve_column(quality, "checked_at")
    latest = quality.copy()
    latest["_checked"] = (
        pd.to_datetime(latest[checked_column], errors="coerce")
        if checked_column is not None
        else pd.NaT
    )

    latest_run: object | None = None
    if run_column is not None and latest[run_column].notna().any():
        run_dates = latest.groupby(run_column, dropna=True)["_checked"].max()
        dated_runs = run_dates.dropna()
        latest_run = (
            dated_runs.idxmax()
            if not dated_runs.empty
            else latest.loc[latest[run_column].notna(), run_column].iloc[-1]
        )
        latest = _frame_for_run(latest, latest_run)
    elif latest["_checked"].notna().any():
        latest = latest.loc[latest["_checked"].eq(latest["_checked"].max())]

    pipeline = context.frame("vw_pipeline_history")
    pipeline_run = _frame_for_run(pipeline, latest_run)
    if pipeline_run.empty and latest_run is None:
        pipeline_run = last_run_frame(pipeline)

    latest_date = latest["_checked"].max() if latest["_checked"].notna().any() else None
    if latest_date is None and not pipeline_run.empty:
        started_column = resolve_column(pipeline_run, "started_at")
        if started_column is not None:
            started = pd.to_datetime(pipeline_run[started_column], errors="coerce")
            latest_date = started.max() if started.notna().any() else None

    quarantine = context.frame("quarantine")
    if not quarantine.empty:
        rejected = float(len(quarantine))
    else:
        rejected_series = numeric_series(pipeline_run, "rejected_records")
        rejected = (
            float(rejected_series.max())
            if rejected_series.notna().any()
            else total_metric(latest, "rejected_records")
        )

    status_column = resolve_column(latest, "quality_status")
    table_column = resolve_column(latest, "table")
    failed = latest
    if status_column is not None:
        failed = latest.loc[latest[status_column].astype("string").str.casefold().eq("failed")]
    affected_tables = (
        int(failed[table_column].nunique(dropna=True)) if table_column is not None else 0
    )

    return latest, latest_date, rejected, affected_tables


def _pipeline_run_details(
    context: DashboardContext,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Combina o resumo histórico com as etapas Gold do mesmo run."""

    current = select_current_pipeline_run(
        context.frame("vw_pipeline_history"),
        context.frame("gold_pipeline_stages"),
    )
    return current.summary, current.stages


def render_quality(context: DashboardContext) -> None:
    """Página 8 — regras, ocorrências, registros e quarentena reconciliados."""

    page_header(
        "Qualidade dos dados",
        "Regras executadas, ocorrências, registros únicos afetados e quarentena.",
    )
    rules = context.frame("fact_data_quality")
    occurrences = context.frame("vw_data_quality_occurrences")
    if rules.empty or occurrences.empty:
        no_data(
            "As fontes canônicas `fact_data_quality` e "
            "`vw_data_quality_occurrences` precisam estar disponíveis."
        )
        return

    run_dates = (
        rules.assign(_run_at=pd.to_datetime(rules["run_at"], errors="coerce"))
        .groupby("run_id", as_index=False)["_run_at"]
        .min()
        .sort_values("_run_at")
    )
    latest_run = str(run_dates.iloc[-1]["run_id"])
    min_date = run_dates["_run_at"].min().date()
    max_date = run_dates["_run_at"].max().date()

    with st.expander("Filtros da qualidade", expanded=True):
        first, second, third = st.columns(3)
        run_selection = first.selectbox(
            "Execução",
            ["Última execução", "Histórico acumulado", *run_dates["run_id"].tolist()],
            key="quality_run_filter",
        )
        period = second.date_input(
            "Período das execuções",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="quality_period_filter",
        )
        quarantine_selection = third.selectbox(
            "Quarentena",
            ["Todos", "Somente em quarentena", "Fora da quarentena"],
            key="quality_quarantine_filter",
        )
        fourth, fifth, sixth, seventh = st.columns(4)
        severities = fourth.multiselect(
            "Severidade",
            sorted(rules["severity"].dropna().astype(str).unique()),
            key="quality_severity_filter",
            format_func=lambda value: str(localize_value(value)),
        )
        entities = fifth.multiselect(
            "Entidade",
            sorted(occurrences["entity"].dropna().astype(str).unique()),
            key="quality_entity_filter",
        )
        rule_codes = sixth.multiselect(
            "Regra",
            sorted(rules["rule_id"].dropna().astype(str).unique()),
            key="quality_rule_filter",
        )
        statuses = seventh.multiselect(
            "Status",
            sorted(rules["status"].dropna().astype(str).unique()),
            key="quality_status_filter",
            format_func=lambda value: str(localize_value(value)),
        )

    selected_runs = (
        [latest_run]
        if run_selection == "Última execução"
        else None
        if run_selection == "Histórico acumulado"
        else [str(run_selection)]
    )
    quarantined = (
        True
        if quarantine_selection == "Somente em quarentena"
        else False
        if quarantine_selection == "Fora da quarentena"
        else None
    )
    start_date = pd.Timestamp(period[0]) if isinstance(period, tuple) and period else None
    end_date = (
        pd.Timestamp(period[-1]) if isinstance(period, tuple) and len(period) > 1 else start_date
    )
    filtered_rules, filtered_occurrences = filter_quality_frames(
        rules,
        occurrences,
        run_ids=selected_runs,
        severities=severities,
        entities=entities,
        rule_codes=rule_codes,
        statuses=statuses,
        quarantined=quarantined,
        start_date=start_date,
        end_date=end_date,
    )
    metrics = quality_metrics(filtered_rules, filtered_occurrences)
    scope_label = latest_run if run_selection == "Última execução" else str(run_selection)
    scoped_dates = pd.to_datetime(filtered_rules["run_at"], errors="coerce")
    latest_date = scoped_dates.max() if scoped_dates.notna().any() else None
    pipeline = context.frame("vw_pipeline_history")
    pipeline_scope = _frame_for_run(
        pipeline,
        latest_run if run_selection == "Histórico acumulado" else selected_runs[0],
    )
    pipeline_status_column = resolve_column(pipeline_scope, "pipeline_status")
    run_status = (
        str(pipeline_scope[pipeline_status_column].dropna().iloc[-1])
        if pipeline_status_column is not None
        and pipeline_scope[pipeline_status_column].notna().any()
        else "Não informado"
    )

    section_header(
        "Visão da execução selecionada",
        f"Universo: {scope_label}. Todos os cards abaixo usam os filtros locais.",
    )
    kpis = _metric_columns(8, max_per_row=4)
    kpis[0].metric("Status da execução", run_status)
    kpis[1].metric("Data e hora", format_datetime(latest_date))
    kpis[2].metric("Regras executadas", format_number(metrics.rules_executed))
    kpis[3].metric(
        "Taxa de regras aprovadas",
        format_percent(metrics.rule_approval_rate),
        secondary=(
            f"{format_number(metrics.rules_passed)} de "
            f"{format_number(metrics.rules_executed)} regras"
        ),
    )
    kpis[4].metric("Regras reprovadas", format_number(metrics.rules_failed))
    kpis[5].metric("Ocorrências de regras", format_number(metrics.occurrences))
    kpis[6].metric(
        "Registros únicos afetados",
        format_number(metrics.unique_affected_records),
    )
    kpis[7].metric(
        "Registros em quarentena",
        format_number(metrics.quarantined_records),
        secondary="Registros únicos bloqueados",
    )
    supporting = _metric_columns(3, max_per_row=3)
    supporting[0].metric(
        "Ocorrências por registro afetado",
        format_number(metrics.occurrences_per_affected_record, decimals=2),
    )
    supporting[1].metric(
        "Registros com múltiplas violações",
        format_number(metrics.records_with_multiple_occurrences),
    )
    supporting[2].metric(
        "Registros afetados não bloqueados",
        format_number(metrics.non_quarantined_records),
    )
    st.info(
        "Uma ocorrência é a violação de uma regra. Um mesmo registro pode violar "
        "várias regras. Apenas condições bloqueantes tratadas pela limpeza enviam "
        "o registro para quarentena."
    )

    status_left, severity_right = st.columns(2)
    with status_left:
        status_data = (
            filtered_rules.groupby("status", as_index=False)
            .size()
            .rename(columns={"status": "dimension", "size": "value"})
        )
        if status_data.empty:
            no_data("O status das regras não está disponível.")
        else:
            plot(
                donut_figure(
                    status_data,
                    names="dimension",
                    values="value",
                    title="Regras executadas por status",
                )
            )
    with severity_right:
        severity_data = (
            filtered_occurrences.groupby("severity", as_index=False)
            .size()
            .rename(columns={"size": "value"})
        )
        if severity_data.empty:
            no_data("Não há ocorrências para as severidades selecionadas.")
        else:
            severity_colors = {
                "info": COLORS["blue"],
                "warning": COLORS["amber"],
                "error": COLORS["red"],
                "critical": COLORS["purple"],
            }
            figure = px.bar(
                severity_data,
                x="severity",
                y="value",
                color="severity",
                color_discrete_map=severity_colors,
            )
            figure = style_figure(
                figure,
                title="Ocorrências por severidade",
                show_legend=False,
            )
            figure.update_xaxes(title="Severidade")
            figure.update_yaxes(title="Ocorrências", rangemode="tozero")
            plot(figure)

    section_header(
        "Histórico de execuções",
        "Eventos discretos no grão de execução, separados dos cards do recorte atual.",
    )
    canonical_history = context.frame("vw_data_quality_run_summary")
    try:
        history_scope = prepare_quality_history(canonical_history)
    except HistoryDataError as exc:
        st.error(f"O histórico de qualidade viola o grão por execução: {exc}")
        history_scope = prepare_quality_history(pd.DataFrame())
    history = history_scope.frame
    if history.empty:
        no_data("Não há histórico de execuções de qualidade.")
    else:
        st.caption(
            f"Exibindo {format_number(history_scope.displayed_runs)} das "
            f"{format_number(history_scope.total_runs)} execuções mais recentes "
            f"(limite configurado: {HISTORY_DISPLAY_LIMIT})."
        )
        tooltip = quality_tooltip_frame(history).to_numpy()
        history_columns = st.columns(3)
        with history_columns[0]:
            figure = go.Figure(
                go.Bar(
                    x=history["axis_label"],
                    y=history["occurrences"],
                    customdata=tooltip,
                    marker_color=COLORS["blue"],
                    hovertemplate=(
                        "Execução: %{customdata[0]}<br>"
                        "Início: %{customdata[1]}<br>"
                        "Regras executadas: %{customdata[3]}<br>"
                        "Regras reprovadas: %{customdata[4]}<br>"
                        "Ocorrências: %{customdata[5]}<br>"
                        "Registros afetados: %{customdata[6]}<br>"
                        "Quarentenas: %{customdata[7]}<br>"
                        "Taxa de aprovação: %{customdata[8]}<br>"
                        "Status: %{customdata[2]}<extra></extra>"
                    ),
                )
            )
            plot(style_figure(figure, title="Ocorrências por execução"))
        with history_columns[1]:
            affected = history.melt(
                id_vars=["axis_label"],
                value_vars=["unique_affected_records", "quarantined_records"],
                var_name="metric",
                value_name="value",
            )
            affected["metric"] = affected["metric"].map(
                {
                    "unique_affected_records": "Registros únicos afetados",
                    "quarantined_records": "Registros em quarentena",
                }
            )
            plot(
                bar_figure(
                    affected,
                    x="axis_label",
                    y="value",
                    color="metric",
                    title="Registros afetados e quarentenas",
                    y_title="Registros",
                )
            )
        with history_columns[2]:
            figure = go.Figure(
                go.Bar(
                    x=history["axis_label"],
                    y=history["rule_approval_rate"],
                    customdata=tooltip,
                    marker_color=COLORS["teal"],
                    hovertemplate=(
                        "Execução: %{customdata[0]}<br>"
                        "Início: %{customdata[1]}<br>"
                        "Taxa de aprovação: %{customdata[8]}<br>"
                        "Status: %{customdata[2]}<extra></extra>"
                    ),
                )
            )
            figure = style_figure(figure, title="Taxa de regras aprovadas")
            figure.update_yaxes(tickformat=".0%", range=[0, 1])
            plot(figure)

    with st.expander("Reconciliação dos indicadores"):
        dataframe_table(quality_reconciliation(metrics, run_label=scope_label))

    occurrence_tab, rule_tab, severity_tab = st.tabs(
        ["Ocorrências", "Regras executadas", "Semântica das severidades"]
    )
    with occurrence_tab:
        section_header(
            "Detalhe das ocorrências filtradas",
            "Uma linha por violação; `record_id` identifica o registro de origem.",
        )
        dataframe_table(filtered_occurrences)
        download_csv(
            filtered_occurrences,
            filename="ocorrencias_qualidade_filtradas.csv",
            key="download_quality_occurrences",
        )
    with rule_tab:
        section_header(
            "Regras executadas filtradas",
            "Uma linha por regra e execução, incluindo regras sem ocorrência.",
        )
        dataframe_table(filtered_rules)
        download_csv(
            filtered_rules,
            filename="regras_qualidade_filtradas.csv",
            key="download_quality_rules",
        )
    with severity_tab:
        section_header(
            "Ação efetiva por severidade",
            "A severidade prioriza a resposta; a limpeza determina o bloqueio do registro.",
        )
        dataframe_table(severity_contract())


def render_pipeline(context: DashboardContext) -> None:
    """Página 9 — observabilidade das execuções."""

    page_header(
        "Pipeline",
        "Última execução, duração, etapas, volumes processados, rejeições e histórico.",
    )
    history = context.frame("vw_pipeline_history")
    all_stages = context.frame("gold_pipeline_stages")
    if history.empty and all_stages.empty:
        no_data("O histórico do pipeline ainda não está disponível.")
        return

    try:
        latest, latest_stages = _pipeline_run_details(context)
    except PipelinePageDataError as exc:
        st.error(f"A execução atual do Pipeline viola o contrato: {exc}")
        return
    if not latest_stages.empty:
        try:
            latest_stages = validate_pipeline_stages(
                latest_stages,
                run_id=str(latest_stages["run_id"].iloc[0]),
            )
        except HistoryDataError as exc:
            st.error(f"As etapas do Pipeline violam o grão esperado: {exc}")
            latest_stages = pd.DataFrame()
    summary = latest
    stage_details = latest_stages
    run_column = resolve_column(stage_details if latest.empty else latest, "run_id")
    current_run_id = (
        str((stage_details if latest.empty else latest)[run_column].dropna().iloc[0])
        if run_column is not None
        and (stage_details if latest.empty else latest)[run_column].notna().any()
        else None
    )
    started_column = resolve_column(summary, "started_at")
    status_column = resolve_column(summary, "pipeline_status")
    stage_column = resolve_column(stage_details, "pipeline_stage")
    latest_started = (
        pd.to_datetime(summary[started_column], errors="coerce").min()
        if started_column is not None
        else None
    )
    latest_status = (
        str(summary[status_column].dropna().iloc[-1])
        if status_column is not None and summary[status_column].notna().any()
        else "Não informado"
    )
    timing = pipeline_timing(summary, latest_stages)
    processed_column = resolve_column(summary, "output_rows")
    rejected_column = resolve_column(summary, "rejected_records")
    processed = (
        optional_numeric_value(summary, processed_column) if processed_column is not None else None
    )
    rejected = (
        optional_numeric_value(summary, rejected_column) if rejected_column is not None else None
    )
    stages = (
        int(stage_details[stage_column].nunique(dropna=True))
        if stage_column is not None
        else len(stage_details)
    )

    kpis = _metric_columns(6)
    kpis[0].metric("Última execução", format_datetime(latest_started))
    kpis[1].metric("Status", str(localize_value(latest_status)))
    kpis[2].metric("Duração", format_duration(timing.total_seconds))
    kpis[3].metric("Etapas", format_number(stages))
    kpis[4].metric(metric_title("pipeline_raw_rows"), format_number(processed))
    kpis[5].metric("Linhas rejeitadas", format_number(rejected))
    st.caption(
        f"Run atual: {current_run_id or '—'}. "
        "Linhas Raw processadas representam o volume físico de entrada da execução; "
        "não são a soma dos volumes das etapas. Rejeitadas são linhas encaminhadas "
        "à quarentena pelo pipeline."
    )

    duration_left, volume_right = st.columns(2)
    with duration_left:
        display_stages = stage_details.copy()
        if stage_column is not None:
            display_stages[stage_column] = display_stages[stage_column].map(localize_value)
        duration_data = grouped_metric(
            display_stages,
            "pipeline_stage",
            "duration_seconds",
            aggregation="sum",
        )
        if duration_data.empty:
            no_data("A duração por etapa não está disponível.")
        else:
            plot(
                bar_figure(
                    duration_data.sort_values("value"),
                    x="value",
                    y="dimension",
                    title="Duração por etapa",
                    x_title="Duração (s)",
                    orientation="h",
                )
            )
            if timing.overhead_seconds is not None and timing.overhead_seconds < 0:
                st.error(
                    "A soma das etapas excede a duração total da execução; "
                    "revise os timestamps ou a sobreposição entre etapas."
                )
            elif timing.stage_seconds is not None and timing.overhead_seconds is not None:
                st.caption(
                    f"Soma das etapas: {format_duration(timing.stage_seconds)}. "
                    f"Duração total: {format_duration(timing.total_seconds)}. "
                    f"Diferença de orquestração/overhead: "
                    f"{format_duration(timing.overhead_seconds)}."
                )
    with volume_right:
        if stage_column is None:
            no_data("O nome da etapa não está disponível.")
        else:
            volume_parts: list[pd.DataFrame] = []
            for logical_name, label in (
                ("input_rows", "Lidas"),
                ("output_rows", "Volume reportado"),
                ("rejected_records", "Rejeitadas"),
            ):
                metric_column = resolve_column(stage_details, logical_name)
                if metric_column is None:
                    continue
                part = display_stages[[stage_column, metric_column]].copy()
                part.columns = ["Etapa", "Linhas"]
                part["Linhas"] = pd.to_numeric(part["Linhas"], errors="coerce")
                part["Tipo"] = label
                volume_parts.append(part)
            if not volume_parts:
                no_data("Os volumes por etapa não estão disponíveis.")
            else:
                volume_data = pd.concat(volume_parts, ignore_index=True)
                plot(
                    bar_figure(
                        volume_data,
                        x="Etapa",
                        y="Linhas",
                        color="Tipo",
                        title="Volume por etapa",
                        y_title="Linhas",
                    )
                )
                st.caption(
                    "Linhas representam entradas, saídas ou rejeições próprias de cada etapa. "
                    "Valores ausentes permanecem ausentes; não são convertidos em zero."
                )

    section_header("Histórico de execuções")
    try:
        pipeline_scope = prepare_pipeline_history(history)
    except HistoryDataError as exc:
        st.error(f"O histórico do Pipeline viola o grão por execução: {exc}")
        pipeline_scope = prepare_pipeline_history(pd.DataFrame())
    run_history = pipeline_scope.frame
    if run_history.empty:
        no_data("Não há histórico de execuções do Pipeline.")
    else:
        st.caption(
            f"Exibindo {format_number(pipeline_scope.displayed_runs)} das "
            f"{format_number(pipeline_scope.total_runs)} execuções mais recentes "
            f"(limite configurado: {HISTORY_DISPLAY_LIMIT})."
        )
        run_history = run_history.copy()
        run_history["processed_label"] = run_history["rows_processed"].map(format_number)
        run_history["rejected_label"] = run_history["rows_rejected"].map(format_number)
        run_history["stages_label"] = "Não disponível no histórico"
        if not latest_stages.empty and not run_history.empty:
            latest_run_id = str(latest_stages["run_id"].iloc[0])
            run_history.loc[run_history["run_id"].astype(str).eq(latest_run_id), "stages_label"] = (
                format_number(latest_stages["stage_name"].nunique())
            )
        customdata = pipeline_tooltip_frame(run_history).to_numpy()
        figure = go.Figure(
            go.Bar(
                x=run_history["axis_label"],
                y=run_history["duration_seconds"],
                customdata=customdata,
                marker_color=COLORS["blue"],
                hovertemplate=(
                    "Execução: %{customdata[0]}<br>"
                    "Início: %{customdata[1]}<br>"
                    "Duração: %{customdata[2]}<br>"
                    "Status: %{customdata[3]}<br>"
                    "Etapas: %{customdata[4]}<br>"
                    "Linhas processadas: %{customdata[5]}<br>"
                    "Rejeições: %{customdata[6]}<extra></extra>"
                ),
            )
        )
        figure = style_figure(figure, title="Duração total por execução")
        figure.update_xaxes(title="Execução", type="category")
        figure.update_yaxes(title="Duração (s)", rangemode="tozero")
        plot(figure)
    download_csv(
        history,
        filename="historico_pipeline.csv",
        key="download_pipeline",
        label="Baixar histórico de execuções (.csv)",
    )

    section_header("Etapas da execução mais recente")
    dataframe_table(stage_details)


PAGE_RENDERERS: dict[str, Callable[[DashboardContext], None]] = {
    "Resumo executivo": render_executive,
    "Vendas": render_sales,
    "Clientes": render_customers,
    "Coortes e retenção": render_cohorts,
    "Produtos e categorias": render_products,
    "Regiões e canais": render_regions_channels,
    "Operações e entregas": render_operations,
    "Experiência do cliente": render_experience,
    "Qualidade dos dados": render_quality,
    "Pipeline": render_pipeline,
}

__all__ = ["PAGE_RENDERERS"]

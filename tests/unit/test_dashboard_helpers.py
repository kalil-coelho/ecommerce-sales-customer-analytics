"""Stable unit tests for dashboard data, filters and metric helpers."""

from __future__ import annotations

from datetime import date

import duckdb
import pandas as pd
import plotly.graph_objects as go
import pytest

from ecommerce_analytics.dashboard.charts import brl_hover, empty_figure, style_figure
from ecommerce_analytics.dashboard.components import (
    DashboardContext,
    bar_figure,
    donut_figure,
    line_figure,
)
from ecommerce_analytics.dashboard.data import (
    DashboardDataError,
    database_fingerprint,
    discover_relations,
    read_relation,
)
from ecommerce_analytics.dashboard.filtering import (
    apply_global_filters,
    build_seller_identity,
    collect_filter_options,
    filter_frames,
    period_bounds,
    resolve_column,
)
from ecommerce_analytics.dashboard.formatting import (
    dataframe_to_csv,
    format_brl,
    format_date,
    format_datetime,
    format_duration,
    format_number,
    format_percent,
    localize_dataframe,
)
from ecommerce_analytics.dashboard.metrics import (
    average_metric,
    average_rate,
    boolean_rate,
    cohort_matrix,
    count_customers,
    count_orders,
    grouped_metric,
    last_run_frame,
    latest_value,
    margin_rate_metric,
    normalise_rate,
    period_growth,
    safe_divide,
    ticket_metric,
    time_series,
    total_metric,
)
from ecommerce_analytics.dashboard.models import GlobalFilters
from ecommerce_analytics.dashboard.pages import (
    FUNNEL_UNIVERSE_DESCRIPTION,
    FUNNEL_UNIVERSE_TITLE,
    PAGE_RENDERERS,
    _cancel_rate,
    _funnel_alert_text,
    _funnel_summary,
    _pipeline_run_details,
    _quality_run_details,
    _valid_order_rows,
)


def _funnel_order_fixture() -> pd.DataFrame:
    frame = pd.DataFrame({"order_id": [f"o{index:03d}" for index in range(181)]})
    frame["purchase_date"] = pd.Timestamp("2025-06-01")
    frame["stage_created"] = True
    frame["stage_paid"] = True
    frame["stage_shipped"] = frame.index < 158
    frame["stage_delivered"] = frame.index < 144
    frame["stage_reviewed"] = frame.index < 111
    frame["approved_at"] = pd.Timestamp("2025-06-01 01:00")
    frame["shipped_at"] = pd.NaT
    frame.loc[frame["stage_shipped"], "shipped_at"] = pd.Timestamp("2025-06-02")
    frame["delivered_at"] = pd.NaT
    frame.loc[frame["stage_delivered"], "delivered_at"] = pd.Timestamp("2025-06-05")
    frame["reviewed_at"] = pd.NaT
    frame.loc[frame["stage_reviewed"], "reviewed_at"] = pd.Timestamp("2025-06-06")
    frame["is_cancelled"] = frame.index >= 170
    return frame


def test_funnel_summary_is_monotonic_and_uses_displayed_denominators() -> None:
    summary = _funnel_summary(_funnel_order_fixture())

    assert summary["reached_orders"].tolist() == [181, 181, 158, 144, 111]
    assert summary["reached_orders"].diff().dropna().le(0).all()
    assert summary.loc[1, "reached_orders"] <= summary.loc[0, "reached_orders"]
    assert summary.loc[2, "reached_orders"] <= summary.loc[1, "reached_orders"]
    assert summary.loc[3, "reached_orders"] <= summary.loc[2, "reached_orders"]
    assert summary.loc[4, "reached_orders"] <= summary.loc[3, "reached_orders"]
    assert summary.loc[4, "conversion_from_previous"] == pytest.approx(111 / 144)
    assert summary.loc[4, "conversion_from_start"] == pytest.approx(111 / 181)


def test_funnel_alert_matches_the_counts_shown_in_the_chart() -> None:
    summary = _funnel_summary(_funnel_order_fixture())

    alert = _funnel_alert_text(summary)

    assert alert is not None
    assert "**Avaliado**" in alert
    assert "77,1%" in alert
    assert "(111/144)" in alert
    assert "61,3%" in alert
    assert "(111/181)" in alert


def test_funnel_universe_is_explicit_and_reconciles_to_order_grain() -> None:
    orders = _funnel_order_fixture()
    summary = _funnel_summary(orders)

    assert "todos os pedidos criados" in FUNNEL_UNIVERSE_TITLE.casefold()
    assert "inclui cancelados" in FUNNEL_UNIVERSE_DESCRIPTION.casefold()
    assert summary.iloc[0]["reached_orders"] == orders["order_id"].nunique()
    assert (~orders["is_cancelled"]).sum() <= summary.iloc[0]["reached_orders"]


def _seller_frames() -> dict[str, pd.DataFrame]:
    return {
        "vw_sales_overview": pd.DataFrame(
            {
                "order_id": ["o1", "o2"],
                "seller_id": ["s1", "s2"],
                "seller_name": ["Loja Azul", "Loja Verde"],
                "net_revenue": [100.0, 200.0],
            }
        ),
        "vw_delivery_performance": pd.DataFrame(
            {
                "order_id": ["o1", "o2"],
                "seller_id": ["s1", "s2"],
                "delivery_days": [3.0, 8.0],
            }
        ),
        "vw_review_analysis": pd.DataFrame(
            {
                "seller_name": ["Loja Azul", "Loja Verde"],
                "review_score": [5, 2],
            }
        ),
    }


def _page_context() -> DashboardContext:
    months = pd.to_datetime(["2025-01-01", "2025-02-01", "2025-03-01"])
    sales = pd.DataFrame(
        {
            "order_id": ["o1", "o2", "o3"],
            "purchase_date": months,
            "customer_id": ["c1", "c2", "c1"],
            "customer_type": ["Novo", "Novo", "Recorrente"],
            "state_code": ["SP", "RJ", "SP"],
            "region": ["Sudeste"] * 3,
            "category_name": ["Casa", "Moda", "Casa"],
            "seller_id": ["s1", "s2", "s1"],
            "seller_name": ["Loja 1", "Loja 2", "Loja 1"],
            "order_status": ["delivered"] * 3,
            "payment_type": ["card", "pix", "card"],
            "payment_installments": [2, 1, 3],
            "valid_order_count": [1, 1, 1],
            "net_revenue": [100.0, 200.0, 150.0],
            "margin_amount": [30.0, 70.0, 45.0],
            "is_late": [False, True, False],
            "delivery_days": [4.0, 8.0, 5.0],
            "freight_amount": [10.0, 20.0, 12.0],
            "review_score": [5.0, 2.0, 4.0],
        }
    )
    cohorts = pd.DataFrame(
        {
            "cohort_month": [months[0], months[0], months[1]],
            "activity_month": [months[0], months[1], months[1]],
            "month_number": [0, 1, 0],
            "cohort_size": [1, 1, 1],
            "active_customers": [1, 1, 1],
            "retention_rate": [1.0, 0.5, 1.0],
            "cohort_revenue": [100.0, 150.0, 200.0],
            "is_complete_month": [True, True, True],
        }
    )
    frames = {
        "vw_sales_overview": sales,
        "vw_monthly_revenue": pd.DataFrame(
            {
                "month_start": months,
                "net_revenue": [100.0, 200.0, 150.0],
                "margin_amount": [30.0, 70.0, 45.0],
                "orders": [1, 1, 1],
                "new_customers": [1, 1, 0],
                "recurring_customers": [0, 0, 1],
                "repeat_customer_rate": [0.0, 0.0, 1.0],
                "mom_revenue_growth": [None, 1.0, -0.25],
            }
        ),
        "vw_customer_summary": pd.DataFrame(
            {
                "customer_id": ["c1", "c2"],
                "orders": [2, 1],
                "net_revenue": [250.0, 200.0],
                "customer_type": ["Recorrente", "Compra única"],
            }
        ),
        "vw_product_performance": pd.DataFrame(
            {
                "product_name": ["Produto 1", "Produto 2"],
                "category_name": ["Casa", "Moda"],
                "orders": [2, 1],
                "quantity_sold": [3, 1],
                "net_revenue": [250.0, 200.0],
                "margin_amount": [75.0, 70.0],
                "margin_pct": [30.0, 35.0],
                "avg_review_score": [4.5, 2.0],
                "abc_class": ["A", "B"],
            }
        ),
        "vw_category_performance": pd.DataFrame(
            {
                "category_name": ["Casa", "Moda"],
                "orders": [2, 1],
                "quantity_sold": [3, 1],
                "net_revenue": [250.0, 200.0],
                "margin_amount": [75.0, 70.0],
                "margin_pct": [30.0, 35.0],
                "avg_review_score": [4.5, 2.0],
                "abc_class": ["A", "B"],
            }
        ),
        "vw_seller_performance": pd.DataFrame(
            {
                "seller_id": ["s1", "s2"],
                "seller_name": ["Loja 1", "Loja 2"],
                "orders": [2, 1],
                "late_delivery_rate": [0.0, 100.0],
            }
        ),
        "vw_delivery_performance": sales,
        "vw_customer_retention": cohorts.drop(columns="is_complete_month"),
        "vw_rfm_segments": pd.DataFrame(
            {
                "customer_id": ["c1", "c2"],
                "recency_days": [1, 30],
                "frequency_orders": [2, 1],
                "monetary_value": [250.0, 200.0],
                "segment": ["Campeões", "Em risco"],
            }
        ),
        "vw_cohort_retention": cohorts,
        "vw_cancellation_analysis": pd.DataFrame(
            {
                "month_start": months,
                "category_name": ["Casa", "Moda", "Casa"],
                "orders": [1, 1, 1],
                "cancelled_orders": [0, 1, 0],
                "cancellation_rate": [0.0, 100.0, 0.0],
            }
        ),
        "vw_review_analysis": pd.DataFrame(
            {
                "review_score": [5, 2, 4],
                "is_late": [False, True, False],
                "category_name": ["Casa", "Moda", "Casa"],
                "reviews": [1, 1, 1],
            }
        ),
        "vw_data_quality_summary": pd.DataFrame(
            {
                "run_id": ["r1", "r1"],
                "executed_at": pd.to_datetime(["2025-03-02"] * 2),
                "severity": ["warning", "error"],
                "status": ["passed", "failed"],
                "table_name": ["orders", "customers"],
                "rule_name": ["not_null", "fk"],
                "issue_count": [0, 1],
            }
        ),
        "vw_pipeline_history": pd.DataFrame(
            {
                "run_id": ["r1", "r1"],
                "started_at": pd.to_datetime(["2025-03-02 10:00", "2025-03-02 10:01"]),
                "status": ["success", "success"],
                "stage": ["extract", "load"],
                "rows_read": [3, 3],
                "rows_processed": [3, 3],
                "rows_rejected": [0, 0],
                "warning_count": [0, 0],
                "duration_seconds": [60.0, 60.0],
            }
        ),
        "vw_operational_funnel": pd.DataFrame(
            {
                "analysis_month": [months[-1]] * 3,
                "category_key": [0, 0, 0],
                "geography_key": [0, 0, 0],
                "stage_order": [1, 2, 3],
                "stage_name": ["Criado", "Pago", "Entregue"],
                "reached_orders": [3, 2, 1],
                "lost_orders": [0, 1, 1],
                "conversion_from_previous_pct": [100.0, 66.7, 50.0],
                "avg_hours_from_previous": [0.0, 1.0, 72.0],
            }
        ),
    }
    return DashboardContext(frames=frames, available_relations=tuple(frames))


def test_seller_identity_maps_id_and_name_across_relations() -> None:
    frames = _seller_frames()
    identity = build_seller_identity(frames.values())

    assert identity.labels == ("Loja Azul · s1", "Loja Verde · s2")
    assert identity.canonical_tokens(("Loja Azul · s1",)) == ("id:s1",)

    filtered = filter_frames(
        frames,
        GlobalFilters(sellers=("id:s1",)),
        seller_identity=identity,
    )

    assert filtered["vw_sales_overview"]["order_id"].tolist() == ["o1"]
    assert filtered["vw_delivery_performance"]["order_id"].tolist() == ["o1"]
    assert filtered["vw_review_analysis"]["seller_name"].tolist() == ["Loja Azul"]


@pytest.mark.parametrize("selected_alias", ["s2", "Loja Verde", "Loja Verde · s2"])
def test_seller_filter_accepts_both_aliases_and_display_label(
    selected_alias: str,
) -> None:
    frames = _seller_frames()
    identity = build_seller_identity(frames.values())

    result = apply_global_filters(
        frames["vw_delivery_performance"],
        GlobalFilters(sellers=(selected_alias,)),
        seller_identity=identity,
    )

    assert result["order_id"].tolist() == ["o2"]


def test_duplicate_seller_names_keep_id_specific_labels() -> None:
    frame = pd.DataFrame(
        {
            "seller_id": ["s1", "s2"],
            "seller_name": ["Loja Central", "Loja Central"],
        }
    )
    identity = build_seller_identity([frame])

    assert identity.labels == ("Loja Central · s1", "Loja Central · s2")
    assert identity.canonical_tokens(("Loja Central · s1",)) == ("id:s1",)
    assert set(identity.canonical_tokens(("Loja Central",))) == {"id:s1", "id:s2"}


def test_filter_options_use_canonical_seller_labels_only() -> None:
    frames = _seller_frames()
    identity = build_seller_identity(frames.values())

    options = collect_filter_options(
        frames.values(),
        seller_identity=identity,
    )

    assert options["seller"] == ("Loja Azul · s1", "Loja Verde · s2")
    assert "s1" not in options["seller"]
    assert "Loja Azul" not in options["seller"]


def test_global_filters_apply_available_dimensions_and_skip_pipeline_status() -> None:
    sales = pd.DataFrame(
        {
            "purchase_date": pd.to_datetime(["2025-01-10", "2025-02-10"]),
            "category_name": ["Casa", "Moda"],
            "state_code": ["SP", "RJ"],
            "order_status": ["delivered", "cancelled"],
        }
    )
    pipeline = pd.DataFrame({"status": ["success"], "stage": ["load"]})
    filters = GlobalFilters(
        start_date=date(2025, 2, 1),
        end_date=date(2025, 2, 28),
        geography=("RJ",),
        categories=("Moda",),
        statuses=("cancelled",),
    )

    result = filter_frames(
        {
            "vw_sales_overview": sales,
            "vw_pipeline_history": pipeline,
        },
        filters,
    )

    assert result["vw_sales_overview"].index.tolist() == [1]
    assert len(result["vw_pipeline_history"]) == 1


def test_period_schema_and_metric_helpers_reconcile() -> None:
    frame = pd.DataFrame(
        {
            "purchase_date": pd.to_datetime(["2025-01-01", "2025-02-01"]),
            "order_id": ["o1", "o2"],
            "customer_id": ["c1", "c1"],
            "valid_order_count": [1, 1],
            "net_revenue": [100.0, 150.0],
            "margin_amount": [25.0, 45.0],
        }
    )

    assert resolve_column(frame, "revenue") == "net_revenue"
    assert period_bounds([frame]) == (date(2025, 1, 1), date(2025, 2, 1))
    assert count_orders(frame) == 2
    assert count_customers(frame) == 1
    assert ticket_metric(frame) == pytest.approx(125.0)
    assert margin_rate_metric(frame) == pytest.approx(0.28)
    assert period_growth(frame) == pytest.approx(0.5)
    assert normalise_rate(35) == pytest.approx(0.35)


def test_metric_aggregations_cover_aggregated_and_row_level_grains() -> None:
    frame = pd.DataFrame(
        {
            "month_start": pd.to_datetime(["2025-01-01", "2025-01-20", "2025-02-01"]),
            "category_name": ["Casa", "Casa", "Moda"],
            "orders": [2, 1, 3],
            "net_revenue": [100.0, 50.0, 300.0],
            "cancellation_rate": [10.0, 20.0, 30.0],
        }
    )

    assert total_metric(frame, "revenue") == 450
    assert average_metric(frame, "revenue") == 150
    assert average_rate(frame, "cancellation_rate") == pytest.approx(0.2)
    assert latest_value(frame, "revenue") == 300
    assert safe_divide(5, 2) == 2.5
    assert safe_divide(5, 0) is None

    trend = time_series(frame, "revenue")
    grouped = grouped_metric(frame, "category", "revenue")

    assert trend["value"].tolist() == [150.0, 300.0]
    assert grouped.set_index("dimension").loc["Casa", "value"] == 150
    assert grouped.set_index("dimension").loc["Moda", "value"] == 300


def test_cancellation_rate_deduplicates_orders_before_calculating_ratio() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o2", "o3"],
            "is_cancelled": [True, True, False, False],
            "orders": [1, 1, 1, 1],
            "cancelled_orders": [1, 1, 0, 0],
        }
    )

    assert _cancel_rate(frame) == pytest.approx(1 / 3)


def test_valid_order_rows_excludes_cancelled_customers_from_executive_base() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["o1", "o2", "o3"],
            "customer_id": ["active", "cancel-only", "active"],
            "valid_order_count": [1, 0, 1],
            "is_cancelled": [False, True, False],
        }
    )

    valid = _valid_order_rows(frame)

    assert valid["order_id"].tolist() == ["o1", "o3"]
    assert count_customers(valid) == 1


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([True, False, True], 2 / 3),
        ([1, 0, 1], 2 / 3),
        (["sim", "não", "late"], 2 / 3),
    ],
)
def test_boolean_rate_supports_common_flag_representations(
    values: list[object],
    expected: float,
) -> None:
    assert boolean_rate(pd.DataFrame({"is_late": values}), "is_late") == pytest.approx(expected)


def test_latest_pipeline_run_keeps_every_stage() -> None:
    frame = pd.DataFrame(
        {
            "run_id": ["old", "new", "new"],
            "started_at": pd.to_datetime(
                [
                    "2025-01-01 00:00",
                    "2025-02-01 00:00",
                    "2025-02-01 00:01",
                ]
            ),
            "stage": ["extract", "extract", "load"],
        }
    )

    latest = last_run_frame(frame)

    assert latest["run_id"].tolist() == ["new", "new"]
    assert latest["stage"].tolist() == ["extract", "load"]


def test_cohort_matrix_sorts_months_and_normalises_percentages() -> None:
    frame = pd.DataFrame(
        {
            "cohort_month": pd.to_datetime(["2025-02-01", "2025-01-01", "2025-01-01"]),
            "month_number": [0, 0, 1],
            "retention_rate": [100.0, 1.0, 50.0],
        }
    )

    matrix = cohort_matrix(frame)

    assert matrix.index.tolist() == ["01/2025", "02/2025"]
    assert matrix.loc["01/2025", 0] == pytest.approx(1.0)
    assert matrix.loc["01/2025", 1] == pytest.approx(0.5)


def test_portuguese_formatters_and_csv_are_locale_independent() -> None:
    assert format_brl(1234.5) == "R$ 1.234,50"
    assert format_number(1234.5, decimals=1) == "1.234,5"
    assert format_percent(0.125) == "12,5%"
    assert format_date("2025-03-04") == "04/03/2025"
    assert format_datetime("2025-03-04 15:30") == "04/03/2025 15:30"
    assert format_duration(3661) == "1 h 1 min 1 s"
    assert dataframe_to_csv(pd.DataFrame({"nome": ["Café"]})).startswith(b"\xef\xbb\xbf")


def test_formatters_return_dash_for_missing_values() -> None:
    assert format_brl(None) == "—"
    assert format_number(None) == "—"
    assert format_percent(None) == "—"
    assert format_date(None) == "—"
    assert format_datetime("invalid") == "—"
    assert format_duration(None) == "—"


def test_plotly_builders_share_titles_axes_and_currency_labels() -> None:
    temporal = pd.DataFrame(
        {"period": pd.to_datetime(["2025-01-01", "2025-02-01"]), "value": [10, 20]}
    )
    categories = pd.DataFrame({"name": ["A", "B"], "value": [2, 1]})

    line = line_figure(
        temporal,
        x="period",
        y="value",
        title="Receita",
        y_title="Valor",
        money=True,
    )
    bar = bar_figure(
        categories,
        x="value",
        y="name",
        title="Ranking",
        orientation="h",
        money=True,
    )
    donut = donut_figure(categories, names="name", values="value", title="Mix")
    styled = style_figure(go.Figure(), title="Vazio")
    empty = empty_figure("Sem série")

    assert line.layout.title.text == "Receita"
    assert line.layout.yaxis.tickprefix == "R$ "
    assert bar.layout.xaxis.tickprefix == "R$ "
    assert donut.layout.title.text == "Mix"
    assert styled.layout.title.text == "Vazio"
    assert empty.layout.annotations[0].text.startswith("Sem dados")
    assert brl_hover([1234.5]) == ["R$ 1.234,50"]


def test_dashboard_context_distinguishes_missing_and_loaded_empty_relations() -> None:
    empty = pd.DataFrame(columns=["order_id"])
    context = DashboardContext(
        frames={"vw_sales_overview": empty},
        available_relations=("vw_sales_overview",),
    )

    assert context.has_relation("vw_sales_overview")
    assert context.frame("vw_sales_overview").empty
    assert not context.has_relation("vw_monthly_revenue")
    assert context.frame("vw_monthly_revenue").empty


def test_quality_page_reconciles_real_shaped_observability_sources() -> None:
    """Regressão: a view nula não pode apagar run, regras nem quarentena."""

    run_id = "RUN_20260723T171808_2329FBCF"
    rule_count = 91
    run_at = pd.Timestamp("2026-07-23 14:18:48-03:00")
    fact_quality = pd.DataFrame(
        {
            "data_quality_key": range(1, rule_count + 1),
            "rule_id": [f"DQ_{index:03d}" for index in range(rule_count)],
            "rule_name": ["Regra auditável"] * rule_count,
            "table_name": [
                ("orders", "customers", "order_items", "payments", "reviews")[index % 5]
                for index in range(rule_count)
            ],
            "severity": ["warning"] * 65 + ["error"] * 26,
            "occurrence_count": [0] * 65 + [1] * 26,
            "affected_pct": [0.0] * rule_count,
            "status": ["passed"] * 65 + ["failed"] * 26,
            "run_at": [run_at] * rule_count,
            "run_id": [run_id] * rule_count,
        }
    )
    quarantine = pd.DataFrame(
        {
            "source_table": [
                table
                for table in (
                    "customers",
                    "order_items",
                    "orders",
                    "payments",
                    "reviews",
                )
                for _ in range(4)
            ],
            "reason": ["invalid"] * 20,
            "record_key": [f"K{index % 17:02d}" for index in range(20)],
        }
    )
    broken_view = pd.DataFrame(
        {
            "run_id": [run_id],
            "executed_at": [pd.NaT],
            "table_name": [None],
            "rule_name": [None],
            "issue_count": [26],
            "status": ["failed"],
        }
    )
    pipeline = pd.DataFrame(
        {
            "run_id": [run_id],
            "started_at": [pd.Timestamp("2026-07-23 14:18:08-03:00")],
            "rows_rejected": [20],
        }
    )
    context = DashboardContext(
        frames={
            "vw_data_quality_summary": broken_view,
            "fact_data_quality": fact_quality,
            "quarantine": quarantine,
            "vw_pipeline_history": pipeline,
        },
        available_relations=(
            "vw_data_quality_summary",
            "fact_data_quality",
            "quarantine",
            "vw_pipeline_history",
        ),
    )

    latest, latest_date, rejected, affected_tables = _quality_run_details(context)

    assert len(latest) == 91
    assert latest["run_id"].unique().tolist() == [run_id]
    assert latest_date == run_at
    assert total_metric(latest, "failed_records") == 26
    assert rejected == 20
    assert affected_tables == 5
    assert quarantine["record_key"].nunique() == 17


def test_pipeline_page_joins_summary_to_gold_stages_for_same_run() -> None:
    """Regressão: a linha-resumo com stage nulo não pode esvaziar os gráficos."""

    latest_run = "RUN_20260723T171808_2329FBCF"
    history = pd.DataFrame(
        {
            "run_id": ["RUN_OLD", latest_run],
            "started_at": pd.to_datetime(
                ["2026-07-22 10:00:00-03:00", "2026-07-23 14:18:08-03:00"]
            ),
            "status": ["success", "success"],
            "stage": [None, None],
            "rows_processed": [100, 55_431],
            "rows_rejected": [1, 20],
            "duration_seconds": [1.0, 54.6898],
        }
    )
    stage_names = [f"stage_{index:02d}" for index in range(12)]
    stages = pd.DataFrame(
        {
            "run_id": ["RUN_OLD"] + [latest_run] * 12,
            "stage_name": ["old_stage", *stage_names],
            "started_at": pd.date_range(
                "2026-07-23 14:18:09-03:00",
                periods=13,
                freq="s",
            ),
            "finished_at": pd.date_range(
                "2026-07-23 14:18:10-03:00",
                periods=13,
                freq="s",
            ),
            "duration_seconds": [0.5] + [float(index + 1) for index in range(12)],
            "status": ["success"] * 13,
            "rows_processed": [10] + [100 + index for index in range(12)],
        }
    )
    context = DashboardContext(
        frames={
            "vw_pipeline_history": history,
            "gold_pipeline_stages": stages,
        },
        available_relations=("vw_pipeline_history", "gold_pipeline_stages"),
    )

    latest_history, latest_stages = _pipeline_run_details(context)
    duration_chart = grouped_metric(
        latest_stages,
        "pipeline_stage",
        "duration_seconds",
    )
    volume_chart = grouped_metric(
        latest_stages,
        "pipeline_stage",
        "output_rows",
    )

    assert latest_history["run_id"].tolist() == [latest_run]
    assert latest_stages["run_id"].unique().tolist() == [latest_run]
    assert latest_stages["stage_name"].tolist() == stage_names
    assert len(duration_chart) == 12
    assert len(volume_chart) == 12


@pytest.mark.parametrize("page_name", tuple(PAGE_RENDERERS))
def test_each_dashboard_page_renderer_smoke(page_name: str) -> None:
    """Exercise page contracts without asserting Streamlit's private element tree."""

    PAGE_RENDERERS[page_name](_page_context())


def test_duckdb_dashboard_reader_is_read_only_and_allowlisted(tmp_path) -> None:
    database = tmp_path / "analytics.duckdb"
    connection = duckdb.connect(str(database))
    connection.execute("CREATE TABLE vw_sales_overview AS SELECT 10.0 AS net_revenue")
    connection.close()

    assert database_fingerprint(database)[1] > 0
    assert discover_relations(database) == ("vw_sales_overview",)
    assert read_relation(database, "vw_sales_overview", max_rows=1).iloc[0]["net_revenue"] == 10
    with pytest.raises(ValueError, match="positivo"):
        read_relation(database, "vw_sales_overview", max_rows=0)
    with pytest.raises(DashboardDataError, match="não permitida"):
        read_relation(database, "unsafe_relation")


def test_missing_database_has_actionable_message(tmp_path) -> None:
    with pytest.raises(DashboardDataError, match="run-all"):
        database_fingerprint(tmp_path / "missing.duckdb")


def test_global_filters_keep_state_region_and_subcategory_independent() -> None:
    frame = pd.DataFrame(
        {
            "state_code": ["SP", "SP", "RJ"],
            "region": ["Sudeste", "Sudeste", "Sudeste"],
            "subcategory_name": ["Áudio", "Vídeo", "Áudio"],
        }
    )
    result = apply_global_filters(
        frame,
        GlobalFilters(states=("SP",), regions=("Sudeste",), subcategories=("Áudio",)),
    )
    assert result.index.tolist() == [0]


def test_table_localization_hides_keys_and_translates_business_values() -> None:
    frame = pd.DataFrame(
        {
            "order_key": [99],
            "order_id": ["PED-1"],
            "payment_type": ["credit_card"],
            "status": ["success"],
        }
    )
    localized = localize_dataframe(frame)
    assert list(localized.columns) == ["Pedido", "Meio de pagamento", "Status"]
    assert localized.iloc[0].tolist() == ["PED-1", "Cartão de crédito", "Concluído"]

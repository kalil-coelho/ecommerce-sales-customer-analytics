"""Star-schema and business-analysis invariants."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ecommerce_analytics.analytics.customer import (
    build_abc,
    build_abc_tables,
    build_cohort_retention,
    build_customer_summary,
    build_operational_funnel,
    build_rfm,
)
from ecommerce_analytics.exceptions import NoDataError
from ecommerce_analytics.metrics.kpis import build_monthly_kpis, build_sales_snapshot
from ecommerce_analytics.modeling.star import add_audit_facts, build_star_model


def test_star_model_exposes_all_dimensions_and_facts(star_model) -> None:
    assert set(star_model.dimensions) == {
        "dim_customer",
        "dim_product",
        "dim_category",
        "dim_seller",
        "dim_date",
        "dim_geography",
        "dim_payment_type",
        "dim_order_status",
        "dim_channel",
    }
    assert set(star_model.facts) == {
        "fact_orders",
        "fact_order_items",
        "fact_payments",
        "fact_reviews",
        "fact_returns",
        "fact_pipeline_runs",
        "fact_data_quality",
    }
    assert set(star_model.tables) == set(star_model.dimensions) | set(star_model.facts)


@pytest.mark.parametrize(
    ("dimension", "surrogate_key", "business_key", "unknown_value"),
    [
        ("dim_customer", "customer_key", "customer_id", "UNKNOWN"),
        ("dim_product", "product_key", "product_id", "UNKNOWN"),
        ("dim_category", "category_key", "category_id", "UNKNOWN"),
        ("dim_seller", "seller_key", "seller_id", "UNKNOWN"),
        ("dim_geography", "geography_key", "state_code", "NA"),
        ("dim_payment_type", "payment_type_key", "payment_type", "unknown"),
        ("dim_order_status", "order_status_key", "order_status", "unknown"),
        ("dim_channel", "channel_key", "sales_channel", "unknown"),
    ],
)
def test_dimensions_reserve_surrogate_zero_for_unknown(
    star_model,
    dimension: str,
    surrogate_key: str,
    business_key: str,
    unknown_value: str,
) -> None:
    frame = star_model.dimensions[dimension]
    unknown = frame.loc[frame[surrogate_key].eq(0)]

    assert len(unknown) == 1
    assert unknown.iloc[0][business_key] == unknown_value
    assert frame[surrogate_key].is_unique


def test_date_dimension_is_contiguous_and_keyed(star_model) -> None:
    dates = star_model.dimensions["dim_date"]

    assert dates["full_date"].min() == pd.Timestamp("2025-01-05")
    assert dates["full_date"].max() == pd.Timestamp("2025-03-07")
    assert len(dates) == (pd.Timestamp("2025-03-07") - pd.Timestamp("2025-01-05")).days + 1
    assert dates["date_key"].iloc[0] == 20250105
    assert dates["date_key"].is_unique
    assert dates["full_date"].diff().dropna().dt.days.eq(1).all()


def test_category_unknown_member_preserves_boolean_dtype(silver_tables) -> None:
    silver_tables["categories"]["is_active"] = pd.Series([True, False], dtype=bool)

    categories = build_star_model(silver_tables).dimensions["dim_category"]

    assert pd.api.types.is_bool_dtype(categories["is_active"])
    assert not bool(categories.loc[categories["category_key"].eq(0), "is_active"].iloc[0])


def test_fact_grains_and_surrogate_keys_are_unique(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    items = star_model.facts["fact_order_items"]
    payments = star_model.facts["fact_payments"]
    reviews = star_model.facts["fact_reviews"]
    returns = star_model.facts["fact_returns"]

    assert len(orders) == 4
    assert orders["order_id"].is_unique
    assert orders["order_key"].is_unique
    assert not items.duplicated(["order_id", "order_item_id"]).any()
    assert items["order_item_key"].is_unique
    assert payments["payment_id"].is_unique
    assert reviews["review_id"].is_unique
    assert returns["return_id"].is_unique


def test_order_item_revenue_cost_and_margin_reconcile(star_model) -> None:
    item = (
        star_model.facts["fact_order_items"]
        .set_index(["order_id", "order_item_id"])
        .loc[("O1", "1")]
    )

    assert item["item_gross_value"] == pytest.approx(100)
    assert item["item_discount_value"] == pytest.approx(5)
    assert item["item_coupon_discount"] == pytest.approx(5)
    assert item["item_net_value"] == pytest.approx(90)
    assert item["item_cost_value"] == pytest.approx(40)
    assert item["item_margin_value"] == pytest.approx(50)


def test_order_revenue_margin_and_freight_reconcile(star_model) -> None:
    order = star_model.facts["fact_orders"].set_index("order_id").loc["O1"]

    assert order["gross_revenue"] == pytest.approx(100)
    assert order["coupon_discount"] == pytest.approx(5)
    assert order["net_revenue"] == pytest.approx(90)
    assert order["cost_value"] == pytest.approx(40)
    assert order["margin_value"] == pytest.approx(50)
    assert order["margin_pct"] == pytest.approx(50 / 90)
    assert order["order_total_value"] == pytest.approx(100)


def test_item_revenue_reconciles_to_order_revenue_after_coupon_allocation(
    star_model,
) -> None:
    orders = star_model.facts["fact_orders"]
    items = star_model.facts["fact_order_items"]

    assert items["item_net_value"].sum() == pytest.approx(orders["net_revenue"].sum())
    assert items["item_coupon_discount"].sum() == pytest.approx(
        orders.loc[~orders["is_canceled"], "coupon_discount"].sum()
    )


def test_returns_reconcile_recognized_revenue_and_refunds(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    items = star_model.facts["fact_order_items"]
    returns = star_model.facts["fact_returns"]
    returned_order = orders.set_index("order_id").loc["O2"]

    assert returns["recognized_refund_amount"].sum() == pytest.approx(50)
    assert items["refund_amount"].sum() == pytest.approx(50)
    assert orders["refund_amount"].sum() == pytest.approx(50)
    assert items["recognized_revenue"].sum() == pytest.approx(orders["recognized_revenue"].sum())
    assert returned_order["recognized_revenue"] == pytest.approx(
        returned_order["net_revenue"] - returned_order["refund_amount"]
    )
    assert bool(returned_order["has_return"])


def test_canceled_order_has_neutralized_commercial_measures(star_model) -> None:
    order = star_model.facts["fact_orders"].set_index("order_id").loc["O3"]
    item = star_model.facts["fact_order_items"].set_index("order_id").loc["O3"]

    assert bool(order["is_canceled"])
    assert (
        order[
            [
                "gross_revenue",
                "net_revenue",
                "cost_value",
                "margin_value",
                "order_total_value",
            ]
        ]
        .eq(0)
        .all()
    )
    assert pd.isna(order["margin_pct"])
    assert (
        item[
            [
                "item_gross_value",
                "item_net_value",
                "item_cost_value",
                "item_margin_value",
            ]
        ]
        .eq(0)
        .all()
    )


def test_delivery_delay_and_on_time_flags(star_model) -> None:
    orders = star_model.facts["fact_orders"].set_index("order_id")

    assert orders.loc["O2", "delivery_days"] == pytest.approx(5)
    assert orders.loc["O2", "delay_days"] == pytest.approx(2)
    assert bool(orders.loc["O2", "is_late"])
    assert not bool(orders.loc["O2", "is_on_time"])
    assert orders.loc["O1", "delay_days"] == 0
    assert bool(orders.loc["O1", "is_on_time"])


def test_customer_order_sequence_is_deterministic(star_model) -> None:
    orders = star_model.facts["fact_orders"].set_index("order_id")

    assert orders.loc["O1", "order_sequence"] == 1
    assert orders.loc["O1", "customer_order_type"] == "new"
    assert orders.loc["O2", "order_sequence"] == 2
    assert orders.loc["O2", "customer_order_type"] == "recurring"


def test_fact_foreign_keys_link_to_dimensions(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    items = star_model.facts["fact_order_items"]

    assert set(orders["customer_key"]) <= set(star_model.dimensions["dim_customer"]["customer_key"])
    assert set(orders["geography_key"]) <= set(
        star_model.dimensions["dim_geography"]["geography_key"]
    )
    assert set(items["product_key"]) <= set(star_model.dimensions["dim_product"]["product_key"])
    assert set(items["seller_key"]) <= set(star_model.dimensions["dim_seller"]["seller_key"])


def test_unmapped_fact_business_key_uses_unknown_member(
    silver_tables: dict[str, pd.DataFrame],
) -> None:
    silver_tables["order_items"].loc[0, "product_id"] = "NOT_IN_DIMENSION"

    model = build_star_model(silver_tables)
    item = model.facts["fact_order_items"].set_index("order_id").loc["O1"]

    assert item["product_key"] == 0


def test_build_star_model_requires_at_least_one_valid_date(
    silver_tables: dict[str, pd.DataFrame],
) -> None:
    for column in (
        "purchase_timestamp",
        "approved_at",
        "shipped_at",
        "delivered_at",
        "estimated_delivery_date",
    ):
        silver_tables["orders"][column] = pd.NaT
    silver_tables["returns"]["return_date"] = pd.NaT

    with pytest.raises(NoDataError, match="dim_date"):
        build_star_model(silver_tables)


def test_add_audit_facts_assigns_keys_and_current_run(star_model) -> None:
    runs = pd.DataFrame([{"run_id": "RUN_1", "status": "success"}])
    quality = pd.DataFrame([{"rule_id": "DQ_1", "severity": "warning", "status": "passed"}])

    model = add_audit_facts(star_model, runs, quality)

    assert model.facts["fact_pipeline_runs"]["pipeline_run_key"].tolist() == [1]
    assert model.facts["fact_data_quality"]["data_quality_key"].tolist() == [1]
    assert model.facts["fact_data_quality"]["run_id"].tolist() == ["RUN_1"]


def test_rfm_excludes_canceled_orders_and_uses_reference_date(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    customers = star_model.dimensions["dim_customer"]

    rfm = build_rfm(
        orders,
        customers,
        reference_date=pd.Timestamp("2025-04-01"),
    ).set_index("customer_id")

    assert rfm.loc["C1", "frequency"] == 2
    assert rfm.loc["C1", "monetary_value"] == pytest.approx(240)
    assert rfm.loc["C2", "frequency"] == 1
    assert rfm.loc["C2", "monetary_value"] == pytest.approx(30)
    # Recency uses whole elapsed days; the last purchase happened at 14:00.
    assert rfm.loc["C2", "recency_days"] == 28
    assert rfm["reference_date"].eq(pd.Timestamp("2025-04-01")).all()


def test_rfm_scores_are_bounded_and_recent_customer_scores_higher(star_model) -> None:
    rfm = build_rfm(
        star_model.facts["fact_orders"],
        star_model.dimensions["dim_customer"],
        reference_date=pd.Timestamp("2025-04-01"),
    ).set_index("customer_id")

    for column in ("r_score", "f_score", "m_score"):
        assert rfm[column].between(1, 5).all()
    assert rfm.loc["C2", "r_score"] > rfm.loc["C1", "r_score"]
    assert rfm["rfm_score"].str.fullmatch(r"\d{3}").all()
    assert rfm["rfm_segment"].notna().all()


def test_rfm_returns_empty_for_only_canceled_orders(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    only_canceled = orders.loc[orders["is_canceled"]]

    result = build_rfm(only_canceled, star_model.dimensions["dim_customer"])

    assert result.empty


def test_customer_summary_calculates_repeat_and_purchase_interval(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    rfm = build_rfm(orders, star_model.dimensions["dim_customer"])

    summary = build_customer_summary(orders, rfm).set_index("customer_id")

    assert summary.loc["C1", "orders"] == 2
    assert bool(summary.loc["C1", "is_repeat_customer"])
    assert summary.loc["C1", "historical_revenue"] == pytest.approx(240)
    assert summary.loc["C1", "historical_margin"] == pytest.approx(200)
    assert summary.loc["C1", "average_days_between_purchases"] == pytest.approx(35)
    assert not bool(summary.loc["C2", "is_repeat_customer"])


def test_cohort_retention_excludes_canceled_acquisition(star_model) -> None:
    cohorts = build_cohort_retention(star_model.facts["fact_orders"])

    assert set(cohorts["cohort_month"]) == {
        pd.Timestamp("2025-01-01"),
        pd.Timestamp("2025-03-01"),
    }
    january = cohorts.loc[cohorts["cohort_month"].eq(pd.Timestamp("2025-01-01"))]
    assert january["cohort_index"].tolist() == [0, 1, 2]
    assert january["retention_rate"].tolist() == [1.0, 1.0, 0.0]
    assert january["cumulative_returned_customers"].tolist() == [0, 1, 1]


def test_cohort_marks_latest_observation_as_incomplete(star_model) -> None:
    cohorts = build_cohort_retention(star_model.facts["fact_orders"])
    latest = cohorts.loc[
        cohorts["cohort_month"].eq(pd.Timestamp("2025-03-01")) & cohorts["cohort_index"].eq(0)
    ].iloc[0]

    assert bool(latest["is_incomplete_month"])


def test_build_abc_assigns_boundary_classes_from_previous_share() -> None:
    frame = pd.DataFrame({"entity": ["top", "middle", "tail"], "sales": [80.0, 15.0, 5.0]})

    result = build_abc(
        frame,
        entity_columns=["entity"],
        revenue_column="sales",
    )

    assert result["entity"].tolist() == ["top", "middle", "tail"]
    assert result["abc_class"].tolist() == ["A", "B", "C"]
    assert result["revenue_share"].sum() == pytest.approx(1)
    assert result["cumulative_revenue_share"].iloc[-1] == pytest.approx(1)


def test_build_abc_handles_zero_total_without_division_error() -> None:
    frame = pd.DataFrame({"entity": ["a", "b"], "sales": [0.0, 0.0]})

    result = build_abc(
        frame,
        entity_columns=["entity"],
        revenue_column="sales",
    )

    assert result["revenue_share"].eq(0).all()
    assert result["cumulative_revenue_share"].eq(0).all()


def test_abc_tables_cover_products_categories_and_customers(star_model) -> None:
    tables = build_abc_tables(
        star_model.facts["fact_orders"],
        star_model.facts["fact_order_items"],
        star_model.dimensions,
    )

    assert set(tables) == {
        "gold_abc_products",
        "gold_abc_categories",
        "gold_abc_customers",
    }
    for frame in tables.values():
        assert frame["revenue_share"].sum() == pytest.approx(1)
        assert set(frame["abc_class"]) <= {"A", "B", "C"}


def test_operational_funnel_is_monotonic_within_each_slice(star_model) -> None:
    funnel = build_operational_funnel(
        star_model.facts["fact_orders"],
        star_model.facts["fact_order_items"],
        star_model.facts["fact_payments"],
        star_model.facts["fact_reviews"],
        star_model.dimensions,
    )

    groups = ["year_month", "category_key", "geography_key"]
    assert set(funnel["stage_order"]) == {1, 2, 3, 4, 5}
    assert funnel.groupby(groups).size().eq(5).all()
    for _, group in funnel.groupby(groups):
        counts = group.sort_values("stage_order")["stage_count"]
        assert counts.diff().dropna().le(0).all()
    assert funnel.loc[funnel["stage_order"].eq(1), "step_conversion_rate"].eq(1).all()
    assert funnel["stage_loss_count"].ge(0).all()
    totals = funnel.groupby(["stage_order", "stage_name"])["stage_count"].sum()
    assert totals.loc[(2, "Pagamento aprovado")] <= totals.loc[(1, "Pedido criado")]
    assert totals.loc[(3, "Enviado")] <= totals.loc[(2, "Pagamento aprovado")]
    assert totals.loc[(4, "Entregue")] <= totals.loc[(3, "Enviado")]
    assert totals.loc[(5, "Avaliado")] <= totals.loc[(4, "Entregue")]
    expected_reviewed = (
        star_model.facts["fact_reviews"]
        .loc[star_model.facts["fact_reviews"]["review_score"].notna(), "order_id"]
        .nunique()
    )
    assert totals.loc[(5, "Avaliado")] == expected_reviewed


def test_monthly_kpis_reconcile_revenue_cancellation_and_growth(star_model) -> None:
    monthly = build_monthly_kpis(
        star_model.facts["fact_orders"],
        star_model.facts["fact_reviews"],
    ).set_index("year_month")

    assert monthly.index.tolist() == ["2025-01", "2025-02", "2025-03"]
    assert monthly.loc["2025-01", "net_revenue"] == pytest.approx(90)
    assert monthly.loc["2025-02", "net_revenue"] == pytest.approx(200)
    assert monthly.loc["2025-03", "net_revenue"] == pytest.approx(30)
    assert monthly.loc["2025-02", "orders"] == 1
    assert monthly.loc["2025-02", "total_created_orders"] == 2
    assert monthly.loc["2025-02", "cancellation_rate"] == pytest.approx(0.5)
    assert monthly.loc["2025-02", "monthly_growth"] == pytest.approx(200 / 90 - 1)
    assert monthly.loc["2025-03", "cumulative_revenue"] == pytest.approx(320)


def test_monthly_kpis_include_margin_delivery_and_review_metrics(star_model) -> None:
    monthly = build_monthly_kpis(
        star_model.facts["fact_orders"],
        star_model.facts["fact_reviews"],
    ).set_index("year_month")

    assert monthly.loc["2025-01", "margin_pct"] == pytest.approx(50 / 90)
    assert monthly.loc["2025-01", "on_time_rate"] == pytest.approx(1)
    assert monthly.loc["2025-02", "late_rate"] == pytest.approx(1)
    assert monthly.loc["2025-01", "average_review"] == pytest.approx(5)
    assert monthly.loc["2025-02", "negative_review_rate"] == pytest.approx(1)


def test_sales_snapshot_reconciles_portfolio_level_metrics(star_model) -> None:
    orders = star_model.facts["fact_orders"]
    reviews = star_model.facts["fact_reviews"]
    rfm = build_rfm(orders, star_model.dimensions["dim_customer"])
    customers = build_customer_summary(orders, rfm)

    snapshot = build_sales_snapshot(orders, reviews, customers).iloc[0]

    assert snapshot["gross_revenue"] == pytest.approx(330)
    assert snapshot["net_revenue"] == pytest.approx(320)
    assert snapshot["cost_value"] == pytest.approx(150)
    assert snapshot["margin_value"] == pytest.approx(170)
    assert snapshot["orders"] == 3
    assert snapshot["items"] == 4
    assert snapshot["unique_customers"] == 2
    assert snapshot["repeat_customers"] == 1
    assert snapshot["repeat_rate"] == pytest.approx(0.5)
    assert snapshot["cancellation_rate"] == pytest.approx(0.25)
    assert snapshot["average_review"] == pytest.approx(11 / 3)


def test_monthly_metrics_do_not_emit_infinite_values(star_model) -> None:
    monthly = build_monthly_kpis(
        star_model.facts["fact_orders"],
        star_model.facts["fact_reviews"],
    )
    numeric = monthly.select_dtypes(include="number")

    assert not np.isinf(numeric.to_numpy(dtype=float)).any()

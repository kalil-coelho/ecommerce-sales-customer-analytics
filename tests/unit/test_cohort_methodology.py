"""Provas metodológicas de coortes, retenção e receita."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from ecommerce_analytics.analytics.customer import build_cohort_retention
from ecommerce_analytics.dashboard.cohorts import latest_complete_weighted_retention
from ecommerce_analytics.dashboard.filtering import apply_global_filters
from ecommerce_analytics.dashboard.metrics import cohort_matrix
from ecommerce_analytics.dashboard.models import GlobalFilters


def _orders(*rows: tuple[str, str, str, float, bool]) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=[
            "order_id",
            "customer_key",
            "purchase_timestamp",
            "recognized_revenue",
            "is_canceled",
        ],
    ).assign(
        purchase_timestamp=lambda frame: pd.to_datetime(
            frame["purchase_timestamp"], format="mixed"
        ),
    )


def test_customer_has_one_historical_cohort_and_canceled_order_does_not_acquire() -> None:
    orders = _orders(
        ("O1", "C1", "2024-12-15", 10.0, False),
        ("O2", "C1", "2025-01-10", 20.0, False),
        ("O3", "C2", "2024-12-20", 30.0, True),
        ("O4", "C2", "2025-01-31", 40.0, False),
    )

    result = build_cohort_retention(orders)

    assert result["cohort_month"].drop_duplicates().tolist() == [
        pd.Timestamp("2024-12-01"),
        pd.Timestamp("2025-01-01"),
    ]
    assert result.groupby("cohort_month")["cohort_size"].first().to_dict() == {
        pd.Timestamp("2024-12-01"): 1,
        pd.Timestamp("2025-01-01"): 1,
    }
    assert result.loc[result["cohort_month"].eq("2024-12-01"), "cohort_index"].tolist() == [0, 1]


def test_m0_distinct_customers_and_multiple_orders_count_once() -> None:
    orders = _orders(
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O2", "C1", "2025-01-20", 20.0, False),
        ("O3", "C2", "2025-01-31", 30.0, False),
    )

    m0 = build_cohort_retention(orders).iloc[0]

    assert m0["cohort_size"] == 2
    assert m0["active_customers"] == 2
    assert m0["cohort_orders"] == 3
    assert m0["retention_rate"] == 1


def test_observed_month_without_return_is_zero_but_future_month_is_absent() -> None:
    orders = _orders(
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O2", "C2", "2025-02-01", 20.0, False),
        ("O3", "C3", "2025-03-31", 30.0, False),
    )

    result = build_cohort_retention(orders)
    january = result.loc[result["cohort_month"].eq("2025-01-01")]
    march = result.loc[result["cohort_month"].eq("2025-03-01")]

    assert january["cohort_index"].tolist() == [0, 1, 2]
    assert january["active_customers"].tolist() == [1, 0, 0]
    assert january["retention_rate"].tolist() == [1.0, 0.0, 0.0]
    assert march["cohort_index"].tolist() == [0]
    assert cohort_matrix(result.assign(is_complete_month=True)).loc["03/2025"].isna().sum() == 2


def test_incomplete_latest_calendar_month_is_flagged_not_zeroed() -> None:
    orders = _orders(
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O2", "C1", "2025-03-10", 20.0, False),
        ("O3", "C2", "2025-03-15", 30.0, False),
    )

    result = build_cohort_retention(orders)
    activity_month = pd.to_datetime(
        {
            "year": result["cohort_month"].dt.year
            + (result["cohort_month"].dt.month - 1 + result["cohort_index"]) // 12,
            "month": (result["cohort_month"].dt.month - 1 + result["cohort_index"]) % 12 + 1,
            "day": 1,
        }
    )
    march = result.loc[activity_month.eq(pd.Timestamp("2025-03-01"))]

    assert march["is_incomplete_month"].all()
    assert not result.loc[~result.index.isin(march.index), "is_incomplete_month"].any()


def test_month_end_marks_latest_month_complete() -> None:
    orders = _orders(
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O2", "C2", "2025-03-31 23:00", 30.0, False),
    )

    assert not build_cohort_retention(orders)["is_incomplete_month"].any()


def test_revenue_and_orders_are_not_multiplied_by_duplicate_order_rows() -> None:
    orders = _orders(
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O1", "C1", "2025-01-01", 10.0, False),
        ("O2", "C1", "2025-02-28", 20.0, False),
    )

    result = build_cohort_retention(orders)

    assert result["cohort_revenue"].sum() == 30
    assert result["cohort_orders"].sum() == 2
    assert (result["active_customers"] <= result["cohort_size"]).all()
    assert result["retention_rate"].between(0, 1).all()


def test_latest_retention_is_weighted_from_shared_month_and_excludes_m0() -> None:
    frame = pd.DataFrame(
        {
            "cohort_month": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-03-01"]),
            "activity_month": pd.to_datetime(["2025-03-01"] * 3),
            "month_number": [2, 1, 0],
            "active_customers": [10, 5, 100],
            "cohort_size": [100, 50, 100],
            "is_complete_month": [True, True, True],
        }
    )

    result = latest_complete_weighted_retention(frame)

    assert result.activity_month == pd.Timestamp("2025-03-01")
    assert result.active_customers == 15
    assert result.eligible_customers == 150
    assert result.rate == pytest.approx(0.10)
    assert result.cohort_count == 2
    assert (result.minimum_age, result.maximum_age) == (1, 2)


def test_latest_retention_handles_empty_and_only_m0() -> None:
    empty = latest_complete_weighted_retention(pd.DataFrame())
    only_m0 = latest_complete_weighted_retention(
        pd.DataFrame(
            {
                "cohort_month": pd.to_datetime(["2025-01-01"]),
                "activity_month": pd.to_datetime(["2025-01-01"]),
                "month_number": [0],
                "active_customers": [1],
                "cohort_size": [1],
                "is_complete_month": [True],
            }
        )
    )

    assert empty.rate is None
    assert only_m0.rate is None


def test_period_filter_uses_activity_month_without_recalculating_cohort() -> None:
    frame = pd.DataFrame(
        {
            "cohort_month": pd.to_datetime(["2025-01-01", "2025-01-01"]),
            "activity_month": pd.to_datetime(["2025-01-01", "2025-05-01"]),
            "month_number": [0, 4],
            "active_customers": [1, 1],
            "cohort_size": [1, 1],
            "retention_rate": [1.0, 1.0],
        }
    )
    filters = GlobalFilters(start_date=date(2025, 5, 15), end_date=date(2025, 5, 20))

    filtered = apply_global_filters(frame, filters)

    assert filtered["activity_month"].tolist() == [pd.Timestamp("2025-05-01")]
    assert filtered["cohort_month"].tolist() == [pd.Timestamp("2025-01-01")]
    assert filtered["month_number"].tolist() == [4]

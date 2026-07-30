"""Regressões transversais do contrato de filtros do dashboard."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.filtering import (
    apply_global_filters,
    filter_frames,
    previous_period_filters,
    unapplied_filters_by_relation,
)
from ecommerce_analytics.dashboard.formatting import dataframe_to_csv
from ecommerce_analytics.dashboard.models import GlobalFilters


@pytest.fixture
def orders() -> pd.DataFrame:
    """Fonte canônica no grão de um pedido."""

    return pd.DataFrame(
        {
            "order_id": ["o1", "o2", "o3", "o4"],
            "purchase_date": pd.to_datetime(
                ["2025-04-10", "2025-05-10", "2025-05-11", "2025-05-12"]
            ),
            "state_code": ["SP", "RS", "RS", "BA"],
            "region": ["Sudeste", "Sul", "Sul", "Nordeste"],
            "category_name": ["Casa", "Eletrônicos", "Casa", "Eletrônicos"],
            "subcategory_name": ["Cozinha", "Áudio", "Cozinha", "Áudio"],
            "seller_id": ["s1", "s2", "s1", "s2"],
            "order_status": ["delivered", "delivered", "shipped", "canceled"],
            "rfm_segment": ["Campeões", "Leais", "Leais", "Em risco"],
            "payment_type": ["credit_card", "pix", "pix", "boleto"],
            "sales_channel": ["web", "app", "app", "marketplace"],
            "recognized_revenue": [100.0, 200.0, 150.0, 0.0],
            "customer_id": ["c1", "c2", "c3", "c4"],
        }
    )


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        (GlobalFilters(start_date=date(2025, 5, 1), end_date=date(2025, 5, 31)), 3),
        (GlobalFilters(regions=("Sul",)), 2),
        (GlobalFilters(states=("RS",)), 2),
        (GlobalFilters(categories=("Casa",)), 2),
        (GlobalFilters(sellers=("s2",)), 2),
        (GlobalFilters(sales_channels=("app",)), 2),
        (GlobalFilters(payment_types=("pix",)), 2),
        (GlobalFilters(statuses=("delivered",)), 2),
        (GlobalFilters(rfm_segments=("Leais",)), 2),
    ],
)
def test_each_applicable_filter_changes_count_and_revenue(
    orders: pd.DataFrame,
    filters: GlobalFilters,
    expected: int,
) -> None:
    filtered = apply_global_filters(orders, filters)

    assert filtered["order_id"].nunique() == expected
    assert filtered["recognized_revenue"].sum() == pytest.approx(
        orders.loc[orders["order_id"].isin(filtered["order_id"]), "recognized_revenue"].sum()
    )
    assert filtered.attrs["unapplied_filters"] == ()


@pytest.mark.parametrize(
    ("filters", "expected_ids"),
    [
        (
            GlobalFilters(
                start_date=date(2025, 5, 1),
                end_date=date(2025, 5, 31),
                regions=("Sul",),
            ),
            {"o2", "o3"},
        ),
        (GlobalFilters(regions=("Sul",), categories=("Casa",)), {"o3"}),
        (
            GlobalFilters(categories=("Eletrônicos",), sellers=("s2",)),
            {"o2", "o4"},
        ),
        (
            GlobalFilters(
                sales_channels=("app",),
                payment_types=("pix",),
                statuses=("delivered",),
            ),
            {"o2"},
        ),
        (
            GlobalFilters(
                start_date=date(2025, 5, 1),
                end_date=date(2025, 5, 31),
                regions=("Sul",),
                categories=("Eletrônicos",),
                sales_channels=("app",),
            ),
            {"o2"},
        ),
        (GlobalFilters(regions=("Norte",), categories=("Casa",)), set()),
    ],
)
def test_combined_filters_reconcile_order_grain(
    orders: pd.DataFrame,
    filters: GlobalFilters,
    expected_ids: set[str],
) -> None:
    filtered = apply_global_filters(orders, filters)

    assert set(filtered["order_id"]) == expected_ids
    assert filtered["order_id"].is_unique


def test_unsupported_filter_is_never_silently_ignored() -> None:
    aggregate = pd.DataFrame({"month_start": pd.to_datetime(["2025-05-01"]), "orders": [10]})

    filtered = filter_frames(
        {"vw_monthly_revenue": aggregate},
        GlobalFilters(regions=("Sul",), sellers=("s1",), payment_types=("pix",)),
    )

    assert unapplied_filters_by_relation(filtered, ("vw_monthly_revenue",)) == {
        "vw_monthly_revenue": ("region", "payment_type", "seller")
    }


def test_technical_sources_explicitly_reject_commercial_filters() -> None:
    occurrences = pd.DataFrame({"occurrence_id": ["x1"], "run_id": ["run-1"]})
    filters = GlobalFilters(regions=("Sul",), statuses=("delivered",))

    filtered = filter_frames({"vw_data_quality_occurrences": occurrences}, filters)

    assert filtered["vw_data_quality_occurrences"]["occurrence_id"].is_unique
    assert filtered["vw_data_quality_occurrences"].attrs["unapplied_filters"] == (
        "region",
        "status",
    )


def test_zero_result_does_not_reuse_previous_values(orders: pd.DataFrame) -> None:
    populated = apply_global_filters(orders, GlobalFilters(regions=("Sul",)))
    empty = apply_global_filters(orders, GlobalFilters(regions=("Norte",)))

    assert len(populated) == 2
    assert empty.empty
    assert empty["recognized_revenue"].sum() == 0


def test_filtered_download_matches_the_visible_table(orders: pd.DataFrame) -> None:
    visible = apply_global_filters(
        orders,
        GlobalFilters(sales_channels=("app",), payment_types=("pix",)),
    )

    downloaded = pd.read_csv(BytesIO(dataframe_to_csv(visible)), sep=";")

    assert downloaded["order_id"].tolist() == visible["order_id"].tolist()
    assert set(downloaded["sales_channel"]) == {"app"}
    assert set(downloaded["payment_type"]) == {"pix"}


def test_review_grain_survives_combined_filters() -> None:
    reviews = pd.DataFrame(
        {
            "review_id": ["r1", "r2"],
            "purchase_date": pd.to_datetime(["2025-05-01", "2025-05-02"]),
            "category_name": ["Casa", "Eletrônicos"],
            "seller_id": ["s1", "s2"],
            "payment_type": ["pix", "boleto"],
            "sales_channel": ["app", "web"],
            "order_status": ["delivered", "delivered"],
            "rfm_segment": ["Leais", "Campeões"],
        }
    )

    filtered = apply_global_filters(
        reviews,
        GlobalFilters(categories=("Casa",), sellers=("s1",), payment_types=("pix",)),
    )

    assert filtered["review_id"].tolist() == ["r1"]
    assert filtered["review_id"].is_unique


def test_unknown_category_is_a_value_not_the_all_categories_sentinel() -> None:
    frame = pd.DataFrame(
        {
            "category_key": [0, 1],
            "category_name": ["Sem categoria", "Casa"],
            "order_id": ["o0", "o1"],
        }
    )

    filtered = apply_global_filters(frame, GlobalFilters(categories=("Sem categoria",)))

    assert filtered["category_key"].tolist() == [0]


def test_previous_month_preserves_every_non_temporal_filter() -> None:
    current = GlobalFilters(
        start_date=date(2025, 5, 1),
        end_date=date(2025, 5, 31),
        regions=("Sul",),
        categories=("Eletrônicos",),
        sellers=("s2",),
        statuses=("delivered",),
        payment_types=("pix",),
        sales_channels=("app",),
    )

    previous = previous_period_filters(current)

    assert (previous.start_date, previous.end_date) == (
        date(2025, 4, 1),
        date(2025, 4, 30),
    )
    assert previous.regions == current.regions
    assert previous.categories == current.categories
    assert previous.sellers == current.sellers
    assert previous.statuses == current.statuses
    assert previous.payment_types == current.payment_types
    assert previous.sales_channels == current.sales_channels


def test_previous_equivalent_window_is_immediately_before_current() -> None:
    current = GlobalFilters(
        start_date=date(2025, 5, 10),
        end_date=date(2025, 5, 19),
        rfm_segments=("Leais",),
    )

    previous = previous_period_filters(current)

    assert (previous.start_date, previous.end_date) == (
        date(2025, 4, 30),
        date(2025, 5, 9),
    )
    assert previous.rfm_segments == ("Leais",)

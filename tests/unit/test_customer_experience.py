"""Contrato de grão e reconciliação da experiência do cliente."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.experience import (
    build_experience_analysis,
    grouped_review_metrics,
    late_score_delta,
    review_metrics,
    valid_review_rows,
)
from ecommerce_analytics.dashboard.filtering import apply_global_filters
from ecommerce_analytics.dashboard.models import GlobalFilters


@pytest.fixture
def reviews() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "review_id": ["R1", "R2", "R3", "R4"],
            "review_score": [5.0, 4.0, 2.0, 3.0],
            "is_late": [False, False, True, True],
            "category_name": ["Casa", "Casa", "Moda", "Moda"],
            "purchase_date": pd.to_datetime(
                ["2025-01-01", "2025-01-02", "2025-02-01", "2025-02-02"]
            ),
            "state_code": ["SP", "SP", "RJ", "RJ"],
            "region": ["Sudeste"] * 4,
            "sales_channel": ["web", "app", "web", "app"],
            "order_status": ["delivered"] * 4,
            "payment_type": ["credit_card"] * 4,
            "seller_id": ["S1", "S1", "S2", "S2"],
            "rfm_segment": ["Campeões", "Campeões", "Em risco", "Em risco"],
        }
    )


def test_general_calculation_has_one_row_per_review(reviews: pd.DataFrame) -> None:
    duplicated = pd.concat([reviews, reviews.iloc[[0]]], ignore_index=True)
    valid = valid_review_rows(duplicated)
    metrics = review_metrics(duplicated)
    assert valid["review_id"].is_unique
    assert metrics.review_count == 4
    assert metrics.score_sum == 14
    assert metrics.average_score == pytest.approx(3.5)


def test_delivery_groups_reconcile_to_general(reviews: pd.DataFrame) -> None:
    groups = grouped_review_metrics(reviews, "is_late")
    overall = review_metrics(reviews)
    assert groups["reviews"].sum() == overall.review_count
    assert groups["score_sum"].sum() == overall.score_sum
    assert (
        (groups["average_score"] * groups["reviews"]).sum() / groups["reviews"].sum()
    ) == pytest.approx(overall.average_score)


def test_category_groups_reconcile_to_general(reviews: pd.DataFrame) -> None:
    groups = grouped_review_metrics(reviews, "category")
    overall = review_metrics(reviews)
    assert groups["reviews"].sum() == overall.review_count
    assert groups["score_sum"].sum() == overall.score_sum
    assert groups["reviews"].sum() <= reviews["review_id"].nunique()


def test_late_delta_uses_same_overall_universe(reviews: pd.DataFrame) -> None:
    assert late_score_delta(reviews) == pytest.approx(2.5 - 3.5)


def test_negative_rate_uses_all_valid_scores_as_denominator(
    reviews: pd.DataFrame,
) -> None:
    metrics = review_metrics(reviews)
    assert metrics.negative_count == 1
    assert metrics.negative_rate == pytest.approx(1 / 4)


def test_global_filters_apply_before_all_central_calculations(
    reviews: pd.DataFrame,
) -> None:
    filtered = apply_global_filters(
        reviews,
        GlobalFilters(
            states=("SP",),
            regions=("Sudeste",),
            categories=("Casa",),
            statuses=("delivered",),
            payment_types=("credit_card",),
            sales_channels=("web",),
            rfm_segments=("Campeões",),
        ),
    )
    assert filtered["review_id"].tolist() == ["R1"]
    assert review_metrics(filtered).average_score == 5
    assert grouped_review_metrics(filtered, "category").iloc[0]["average_score"] == 5


def test_cards_and_charts_share_one_central_analysis(reviews: pd.DataFrame) -> None:
    analysis = build_experience_analysis(reviews)
    assert analysis.overall.review_count == analysis.by_delivery["reviews"].sum()
    assert analysis.overall.review_count == analysis.by_category["reviews"].sum()
    assert analysis.late.average_score == pytest.approx(
        analysis.by_delivery.set_index("dimension").loc["Com atraso", "average_score"]
    )
    assert analysis.late_delta == pytest.approx(
        analysis.late.average_score - analysis.overall.average_score
    )

"""Contratos executáveis de nomenclatura, universo e denominadores."""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.dashboard.experience import review_metrics
from ecommerce_analytics.dashboard.finance import financial_metrics
from ecommerce_analytics.dashboard.metrics import (
    boolean_rate,
    count_distinct,
    count_orders,
    safe_divide,
)
from ecommerce_analytics.dashboard.pages import _cancel_rate, _valid_order_rows
from ecommerce_analytics.dashboard.quality import quality_metrics
from ecommerce_analytics.dashboard.terminology import METRIC_CONTRACTS, metric_title


def test_valid_orders_exclude_canceled_orders() -> None:
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O2", "O3"],
            "is_canceled": [False, True, True, False],
        }
    )

    assert count_orders(_valid_order_rows(orders)) == 2
    assert metric_title("valid_orders") == "Pedidos comerciais válidos"


def test_distinct_products_are_not_units_or_item_rows() -> None:
    items = pd.DataFrame(
        {
            "product_id": ["P1", "P1", "P2"],
            "quantity": [2, 3, 4],
        }
    )

    assert count_distinct(items, "product") == 2
    assert items["quantity"].sum() == 9
    assert metric_title("distinct_products_sold") == "Produtos distintos vendidos"


def test_valid_and_negative_reviews_share_the_valid_review_denominator() -> None:
    reviews = pd.DataFrame(
        {
            "review_id": ["R1", "R1", "R2", "R3", "R4"],
            "review_score": [1, 1, 2, 5, None],
        }
    )

    result = review_metrics(reviews)

    assert result.review_count == 3
    assert result.score_sum == 8
    assert result.average_score == pytest.approx(8 / 3)
    assert result.negative_count == 2
    assert result.negative_rate == pytest.approx(2 / 3)


def test_operational_rates_use_the_documented_denominators() -> None:
    created_orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3", "O4"],
            "is_canceled": [False, True, False, False],
        }
    )
    delivered_orders = pd.DataFrame(
        {
            "order_id": ["O1", "O3", "O4"],
            "is_late": [False, True, False],
        }
    )
    completed_returns = pd.DataFrame({"order_id": ["O3", "O3"]})

    assert _cancel_rate(created_orders) == pytest.approx(1 / 4)
    assert boolean_rate(delivered_orders, "is_late") == pytest.approx(1 / 3)
    assert 1 - boolean_rate(delivered_orders, "is_late") == pytest.approx(2 / 3)
    assert safe_divide(
        count_orders(completed_returns),
        count_orders(_valid_order_rows(created_orders)),
    ) == pytest.approx(1 / 3)


def test_recognized_margin_uses_recognized_revenue() -> None:
    frame = pd.DataFrame(
        {
            "recognized_revenue": [80.0, 20.0],
            "recognized_margin_value": [30.0, 10.0],
            "net_revenue": [100.0, 50.0],
        }
    )

    result = financial_metrics(frame)

    assert result.recognized_margin_rate == pytest.approx(40 / 100)
    assert METRIC_CONTRACTS["recognized_margin_rate"].denominator == "Receita reconhecida"


def test_quality_rules_remain_distinct_from_occurrences_and_records() -> None:
    rules = pd.DataFrame({"rule_id": ["A", "B"], "status": ["passed", "failed"]})
    occurrences = pd.DataFrame(
        {
            "entity": ["orders"] * 4,
            "record_id": ["1", "1", "2", "3"],
            "quarantined_flag": [True, True, False, False],
        }
    )

    result = quality_metrics(rules, occurrences)

    assert result.rules_executed == 2
    assert result.rules_passed == 1
    assert result.occurrences == 4
    assert result.unique_affected_records == 3
    assert result.quarantined_records == 1
    assert result.rule_approval_rate == pytest.approx(1 / 2)


@pytest.mark.parametrize(
    ("contract", "denominator"),
    [
        ("repeat_customer_rate", "Clientes com pedidos válidos"),
        ("on_time_delivery_rate", "Pedidos entregues"),
        ("late_delivery_rate", "Pedidos entregues"),
        ("cancellation_rate", "Todos os pedidos criados"),
        ("completed_return_order_rate", "Pedidos comerciais válidos"),
        ("negative_review_rate", "Reviews com review_score preenchido e válido"),
        ("quality_rule_approval_rate", "Regras executadas"),
    ],
)
def test_rate_contracts_have_explicit_denominators(
    contract: str,
    denominator: str,
) -> None:
    assert METRIC_CONTRACTS[contract].denominator == denominator

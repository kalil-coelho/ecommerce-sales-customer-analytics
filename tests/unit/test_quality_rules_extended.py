"""Executable data-quality catalog tests."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from ecommerce_analytics.quality.rules import (
    RESULT_COLUMNS,
    quality_summary,
    run_quality_checks,
)


def _rule(results: pd.DataFrame, rule_id: str) -> pd.Series:
    matches = results.loc[results["rule_id"].eq(rule_id)]
    assert len(matches) == 1, f"expected one result for {rule_id}, found {len(matches)}"
    return matches.iloc[0]


def test_quality_results_follow_the_catalog_contract(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    results = run_quality_checks(raw_tables)

    assert list(results.columns) == RESULT_COLUMNS
    assert set(results["status"]) <= {"passed", "failed"}
    assert set(results["severity"]) <= {"info", "warning", "error", "critical"}
    assert results["affected_pct"].between(0, 1).all()
    assert results["occurrence_count"].dtype.kind in {"i", "u"}
    assert results["run_at"].dt.tz is not None


def test_missing_table_is_a_critical_schema_failure(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables.pop("geography")

    result = _rule(run_quality_checks(raw_tables), "DQ_SCHEMA_GEOGRAPHY")

    assert result["status"] == "failed"
    assert result["severity"] == "critical"
    assert result["occurrence_count"] == 1


def test_missing_column_is_reported_with_evidence(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["categories"] = raw_tables["categories"].drop(columns="category_name")

    result = _rule(run_quality_checks(raw_tables), "DQ_SCHEMA_CATEGORIES")
    examples = json.loads(result["examples"])

    assert result["status"] == "failed"
    assert examples == [{"missing_column": "category_name"}]


def test_duplicate_primary_key_counts_every_ambiguous_row(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    duplicate = raw_tables["customers"].iloc[[0]].copy()
    duplicate["customer_city"] = "Outra cidade"
    raw_tables["customers"] = pd.concat([raw_tables["customers"], duplicate], ignore_index=True)

    result = _rule(run_quality_checks(raw_tables), "DQ_DUP_PK_CUSTOMERS")

    assert result["occurrence_count"] == 2
    assert result["affected_pct"] == pytest.approx(2 / 3)


def test_exact_duplicate_is_distinct_from_duplicate_key(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["categories"] = pd.concat(
        [raw_tables["categories"], raw_tables["categories"].iloc[[0]]],
        ignore_index=True,
    )

    results = run_quality_checks(raw_tables)

    assert _rule(results, "DQ_EXACT_DUP_CATEGORIES")["occurrence_count"] == 2
    assert _rule(results, "DQ_DUP_PK_CATEGORIES")["occurrence_count"] == 2


@pytest.mark.parametrize("invalid_value", [None, "", "   "])
def test_null_or_blank_primary_key_fails(
    raw_tables: dict[str, pd.DataFrame], invalid_value: object
) -> None:
    raw_tables["payments"].loc[0, "payment_id"] = invalid_value

    result = _rule(run_quality_checks(raw_tables), "DQ_NULL_PK_PAYMENTS")

    assert result["occurrence_count"] == 1
    assert result["status"] == "failed"


def test_order_customer_orphan_is_critical(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "customer_id"] = "C404"

    result = _rule(run_quality_checks(raw_tables), "DQ_ORDER_CUSTOMER_ORPHAN")

    assert result["occurrence_count"] == 1
    assert result["severity"] == "critical"


@pytest.mark.parametrize(
    ("table", "foreign_key", "rule_id"),
    [
        ("order_items", "order_id", "DQ_ORDER_ITEMS_ORDER_ORPHAN"),
        ("payments", "order_id", "DQ_PAYMENTS_ORDER_ORPHAN"),
        ("reviews", "order_id", "DQ_REVIEWS_ORDER_ORPHAN"),
        ("order_items", "product_id", "DQ_ITEM_PRODUCT_ORPHAN"),
        ("order_items", "seller_id", "DQ_ITEM_SELLER_ORPHAN"),
    ],
)
def test_foreign_key_orphans_are_reported(
    raw_tables: dict[str, pd.DataFrame],
    table: str,
    foreign_key: str,
    rule_id: str,
) -> None:
    raw_tables[table].loc[0, foreign_key] = "MISSING"

    result = _rule(run_quality_checks(raw_tables), rule_id)

    assert result["occurrence_count"] == 1
    assert "MISSING" in result["examples"]


@pytest.mark.parametrize(
    ("value", "rule_prefix"),
    [
        ("-0,01", "DQ_NEG"),
        ("0", "DQ_ZERO"),
        ("not-a-number", "DQ_TYPE"),
    ],
)
def test_numeric_rule_families_detect_bad_values(
    raw_tables: dict[str, pd.DataFrame], value: str, rule_prefix: str
) -> None:
    raw_tables["order_items"].loc[0, "unit_price"] = value

    result = _rule(
        run_quality_checks(raw_tables),
        f"{rule_prefix}_ORDER_ITEMS_UNIT_PRICE",
    )

    assert result["occurrence_count"] == 1
    assert result["status"] == "failed"


def test_invalid_purchase_date_is_an_error(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "purchase_timestamp"] = "31/02/2025"

    result = _rule(
        run_quality_checks(raw_tables),
        "DQ_DATE_ORDERS_PURCHASE_TIMESTAMP",
    )

    assert result["occurrence_count"] == 1
    assert result["severity"] == "error"


def test_delivery_before_purchase_is_detected(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "delivered_at"] = "2024-12-31"

    result = _rule(run_quality_checks(raw_tables), "DQ_DELIVERY_BEFORE_PURCHASE")

    assert result["occurrence_count"] == 1


def test_unknown_order_status_is_detected(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "order_status"] = "lost-in-space"

    result = _rule(run_quality_checks(raw_tables), "DQ_UNKNOWN_ORDER_STATUS")

    assert result["occurrence_count"] == 1
    assert result["severity"] == "warning"


@pytest.mark.parametrize("score", [0, 6, "bad"])
def test_review_score_must_be_between_one_and_five(
    raw_tables: dict[str, pd.DataFrame], score: object
) -> None:
    raw_tables["reviews"].loc[0, "review_score"] = score

    result = _rule(run_quality_checks(raw_tables), "DQ_REVIEW_SCORE_RANGE")

    assert result["occurrence_count"] == 1


def test_missing_product_category_is_a_warning(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    result = _rule(run_quality_checks(raw_tables), "DQ_PRODUCT_MISSING_CATEGORY")

    assert result["occurrence_count"] == 1
    assert result["severity"] == "warning"


def test_order_without_payment_is_kept_as_a_funnel_signal(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    result = _rule(run_quality_checks(raw_tables), "DQ_ORDER_WITHOUT_PAYMENT")

    assert result["occurrence_count"] == 1
    assert "o3" in result["examples"]


def test_abnormally_high_quantity_is_flagged(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["order_items"].loc[0, "quantity"] = "13"

    result = _rule(run_quality_checks(raw_tables), "DQ_ABNORMAL_ITEM_QUANTITY")

    assert result["occurrence_count"] == 1


def test_order_total_reconciliation_uses_items_freight_and_coupon(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    baseline = _rule(run_quality_checks(raw_tables), "DQ_ORDER_TOTAL_MISMATCH")
    raw_tables["orders"].loc[0, "order_total"] = "999"
    changed = _rule(run_quality_checks(raw_tables), "DQ_ORDER_TOTAL_MISMATCH")

    assert baseline["occurrence_count"] == 0
    assert changed["occurrence_count"] == 1


def test_return_before_delivery_is_detected(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["returns"].loc[0, "return_date"] = "2025-02-14"

    result = _rule(run_quality_checks(raw_tables), "DQ_RETURN_BEFORE_DELIVERY")

    assert result["occurrence_count"] == 1
    assert result["severity"] == "error"


def test_post_clean_rules_cover_unknown_member_and_quarantine(
    raw_tables: dict[str, pd.DataFrame], clean_result
) -> None:
    quarantine = pd.DataFrame(
        [
            {
                "source_table": "orders",
                "reason": "invalid_purchase_date",
                "record_key": "O_BAD",
                "raw_example": "{}",
            }
        ]
    )

    results = run_quality_checks(raw_tables, clean_result.tables, quarantine)

    assert _rule(results, "DQ_DIM_CATEGORY_UNKNOWN")["occurrence_count"] == 1
    assert _rule(results, "DQ_UNUSABLE_RECORDS")["occurrence_count"] == 1


def test_quality_summary_handles_an_empty_catalog() -> None:
    assert quality_summary(pd.DataFrame()) == {
        "rules_total": 0,
        "rules_passed": 0,
        "rules_failed": 0,
        "approval_rate": 1.0,
        "critical_failures": 0,
        "error_occurrences": 0,
    }


def test_quality_summary_reconciles_failures(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "customer_id"] = "C404"
    results = run_quality_checks(raw_tables)

    summary = quality_summary(results)

    assert summary["rules_total"] == len(results)
    assert summary["rules_passed"] + summary["rules_failed"] == len(results)
    assert summary["critical_failures"] >= 1
    assert summary["error_occurrences"] >= 1
    assert 0 <= summary["approval_rate"] < 1

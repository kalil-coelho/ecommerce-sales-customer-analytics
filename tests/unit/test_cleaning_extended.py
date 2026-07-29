"""Focused tests for Raw-to-Silver normalization and quarantine behavior."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from ecommerce_analytics.exceptions import SchemaValidationError
from ecommerce_analytics.transformers.cleaning import (
    clean_all,
    normalize_category,
    normalize_code,
    normalize_column_name,
    normalize_columns,
    normalize_state,
    normalize_status,
    normalize_text,
    parse_dates,
    parse_money,
    read_raw_csvs,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  Nome do Cliente  ", "nome_do_cliente"),
        ("Preço (R$)", "preco_r"),
        ("Data/Hora", "data_hora"),
        ("__Já_normalizado__", "ja_normalizado"),
    ],
)
def test_normalize_column_name_is_snake_case(value: str, expected: str) -> None:
    assert normalize_column_name(value) == expected


def test_normalize_columns_returns_a_copy() -> None:
    source = pd.DataFrame({" Nome ": ["Ana"], "UF/Estado": ["SP"]})

    result = normalize_columns(source)

    assert list(result.columns) == ["nome", "uf_estado"]
    assert list(source.columns) == [" Nome ", "UF/Estado"]


def test_clean_all_types_seller_onboarding_date(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["sellers"]["onboarding_date"] = ["2024-01-15", "2024-02-20"]

    result = clean_all(raw_tables)

    assert pd.api.types.is_datetime64_any_dtype(result.tables["sellers"]["onboarding_date"])


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  Rio   de\tJaneiro ", "Rio de Janeiro"),
        (42, "42"),
        ("", pd.NA),
        (None, pd.NA),
    ],
)
def test_normalize_text_collapses_whitespace(value: object, expected: object) -> None:
    result = normalize_text(value)
    if pd.isna(expected):
        assert pd.isna(result)
    else:
        assert result == expected


def test_normalize_code_uppercases_without_losing_content() -> None:
    assert normalize_code("  pay_01-ab ") == "PAY_01-AB"
    assert pd.isna(normalize_code(" "))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("São Paulo", "SP"),
        ("rio de janeiro", "RJ"),
        (" mg ", "MG"),
        ("Pernambuco", "PE"),
        (None, pd.NA),
    ],
)
def test_normalize_state_accepts_names_and_codes(value: object, expected: object) -> None:
    result = normalize_state(value)
    if pd.isna(expected):
        assert pd.isna(result)
    else:
        assert result == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Entregue", "delivered"),
        ("CANCELLED", "canceled"),
        ("processando", "processing"),
        ("status inventado", "unknown"),
        (None, "unknown"),
    ],
)
def test_normalize_status_uses_controlled_vocabulary(value: object, expected: str) -> None:
    assert normalize_status(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("café_e-chá", "Cafe E Cha"),
        ("  ELETRÔNICOS  ", "Eletronicos"),
        (None, "Sem categoria"),
    ],
)
def test_normalize_category_is_reader_friendly(value: object, expected: str) -> None:
    assert normalize_category(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("R$ 1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        ("12,50", 12.5),
        ("-R$ 12,50", -12.5),
        (17, 17.0),
        ("", math.nan),
        ("não numérico", math.nan),
        (None, math.nan),
    ],
)
def test_parse_money_supports_common_brazilian_formats(value: object, expected: float) -> None:
    result = parse_money(value)
    if math.isnan(expected):
        assert math.isnan(result)
    else:
        assert result == pytest.approx(expected)


def test_parse_dates_coerces_only_invalid_values() -> None:
    result = parse_dates(pd.Series(["2025-01-31", "01/02/2025 10:30:00", "31/02/2025", None]))

    assert result.iloc[0] == pd.Timestamp("2025-01-31")
    assert result.iloc[1] == pd.Timestamp("2025-01-02 10:30:00")
    assert pd.isna(result.iloc[2])
    assert pd.isna(result.iloc[3])


def test_clean_all_rejects_missing_table(raw_tables: dict[str, pd.DataFrame]) -> None:
    raw_tables.pop("reviews")

    with pytest.raises(SchemaValidationError, match="reviews"):
        clean_all(raw_tables)


def test_clean_all_rejects_missing_required_column(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"] = raw_tables["orders"].drop(columns="customer_id")

    with pytest.raises(SchemaValidationError, match="customer_id"):
        clean_all(raw_tables)


def test_clean_all_removes_exact_duplicates(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["categories"] = pd.concat(
        [raw_tables["categories"], raw_tables["categories"].iloc[[0]]],
        ignore_index=True,
    )

    result = clean_all(raw_tables)
    record = result.transformations.query(
        "table_name == 'categories' and transformation == 'exact_duplicates_removed'"
    ).iloc[0]

    assert len(result.tables["categories"]) == 2
    assert record["affected_rows"] == 1


def test_clean_all_quarantines_duplicate_business_key(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    duplicate = raw_tables["customers"].iloc[[0]].copy()
    duplicate["customer_city"] = "Outra cidade"
    raw_tables["customers"] = pd.concat([raw_tables["customers"], duplicate], ignore_index=True)

    result = clean_all(raw_tables)
    rejected = result.quarantine.query(
        "source_table == 'customers' and reason == 'duplicate_primary_key'"
    )

    assert len(result.tables["customers"]) == 2
    assert rejected["record_key"].tolist() == ["C1"]


def test_clean_all_quarantines_invalid_primary_key(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    invalid = raw_tables["customers"].iloc[[0]].copy()
    invalid["customer_id"] = "bad key!"
    raw_tables["customers"] = pd.concat([raw_tables["customers"], invalid], ignore_index=True)

    result = clean_all(raw_tables)

    rejected = result.quarantine.query(
        "source_table == 'customers' and reason == 'invalid_primary_key'"
    )
    assert rejected["record_key"].tolist() == ["BAD KEY!"]
    assert "BAD KEY!" not in set(result.tables["customers"]["customer_id"])


def test_clean_all_quarantines_invalid_purchase_date(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    invalid = raw_tables["orders"].iloc[[0]].copy()
    invalid["order_id"] = "o5"
    invalid["purchase_timestamp"] = "31/02/2025"
    raw_tables["orders"] = pd.concat([raw_tables["orders"], invalid], ignore_index=True)

    result = clean_all(raw_tables)

    assert "O5" not in set(result.tables["orders"]["order_id"])
    assert (
        result.quarantine.query("record_key == 'O5'").iloc[0]["reason"] == "invalid_purchase_date"
    )


def test_clean_all_quarantines_orphan_customer(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    orphan = raw_tables["orders"].iloc[[0]].copy()
    orphan["order_id"] = "o5"
    orphan["customer_id"] = "c999"
    raw_tables["orders"] = pd.concat([raw_tables["orders"], orphan], ignore_index=True)

    result = clean_all(raw_tables)

    assert "O5" not in set(result.tables["orders"]["order_id"])
    assert "orphan_customer" in set(
        result.quarantine.loc[result.quarantine["record_key"].eq("O5"), "reason"]
    )


def test_clean_all_clears_delivery_before_purchase(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["orders"].loc[0, "delivered_at"] = "2025-01-01"

    result = clean_all(raw_tables)
    order = result.tables["orders"].set_index("order_id").loc["O1"]

    assert pd.isna(order["delivered_at"])
    assert "delivery_before_purchase" in set(
        result.quarantine.loc[result.quarantine["record_key"].eq("O1"), "reason"]
    )


def test_clean_all_rejects_invalid_order_items(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    bad_quantity = raw_tables["order_items"].iloc[[0]].copy()
    bad_quantity["order_item_id"] = "2"
    bad_quantity["quantity"] = "0"
    orphan_product = raw_tables["order_items"].iloc[[0]].copy()
    orphan_product["order_item_id"] = "3"
    orphan_product["product_id"] = "missing"
    raw_tables["order_items"] = pd.concat(
        [raw_tables["order_items"], bad_quantity, orphan_product], ignore_index=True
    )

    result = clean_all(raw_tables)
    rejected = result.quarantine.query(
        "source_table == 'order_items' and reason == 'invalid_order_item'"
    )

    assert set(rejected["record_key"]) == {"O1|2", "O1|3"}
    assert len(result.tables["order_items"]) == 4


def test_clean_all_rejects_invalid_payment(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    invalid = raw_tables["payments"].iloc[[0]].copy()
    invalid["payment_id"] = "pay_bad"
    invalid["payment_value"] = "-1"
    invalid["installments"] = "0"
    raw_tables["payments"] = pd.concat([raw_tables["payments"], invalid], ignore_index=True)

    result = clean_all(raw_tables)

    assert "PAY_BAD" not in set(result.tables["payments"]["payment_id"])
    assert "invalid_payment" in set(
        result.quarantine.loc[result.quarantine["record_key"].eq("PAY_BAD"), "reason"]
    )


def test_clean_all_nulls_invalid_review_score_but_keeps_review(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["reviews"].loc[0, "review_score"] = "9"

    result = clean_all(raw_tables)
    review = result.tables["reviews"].set_index("review_id").loc["R1"]

    assert pd.isna(review["review_score"])
    assert "invalid_review_score" in set(
        result.quarantine.loc[result.quarantine["record_key"].eq("R1"), "reason"]
    )


def test_clean_all_rejects_orphan_review(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    orphan = raw_tables["reviews"].iloc[[0]].copy()
    orphan["review_id"] = "r5"
    orphan["order_id"] = "missing"
    raw_tables["reviews"] = pd.concat([raw_tables["reviews"], orphan], ignore_index=True)

    result = clean_all(raw_tables)

    assert "R5" not in set(result.tables["reviews"]["review_id"])
    assert "orphan_review" in set(
        result.quarantine.loc[result.quarantine["record_key"].eq("R5"), "reason"]
    )


def test_clean_all_rejects_return_before_delivery(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["returns"].loc[0, "return_date"] = "2025-02-14"

    result = clean_all(raw_tables)

    assert result.tables["returns"].empty
    assert "invalid_return" in set(
        result.quarantine.loc[
            result.quarantine["record_key"].eq("RET1"),
            "reason",
        ]
    )


def test_clean_result_preserves_referential_integrity(clean_result) -> None:
    silver = clean_result.tables

    assert set(silver["orders"]["customer_id"]) <= set(silver["customers"]["customer_id"])
    assert set(silver["order_items"]["order_id"]) <= set(silver["orders"]["order_id"])
    assert set(silver["order_items"]["product_id"]) <= set(silver["products"]["product_id"])
    assert set(silver["order_items"]["seller_id"]) <= set(silver["sellers"]["seller_id"])
    assert set(silver["payments"]["order_id"]) <= set(silver["orders"]["order_id"])
    assert set(silver["reviews"]["order_id"]) <= set(silver["orders"]["order_id"])
    return_keys = set(
        silver["returns"][["order_id", "order_item_id"]].itertuples(
            index=False,
            name=None,
        )
    )
    item_keys = set(
        silver["order_items"][["order_id", "order_item_id"]].itertuples(
            index=False,
            name=None,
        )
    )
    assert return_keys <= item_keys


def test_clean_result_normalizes_reference_values(clean_result) -> None:
    silver = clean_result.tables

    assert silver["customers"].set_index("customer_id").loc["C1", "customer_state"] == "SP"
    assert silver["categories"]["category_name"].tolist() == [
        "Cafe E Cha",
        "Eletronicos",
    ]
    assert silver["products"].set_index("product_id").loc["P3", "category_id"] == "UNKNOWN"
    assert set(silver["payments"]["payment_type"]) == {"pix", "credit_card", "boleto"}


def test_invalid_money_is_counted_as_a_transformation(
    raw_tables: dict[str, pd.DataFrame],
) -> None:
    raw_tables["products"].loc[0, "list_price"] = "not-money"

    result = clean_all(raw_tables)
    affected = result.transformations.query(
        "table_name == 'products' and transformation == 'list_price_money_converted'"
    )["affected_rows"].iloc[0]

    assert affected == 1
    assert pd.isna(result.tables["products"].loc[0, "list_price"])


def test_read_raw_csvs_supports_a_selected_subset(
    raw_tables: dict[str, pd.DataFrame], tmp_path
) -> None:
    raw_tables["customers"].to_csv(tmp_path / "customers.csv", index=False)
    raw_tables["orders"].to_csv(tmp_path / "orders.csv", index=False)

    loaded = read_raw_csvs(tmp_path, names=["customers", "orders"])

    assert set(loaded) == {"customers", "orders"}
    assert loaded["customers"]["customer_id"].dtype == object
    assert len(loaded["orders"]) == 4


def test_read_raw_csvs_reports_missing_file(tmp_path) -> None:
    with pytest.raises(SchemaValidationError, match="customers"):
        read_raw_csvs(tmp_path, names=["customers"])

"""Unit tests for deterministic synthetic raw-data generation."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ecommerce_analytics.extractors import load_raw_csvs
from ecommerce_analytics.generators import (
    DEFAULT_SEED,
    TABLE_NAMES,
    GeneratorSettings,
    generate_demo_data,
    generate_synthetic_tables,
    write_raw_tables,
)


@pytest.fixture
def clean_config() -> dict[str, object]:
    return {
        "seed": DEFAULT_SEED,
        "customer_count": 120,
        "order_count": 250,
        "product_count": 32,
        "category_count": 8,
        "seller_count": 12,
        "geography_count": 24,
        "history_months": 6,
        "end_date": "2025-06-30",
        "inject_quality_issues": False,
    }


def test_defaults_match_portfolio_contract() -> None:
    settings = GeneratorSettings()

    assert settings.seed == 20250723
    assert settings.customer_count == 6_000
    assert settings.order_count == 12_000
    assert settings.product_count == 400
    assert settings.category_count == 20
    assert settings.seller_count == 80
    assert settings.history_months == 18


def test_generation_is_deterministic(clean_config: dict[str, object]) -> None:
    first = generate_synthetic_tables(clean_config)
    second = generate_synthetic_tables(clean_config)

    assert tuple(first) == TABLE_NAMES
    for table_name in TABLE_NAMES:
        assert_frame_equal(first[table_name], second[table_name])


def test_clean_generation_has_expected_grains_and_relationships(
    clean_config: dict[str, object],
) -> None:
    tables = generate_synthetic_tables(clean_config)

    assert len(tables["customers"]) == 120
    assert len(tables["orders"]) == 250
    assert len(tables["products"]) == 32
    assert len(tables["categories"]) == 8
    assert len(tables["sellers"]) == 12
    assert tables["orders"]["order_id"].is_unique
    assert tables["order_items"]["order_item_id"].is_unique
    assert tables["payments"]["payment_id"].is_unique
    assert tables["returns"]["return_id"].is_unique

    customer_ids = set(tables["customers"]["customer_id"])
    product_ids = set(tables["products"]["product_id"])
    order_ids = set(tables["orders"]["order_id"])
    assert set(tables["orders"]["customer_id"]) <= customer_ids
    assert set(tables["order_items"]["product_id"]) <= product_ids
    assert set(tables["order_items"]["order_id"]) <= order_ids
    assert set(tables["payments"]["order_id"]) <= order_ids
    assert set(tables["returns"]["order_id"]) <= order_ids
    item_keys = set(
        tables["order_items"][["order_id", "order_item_id"]].itertuples(
            index=False,
            name=None,
        )
    )
    return_keys = set(
        tables["returns"][["order_id", "order_item_id"]].itertuples(
            index=False,
            name=None,
        )
    )
    assert return_keys <= item_keys


def test_clean_amounts_reconcile(clean_config: dict[str, object]) -> None:
    tables = generate_synthetic_tables(clean_config)
    orders = tables["orders"].set_index("order_id")
    items = tables["order_items"].assign(
        gross_line=lambda frame: frame["quantity"] * frame["unit_price"]
    )
    item_totals = items.groupby("order_id").agg(
        gross=("gross_line", "sum"),
        freight=("freight_value", "sum"),
        item_discount=("discount_amount", "sum"),
    )

    pd.testing.assert_series_equal(
        orders["gross_amount"].round(2),
        item_totals["gross"].round(2),
        check_names=False,
    )
    expected_total = (
        orders["gross_amount"] - orders["discount_amount"] + orders["freight_value"]
    ).round(2)
    pd.testing.assert_series_equal(
        orders["order_total"],
        expected_total,
        check_names=False,
    )


def test_history_covers_every_configured_month(clean_config: dict[str, object]) -> None:
    tables = generate_synthetic_tables(clean_config)
    purchase_dates = pd.to_datetime(tables["orders"]["purchase_timestamp"])

    assert purchase_dates.dt.to_period("M").nunique() == 6
    assert purchase_dates.max().to_period("M") == pd.Period("2025-06", freq="M")


def test_quality_mode_injects_documented_defect_classes(
    clean_config: dict[str, object],
) -> None:
    dirty_config = {**clean_config, "inject_quality_issues": True}
    tables = generate_synthetic_tables(dirty_config)

    assert tables["customers"]["customer_id"].duplicated().any()
    assert tables["order_items"]["order_item_id"].duplicated().any()
    assert tables["payments"]["payment_id"].duplicated().any()
    assert tables["customers"]["acquisition_channel"].isna().any()
    assert (tables["products"]["unit_price"] < 0).any()
    assert (tables["products"]["unit_cost"] == 0).any()
    assert {0, 6} <= set(tables["reviews"]["review_score"])
    assert "31/02/2025 10:00:00" in set(tables["orders"]["purchase_timestamp"])
    assert "CUS_INEXISTENTE" in set(tables["orders"]["customer_id"])
    assert "PRO_INEXISTENTE" in set(tables["order_items"]["product_id"])
    assert "R$ 1.234,56" in set(tables["orders"]["order_total"])
    assert {"USD", "brl "} <= set(tables["payments"]["currency"])

    paid_order_ids = set(tables["payments"]["order_id"])
    all_order_ids = set(tables["orders"]["order_id"])
    assert all_order_ids - paid_order_ids


def test_generation_accepts_attribute_based_config(tmp_path) -> None:
    @dataclass
    class Config:
        raw_dir: object
        seed: int = 7
        customers: int = 20
        orders: int = 30
        products: int = 10
        categories: int = 5
        sellers: int = 5
        geography_count: int = 10
        months: int = 3
        inject_quality_issues: bool = False

    tables = generate_demo_data(Config(raw_dir=tmp_path))
    paths = write_raw_tables(tables, tmp_path)

    assert tuple(paths) == TABLE_NAMES
    assert all(path.is_file() for path in paths.values())
    loaded = load_raw_csvs(tmp_path)
    assert len(loaded["orders"]) == 30


def test_invalid_generation_size_is_rejected() -> None:
    with pytest.raises(ValueError, match="positive"):
        GeneratorSettings.from_config({"order_count": 0})


@pytest.mark.parametrize("inject_quality_issues", [False, True])
def test_minimal_fixture_keeps_all_table_schemas(inject_quality_issues: bool) -> None:
    tables = generate_demo_data(
        {
            "customer_count": 1,
            "order_count": 1,
            "product_count": 1,
            "category_count": 1,
            "seller_count": 1,
            "geography_count": 1,
            "history_months": 1,
            "inject_quality_issues": inject_quality_issues,
        }
    )

    assert tuple(tables) == TABLE_NAMES
    assert {"payment_id", "order_id", "payment_value"} <= set(tables["payments"].columns)
    assert {"review_id", "order_id", "review_score"} <= set(tables["reviews"].columns)

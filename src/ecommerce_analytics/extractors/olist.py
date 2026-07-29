"""Optional local adapter for manually supplied Olist-like CSV files.

The adapter never downloads or redistributes third-party data. With ``strict=False``
(the default), an absent or incomplete source directory simply yields the tables
that are locally available.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ecommerce_analytics.generators.settings import config_value

OLIST_FILES: dict[str, str] = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "categories": "product_category_name_translation.csv",
    "sellers": "olist_sellers_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "geography": "olist_geolocation_dataset.csv",
}

OLIST_EXPECTED_COLUMNS: dict[str, tuple[str, ...]] = {
    "customers": (
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
        "customer_city",
        "customer_state",
    ),
    "orders": (
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ),
    "order_items": (
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "shipping_limit_date",
        "price",
        "freight_value",
    ),
    "products": (
        "product_id",
        "product_category_name",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ),
    "categories": (
        "product_category_name",
        "product_category_name_english",
    ),
    "sellers": (
        "seller_id",
        "seller_zip_code_prefix",
        "seller_city",
        "seller_state",
    ),
    "payments": (
        "order_id",
        "payment_sequential",
        "payment_type",
        "payment_installments",
        "payment_value",
    ),
    "reviews": (
        "review_id",
        "order_id",
        "review_score",
        "review_creation_date",
        "review_answer_timestamp",
    ),
    "geography": (
        "geolocation_zip_code_prefix",
        "geolocation_lat",
        "geolocation_lng",
        "geolocation_city",
        "geolocation_state",
    ),
}


@dataclass(frozen=True, slots=True)
class OlistSourceStatus:
    """Read-only inventory of an optional Olist source directory."""

    source_dir: Path
    found_files: tuple[str, ...]
    missing_files: tuple[str, ...]

    @property
    def is_complete(self) -> bool:
        """Whether all documented files are present."""
        return not self.missing_files

    @property
    def has_any_file(self) -> bool:
        """Whether at least one documented file is present."""
        return bool(self.found_files)


def inspect_olist_source(source_dir: str | Path) -> OlistSourceStatus:
    """Inspect local availability without reading or changing any file."""
    directory = Path(source_dir)
    found: list[str] = []
    missing: list[str] = []
    for filename in OLIST_FILES.values():
        if (directory / filename).is_file():
            found.append(filename)
        else:
            missing.append(filename)
    return OlistSourceStatus(directory, tuple(found), tuple(missing))


def validate_olist_columns(
    tables: Mapping[str, pd.DataFrame],
) -> dict[str, tuple[str, ...]]:
    """Return missing expected columns by table; an empty mapping means valid."""
    issues: dict[str, tuple[str, ...]] = {}
    for table_name, frame in tables.items():
        expected = OLIST_EXPECTED_COLUMNS.get(table_name, ())
        missing = tuple(column for column in expected if column not in frame.columns)
        if missing:
            issues[table_name] = missing
    return issues


def load_olist_data(
    source_dir: str | Path,
    *,
    strict: bool = False,
    validate_schema: bool = False,
    encoding: str = "utf-8",
) -> dict[str, pd.DataFrame]:
    """Load manually supplied files under standardized table keys.

    Args:
        source_dir: Directory populated manually by the user.
        strict: Require every documented file when true.
        validate_schema: Raise a clear error for missing expected columns.
        encoding: CSV encoding used by the local files.
    """
    directory = Path(source_dir)
    status = inspect_olist_source(directory)
    if not status.has_any_file:
        if strict:
            raise FileNotFoundError(
                "No Olist files were found. Place the documented CSV files in "
                f"{directory} or use the official synthetic mode."
            )
        return {}
    if strict and not status.is_complete:
        raise FileNotFoundError(
            f"Olist source is incomplete; missing files: {', '.join(status.missing_files)}."
        )

    tables: dict[str, pd.DataFrame] = {}
    for table_name, filename in OLIST_FILES.items():
        path = directory / filename
        if path.is_file():
            tables[table_name] = pd.read_csv(
                path,
                encoding=encoding,
                low_memory=False,
            )

    if validate_schema:
        missing_columns = validate_olist_columns(tables)
        if missing_columns:
            details = "; ".join(
                f"{table}: {', '.join(columns)}" for table, columns in missing_columns.items()
            )
            raise ValueError(f"Olist files have missing expected columns: {details}.")
    return tables


def resolve_olist_directory(config: object | None = None) -> Path:
    """Resolve an optional source from mapping or attribute-based config."""
    configured = config_value(
        config,
        (
            "olist_dir",
            "olist_source_dir",
            "paths.olist",
            "paths.olist_dir",
            "directories.olist",
        ),
        Path("data") / "olist",
    )
    return Path(configured)


def load_optional_olist(
    config: object | None = None,
    *,
    validate_schema: bool = False,
) -> dict[str, pd.DataFrame]:
    """Load configured Olist files if available; otherwise return an empty mapping."""
    return load_olist_data(
        resolve_olist_directory(config),
        strict=False,
        validate_schema=validate_schema,
    )


class OlistExtractor:
    """Pipeline-friendly wrapper around the optional local adapter."""

    def __init__(self, source_dir: str | Path) -> None:
        self.source_dir = Path(source_dir)

    @classmethod
    def from_config(cls, config: object | None = None) -> OlistExtractor:
        """Create an extractor without depending on a concrete config class."""
        return cls(resolve_olist_directory(config))

    def inspect(self) -> OlistSourceStatus:
        """Return the current local file inventory."""
        return inspect_olist_source(self.source_dir)

    def extract(
        self,
        *,
        strict: bool = False,
        validate_schema: bool = False,
    ) -> dict[str, pd.DataFrame]:
        """Read available source tables."""
        return load_olist_data(
            self.source_dir,
            strict=strict,
            validate_schema=validate_schema,
        )

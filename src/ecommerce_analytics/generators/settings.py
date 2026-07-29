"""Configuration helpers for deterministic synthetic data generation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_SEED = 20250723
DEFAULT_END_DATE = date(2025, 6, 30)


def _nested_value(config: object, dotted_name: str) -> Any:
    current: Any = config
    for part in dotted_name.split("."):
        if isinstance(current, Mapping):
            if part not in current:
                return None
            current = current[part]
        else:
            if not hasattr(current, part):
                return None
            current = getattr(current, part)
    return current


def config_value(config: object | None, names: tuple[str, ...], default: Any) -> Any:
    """Read the first configured value from a mapping or attribute-based object."""
    if config is None:
        return default
    for name in names:
        value = _nested_value(config, name)
        if value is not None:
            return value
    return default


@dataclass(frozen=True, slots=True)
class GeneratorSettings:
    """Sizes and reproducibility controls for the demonstration dataset."""

    seed: int = DEFAULT_SEED
    customer_count: int = 6_000
    order_count: int = 12_000
    product_count: int = 400
    category_count: int = 20
    seller_count: int = 80
    geography_count: int = 27
    history_months: int = 18
    end_date: date = DEFAULT_END_DATE
    inject_quality_issues: bool = True

    @classmethod
    def from_config(cls, config: object | None = None) -> GeneratorSettings:
        """Build settings without coupling the generator to the project config class."""
        end_date_value = config_value(
            config,
            ("end_date", "demo_end_date", "synthetic.end_date"),
            DEFAULT_END_DATE,
        )
        if isinstance(end_date_value, str):
            end_date_value = date.fromisoformat(end_date_value)

        settings = cls(
            seed=int(
                config_value(
                    config,
                    ("seed", "random_seed", "demo_seed", "synthetic.seed"),
                    DEFAULT_SEED,
                )
            ),
            customer_count=int(
                config_value(
                    config,
                    (
                        "customer_count",
                        "customers_count",
                        "n_customers",
                        "demo_customers",
                        "customers",
                        "synthetic.customers",
                    ),
                    6_000,
                )
            ),
            order_count=int(
                config_value(
                    config,
                    (
                        "order_count",
                        "orders_count",
                        "n_orders",
                        "demo_orders",
                        "orders",
                        "synthetic.orders",
                    ),
                    12_000,
                )
            ),
            product_count=int(
                config_value(
                    config,
                    (
                        "product_count",
                        "products_count",
                        "n_products",
                        "demo_products",
                        "products",
                        "synthetic.products",
                    ),
                    400,
                )
            ),
            category_count=int(
                config_value(
                    config,
                    (
                        "category_count",
                        "categories_count",
                        "n_categories",
                        "demo_categories",
                        "categories",
                        "synthetic.categories",
                    ),
                    20,
                )
            ),
            seller_count=int(
                config_value(
                    config,
                    (
                        "seller_count",
                        "sellers_count",
                        "n_sellers",
                        "demo_sellers",
                        "sellers",
                        "synthetic.sellers",
                    ),
                    80,
                )
            ),
            geography_count=int(
                config_value(
                    config,
                    (
                        "geography_count",
                        "geographies_count",
                        "n_geographies",
                        "synthetic.geographies",
                    ),
                    27,
                )
            ),
            history_months=int(
                config_value(
                    config,
                    ("history_months", "months", "demo_months", "synthetic.months"),
                    18,
                )
            ),
            end_date=end_date_value,
            inject_quality_issues=bool(
                config_value(
                    config,
                    (
                        "inject_quality_issues",
                        "include_quality_issues",
                        "synthetic.inject_quality_issues",
                    ),
                    True,
                )
            ),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        """Reject sizes that cannot produce the relational dataset."""
        positive_counts = {
            "customer_count": self.customer_count,
            "order_count": self.order_count,
            "product_count": self.product_count,
            "category_count": self.category_count,
            "seller_count": self.seller_count,
            "geography_count": self.geography_count,
            "history_months": self.history_months,
        }
        invalid = [name for name, value in positive_counts.items() if value < 1]
        if invalid:
            joined = ", ".join(invalid)
            raise ValueError(f"Generation sizes must be positive: {joined}.")


def resolve_raw_directory(
    config: object | None = None,
    output_dir: str | Path | None = None,
) -> Path:
    """Resolve the raw directory while keeping all paths relative/configurable."""
    if output_dir is not None:
        return Path(output_dir)
    configured = config_value(
        config,
        (
            "raw_dir",
            "data_raw_dir",
            "paths.raw",
            "paths.raw_dir",
            "directories.raw",
        ),
        Path("data") / "raw",
    )
    return Path(configured)

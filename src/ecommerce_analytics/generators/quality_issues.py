"""Controlled, deterministic defects used to demonstrate data-quality controls."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

Tables = dict[str, pd.DataFrame]


def _copy_tables(tables: Tables) -> Tables:
    return {name: frame.copy(deep=True) for name, frame in tables.items()}


def _indices(
    rng: np.random.Generator,
    frame: pd.DataFrame,
    requested: int,
) -> list[int]:
    count = min(requested, len(frame))
    if count == 0:
        return []
    return rng.choice(frame.index.to_numpy(), size=count, replace=False).tolist()


def _set_values(
    frame: pd.DataFrame,
    column: str,
    indices: list[int],
    values: list[object],
) -> None:
    for index, value in zip(indices, values, strict=False):
        frame.at[index, column] = value


def _inject_nulls(tables: Tables, rng: np.random.Generator) -> None:
    customers = tables["customers"]
    products = tables["products"]
    reviews = tables["reviews"]
    customers.loc[_indices(rng, customers, 8), "acquisition_channel"] = None
    products.loc[_indices(rng, products, 5), "category_id"] = None
    reviews.loc[_indices(rng, reviews, 5), "review_created_at"] = None


def _inject_duplicates(tables: Tables) -> None:
    for table_name, duplicate_count in (
        ("customers", 2),
        ("order_items", 3),
        ("payments", 2),
    ):
        frame = tables[table_name]
        if frame.empty:
            continue
        duplicates = frame.head(min(duplicate_count, len(frame))).copy(deep=True)
        tables[table_name] = pd.concat([frame, duplicates], ignore_index=True)


def _inject_invalid_dates(tables: Tables) -> None:
    orders = tables["orders"]
    if len(orders) >= 1:
        orders.at[orders.index[0], "purchase_timestamp"] = "31/02/2025 10:00:00"
    if len(orders) >= 2:
        orders.at[orders.index[1], "approved_at"] = "data_invalida"
    if len(orders) >= 3:
        orders.at[orders.index[2], "delivered_at"] = orders.at[
            orders.index[2], "purchase_timestamp"
        ]
        orders.at[orders.index[2], "purchase_timestamp"] = "2025-05-20 12:00:00"
        orders.at[orders.index[2], "delivered_at"] = "2025-05-19 08:00:00"


def _inject_invalid_values(tables: Tables) -> None:
    products = tables["products"]
    items = tables["order_items"]
    if len(products) >= 1:
        products.at[products.index[0], "unit_price"] = -19.9
        products.at[products.index[0], "list_price"] = -19.9
    if len(products) >= 2:
        products.at[products.index[1], "unit_cost"] = 0.0
    if len(items) >= 1:
        items.at[items.index[0], "quantity"] = -1
    if len(items) >= 2:
        items.at[items.index[1], "unit_price"] = 0.0
    if len(items) >= 3:
        items.at[items.index[2], "cost_value"] = -5.0
    returns = tables["returns"]
    if len(returns) >= 1:
        returns.at[returns.index[0], "refund_amount"] = -10.0


def _inject_text_variants(tables: Tables) -> None:
    categories = tables["categories"]
    category_variants = ["eletronicos", " CASA E DECORAÇÃO ", "beleza_e_saude"]
    _set_values(
        categories,
        "category_name",
        categories.index[: len(category_variants)].tolist(),
        category_variants,
    )

    state_variants = {
        "SP": "sp ",
        "RJ": "Rio de Janeiro",
        "MG": "MINAS GERAIS",
        "PR": "Paraná",
    }
    for table_name, column in (("customers", "customer_state"), ("sellers", "seller_state")):
        frame = tables[table_name]
        for original, variant in state_variants.items():
            matches = frame.index[frame[column].eq(original)]
            if len(matches):
                frame.at[matches[0], column] = variant
    geography = tables["geography"]
    for original, variant in state_variants.items():
        matches = geography.index[geography["state_code"].eq(original)]
        if len(matches):
            geography.at[matches[0], "state"] = variant


def _inject_orphans_and_bad_keys(tables: Tables) -> None:
    orders = tables["orders"]
    products = tables["products"]
    items = tables["order_items"]
    customers = tables["customers"]
    reviews = tables["reviews"]
    if len(orders) >= 1:
        orders.at[orders.index[-1], "customer_id"] = "CUS_INEXISTENTE"
    if len(orders) >= 2:
        orders.at[orders.index[-2], "order_status"] = "status_invalido"
    if len(products) >= 1:
        products.at[products.index[-1], "category_id"] = "CAT_INEXISTENTE"
    if len(items) >= 1:
        items.at[items.index[-1], "product_id"] = "PRO_INEXISTENTE"
    if len(items) >= 2:
        items.at[items.index[-2], "order_id"] = "PED_INVALIDO"
    if len(customers) >= 1:
        customers.at[customers.index[-1], "customer_id"] = (
            f" {customers.at[customers.index[-1], 'customer_id']} "
        )
    if len(reviews) >= 1:
        reviews.at[reviews.index[-1], "review_id"] = "AVA INVALIDA!"


def _inject_review_scores(tables: Tables) -> None:
    reviews = tables["reviews"]
    if len(reviews) >= 1:
        reviews.at[reviews.index[0], "review_score"] = 0
    if len(reviews) >= 2:
        reviews.at[reviews.index[1], "review_score"] = 6


def _inject_invalid_return_date(tables: Tables) -> None:
    returns = tables["returns"]
    if returns.empty:
        return
    orders = tables["orders"].set_index("order_id")
    first = returns.index[0]
    delivered_at = orders.at[returns.at[first, "order_id"], "delivered_at"]
    returns.at[first, "return_date"] = (
        pd.to_datetime(delivered_at) - pd.Timedelta(1, unit="D")
    ).strftime("%Y-%m-%d %H:%M:%S")


def _inject_monetary_formats(tables: Tables) -> None:
    orders = tables["orders"]
    payments = tables["payments"]
    if len(orders) >= 1:
        orders["order_total"] = orders["order_total"].astype(object)
        orders.at[orders.index[0], "order_total"] = "R$ 1.234,56"
    if len(orders) >= 2:
        orders.at[orders.index[1], "order_total"] = " 987,65 "
    if len(payments) >= 1:
        payments["payment_value"] = payments["payment_value"].astype(object)
        payments.at[payments.index[0], "payment_value"] = "1,234.56"
        payments.at[payments.index[0], "currency"] = "brl "
    if len(payments) >= 2:
        payments.at[payments.index[1], "currency"] = "USD"


def inject_controlled_quality_issues(
    tables: Tables,
    seed: int,
) -> Tables:
    """Return copies with a small, stable set of documented defect classes."""
    dirty = _copy_tables(tables)
    rng = np.random.default_rng(seed + 991)
    injectors: tuple[Callable[[Tables], None], ...] = (
        lambda frames: _inject_nulls(frames, rng),
        _inject_duplicates,
        _inject_invalid_dates,
        _inject_invalid_values,
        _inject_text_variants,
        _inject_orphans_and_bad_keys,
        _inject_review_scores,
        _inject_invalid_return_date,
        _inject_monetary_formats,
    )
    for inject in injectors:
        inject(dirty)
    return dirty

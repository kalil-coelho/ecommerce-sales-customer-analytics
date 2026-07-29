"""Construção do modelo estrela a partir da camada Silver."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_datetime64_any_dtype, is_numeric_dtype

from ecommerce_analytics.exceptions import NoDataError


@dataclass(slots=True)
class StarModel:
    """Tabelas dimensionais e fatos no grão documentado."""

    dimensions: dict[str, pd.DataFrame]
    facts: dict[str, pd.DataFrame]

    @property
    def tables(self) -> dict[str, pd.DataFrame]:
        return {**self.dimensions, **self.facts}


def _keyed_dimension(
    frame: pd.DataFrame,
    *,
    business_key: str,
    surrogate_key: str,
    unknown: dict[str, object],
) -> pd.DataFrame:
    clean = frame.drop_duplicates(business_key).sort_values(business_key).reset_index(drop=True)
    unknown_business_key = unknown.get(business_key)
    if unknown_business_key is not None:
        clean = clean.loc[clean[business_key].ne(unknown_business_key)].reset_index(drop=True)
    clean.insert(0, surrogate_key, np.arange(1, len(clean) + 1, dtype="int64"))
    unknown_row: dict[str, object] = {}
    for column in clean.columns:
        dtype = clean[column].dtype
        if is_datetime64_any_dtype(dtype):
            unknown_row[column] = pd.NaT
        elif is_bool_dtype(dtype):
            unknown_row[column] = False
        elif is_numeric_dtype(dtype):
            unknown_row[column] = 0
        else:
            unknown_row[column] = "UNKNOWN"
    unknown_row.update(unknown)
    unknown_row[surrogate_key] = 0
    columns = {
        column: pd.array(
            [unknown_row[column], *clean[column].tolist()],
            dtype=clean[column].dtype,
        )
        for column in clean.columns
    }
    return pd.DataFrame(columns)


def _map_key(
    values: pd.Series,
    dimension: pd.DataFrame,
    *,
    business_key: str,
    surrogate_key: str,
) -> pd.Series:
    mapping = dimension.set_index(business_key)[surrogate_key]
    return values.map(mapping).fillna(0).astype("int64")


def _date_dimension(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    dates = pd.date_range(start.normalize(), end.normalize(), freq="D")
    frame = pd.DataFrame({"full_date": dates})
    frame.insert(0, "date_key", frame["full_date"].dt.strftime("%Y%m%d").astype("int64"))
    frame["year"] = frame["full_date"].dt.year
    frame["quarter"] = frame["full_date"].dt.quarter
    frame["month"] = frame["full_date"].dt.month
    frame["month_name"] = frame["full_date"].dt.month_name()
    frame["year_month"] = frame["full_date"].dt.to_period("M").astype(str)
    frame["week_of_year"] = frame["full_date"].dt.isocalendar().week.astype(int)
    frame["day_of_month"] = frame["full_date"].dt.day
    frame["day_of_week"] = frame["full_date"].dt.dayofweek + 1
    frame["is_weekend"] = frame["full_date"].dt.dayofweek >= 5
    return frame


def _prepare_dimensions(silver: Mapping[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    geography_source = silver["geography"].copy()
    dim_geography = _keyed_dimension(
        geography_source,
        business_key="state_code",
        surrogate_key="geography_key",
        unknown={
            "geography_id": "UNKNOWN",
            "state_code": "NA",
            "state_name": "Desconhecido",
            "region": "Desconhecida",
        },
    )

    categories = silver["categories"].copy()
    dim_category = _keyed_dimension(
        categories.loc[categories["category_id"] != "UNKNOWN"],
        business_key="category_id",
        surrogate_key="category_key",
        unknown={"category_id": "UNKNOWN", "category_name": "Sem categoria"},
    )

    customers = silver["customers"].copy()
    customers["geography_key"] = _map_key(
        customers["customer_state"],
        dim_geography,
        business_key="state_code",
        surrogate_key="geography_key",
    )
    dim_customer = _keyed_dimension(
        customers,
        business_key="customer_id",
        surrogate_key="customer_key",
        unknown={
            "customer_id": "UNKNOWN",
            "customer_city": "Desconhecida",
            "customer_state": "NA",
            "geography_key": 0,
        },
    )

    products = silver["products"].copy()
    products["category_key"] = _map_key(
        products["category_id"],
        dim_category,
        business_key="category_id",
        surrogate_key="category_key",
    )
    dim_product = _keyed_dimension(
        products,
        business_key="product_id",
        surrogate_key="product_key",
        unknown={
            "product_id": "UNKNOWN",
            "product_name": "Produto desconhecido",
            "category_id": "UNKNOWN",
            "category_key": 0,
        },
    )

    sellers = silver["sellers"].copy()
    sellers["geography_key"] = _map_key(
        sellers["seller_state"],
        dim_geography,
        business_key="state_code",
        surrogate_key="geography_key",
    )
    dim_seller = _keyed_dimension(
        sellers,
        business_key="seller_id",
        surrogate_key="seller_key",
        unknown={
            "seller_id": "UNKNOWN",
            "seller_city": "Desconhecida",
            "seller_state": "NA",
            "geography_key": 0,
        },
    )

    payment_types = pd.DataFrame(
        {"payment_type": sorted(silver["payments"]["payment_type"].dropna().unique())}
    )
    dim_payment_type = _keyed_dimension(
        payment_types,
        business_key="payment_type",
        surrogate_key="payment_type_key",
        unknown={"payment_type": "unknown"},
    )

    statuses = pd.DataFrame(
        {"order_status": sorted(silver["orders"]["order_status"].dropna().unique())}
    )
    dim_order_status = _keyed_dimension(
        statuses,
        business_key="order_status",
        surrogate_key="order_status_key",
        unknown={"order_status": "unknown"},
    )

    channels = pd.DataFrame(
        {
            "sales_channel": sorted(
                silver["orders"]
                .get(
                    "sales_channel",
                    pd.Series(["unknown"], dtype="string"),
                )
                .dropna()
                .unique()
            )
        }
    )
    dim_channel = _keyed_dimension(
        channels,
        business_key="sales_channel",
        surrogate_key="channel_key",
        unknown={"sales_channel": "unknown"},
    )

    orders = silver["orders"]
    date_values: list[pd.Timestamp] = []
    for column in (
        "purchase_timestamp",
        "approved_at",
        "shipped_at",
        "delivered_at",
        "estimated_delivery_date",
    ):
        if column in orders:
            values = orders[column].dropna()
            if not values.empty:
                date_values.extend([values.min(), values.max()])
    if "returns" in silver and "return_date" in silver["returns"]:
        values = silver["returns"]["return_date"].dropna()
        if not values.empty:
            date_values.extend([values.min(), values.max()])
    if not date_values:
        raise NoDataError(
            "Não há datas válidas para criar dim_date. Revise a geração ou a camada Silver."
        )
    dim_date = _date_dimension(min(date_values), max(date_values))

    return {
        "dim_customer": dim_customer,
        "dim_product": dim_product,
        "dim_category": dim_category,
        "dim_seller": dim_seller,
        "dim_date": dim_date,
        "dim_geography": dim_geography,
        "dim_payment_type": dim_payment_type,
        "dim_order_status": dim_order_status,
        "dim_channel": dim_channel,
    }


def _order_item_measures(items: pd.DataFrame) -> pd.DataFrame:
    result = items.copy()
    result["quantity"] = pd.to_numeric(result["quantity"], errors="coerce").fillna(0)
    for column in ("unit_price", "freight_value", "discount_value", "cost_value"):
        if column not in result:
            result[column] = 0.0
        result[column] = pd.to_numeric(result[column], errors="coerce").fillna(0.0)
    result["item_gross_value"] = result["quantity"] * result["unit_price"]
    result["item_discount_value"] = result["discount_value"]
    result["item_net_value"] = result["item_gross_value"] - result["item_discount_value"]
    result["item_cost_value"] = result["quantity"] * result["cost_value"]
    result["item_margin_value"] = result["item_net_value"] - result["item_cost_value"]
    return result


def _build_fact_order_items(
    silver: Mapping[str, pd.DataFrame],
    dimensions: Mapping[str, pd.DataFrame],
) -> pd.DataFrame:
    items = _order_item_measures(silver["order_items"])
    orders = silver["orders"].copy()
    if "coupon_discount" not in orders:
        orders["coupon_discount"] = 0.0
    orders = orders[
        [
            "order_id",
            "customer_id",
            "purchase_timestamp",
            "order_status",
            "coupon_discount",
        ]
    ]
    fact = items.merge(orders, on="order_id", how="left", validate="many_to_one")
    fact["coupon_discount"] = (
        pd.to_numeric(fact["coupon_discount"], errors="coerce").fillna(0.0).clip(lower=0.0)
    )
    order_item_net = fact.groupby("order_id")["item_net_value"].transform("sum")
    order_item_count = fact.groupby("order_id")["order_item_id"].transform("count").clip(lower=1)
    proportional_share = np.where(
        order_item_net > 0,
        fact["item_net_value"] / order_item_net,
        1.0 / order_item_count,
    )
    fact["item_coupon_discount"] = (fact["coupon_discount"] * proportional_share).clip(lower=0.0)
    fact["item_net_value"] = (fact["item_net_value"] - fact["item_coupon_discount"]).clip(lower=0.0)
    fact["item_margin_value"] = fact["item_net_value"] - fact["item_cost_value"]
    fact["customer_key"] = _map_key(
        fact["customer_id"],
        dimensions["dim_customer"],
        business_key="customer_id",
        surrogate_key="customer_key",
    )
    fact["product_key"] = _map_key(
        fact["product_id"],
        dimensions["dim_product"],
        business_key="product_id",
        surrogate_key="product_key",
    )
    fact["seller_key"] = _map_key(
        fact["seller_id"],
        dimensions["dim_seller"],
        business_key="seller_id",
        surrogate_key="seller_key",
    )
    fact["order_date_key"] = (
        fact["purchase_timestamp"].dt.strftime("%Y%m%d").astype("Int64").fillna(0).astype("int64")
    )
    fact["is_canceled"] = fact["order_status"].eq("canceled")
    for column in (
        "item_gross_value",
        "item_discount_value",
        "item_coupon_discount",
        "item_net_value",
        "item_cost_value",
        "item_margin_value",
    ):
        fact[column] = fact[column].where(~fact["is_canceled"], 0.0)
    completed_returns = silver["returns"].loc[silver["returns"]["return_status"].eq("completed")]
    return_agg = completed_returns.groupby(["order_id", "order_item_id"], as_index=False).agg(
        return_count=("return_id", "count"),
        returned_quantity=("return_quantity", "sum"),
        refund_amount=("refund_amount", "sum"),
    )
    fact = fact.merge(
        return_agg,
        on=["order_id", "order_item_id"],
        how="left",
        validate="one_to_one",
    )
    fact["return_count"] = fact["return_count"].fillna(0).astype("int64")
    fact["returned_quantity"] = (
        fact["returned_quantity"].fillna(0).clip(lower=0, upper=fact["quantity"])
    )
    fact["refund_amount"] = (
        fact["refund_amount"].fillna(0.0).clip(lower=0.0, upper=fact["item_net_value"])
    )
    retained_share = np.where(
        fact["quantity"] > 0,
        1.0 - fact["returned_quantity"] / fact["quantity"],
        0.0,
    )
    fact["recognized_revenue"] = (fact["item_net_value"] - fact["refund_amount"]).clip(lower=0.0)
    fact["recognized_cost_value"] = fact["item_cost_value"] * retained_share
    fact["recognized_margin_value"] = fact["recognized_revenue"] - fact["recognized_cost_value"]
    fact["has_return"] = fact["return_count"].gt(0)
    fact.insert(0, "order_item_key", np.arange(1, len(fact) + 1, dtype="int64"))
    return fact[
        [
            "order_item_key",
            "order_id",
            "order_item_id",
            "order_date_key",
            "customer_key",
            "product_key",
            "seller_key",
            "product_id",
            "seller_id",
            "quantity",
            "unit_price",
            "freight_value",
            "item_gross_value",
            "item_discount_value",
            "item_coupon_discount",
            "item_net_value",
            "item_cost_value",
            "item_margin_value",
            "return_count",
            "returned_quantity",
            "refund_amount",
            "recognized_revenue",
            "recognized_cost_value",
            "recognized_margin_value",
            "has_return",
            "is_canceled",
        ]
    ].copy()


def _build_fact_orders(
    silver: Mapping[str, pd.DataFrame],
    dimensions: Mapping[str, pd.DataFrame],
    fact_items: pd.DataFrame,
) -> pd.DataFrame:
    orders = silver["orders"].copy()
    item_agg = fact_items.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"),
        total_quantity=("quantity", "sum"),
        items_freight_value=("freight_value", "sum"),
        gross_revenue=("item_gross_value", "sum"),
        item_discount_value=("item_discount_value", "sum"),
        allocated_coupon_discount=("item_coupon_discount", "sum"),
        net_item_revenue=("item_net_value", "sum"),
        cost_value=("item_cost_value", "sum"),
        item_margin_value=("item_margin_value", "sum"),
        return_count=("return_count", "sum"),
        returned_quantity=("returned_quantity", "sum"),
        refund_amount=("refund_amount", "sum"),
        recognized_revenue=("recognized_revenue", "sum"),
        recognized_cost_value=("recognized_cost_value", "sum"),
        recognized_margin_value=("recognized_margin_value", "sum"),
    )
    fact = orders.merge(item_agg, on="order_id", how="left", validate="one_to_one")
    if "freight_value" not in fact:
        fact["freight_value"] = fact["items_freight_value"]
    else:
        fact["freight_value"] = pd.to_numeric(fact["freight_value"], errors="coerce").fillna(
            fact["items_freight_value"]
        )
    for column in (
        "item_count",
        "total_quantity",
        "freight_value",
        "gross_revenue",
        "item_discount_value",
        "allocated_coupon_discount",
        "net_item_revenue",
        "cost_value",
        "item_margin_value",
        "return_count",
        "returned_quantity",
        "refund_amount",
        "recognized_revenue",
        "recognized_cost_value",
        "recognized_margin_value",
    ):
        fact[column] = pd.to_numeric(fact[column], errors="coerce").fillna(0)
    if "coupon_discount" not in fact:
        fact["coupon_discount"] = 0.0
    fact["coupon_discount"] = pd.to_numeric(fact["coupon_discount"], errors="coerce").fillna(0.0)
    # O cupom já foi rateado proporcionalmente nos itens, preservando a reconciliação
    # entre os grãos pedido, produto e categoria.
    fact["net_revenue"] = fact["net_item_revenue"].clip(lower=0)
    fact["margin_value"] = fact["net_revenue"] - fact["cost_value"]
    fact["margin_pct"] = np.where(
        fact["net_revenue"] > 0,
        fact["margin_value"] / fact["net_revenue"],
        np.nan,
    )
    fact["order_total_value"] = fact["net_revenue"] + fact["freight_value"]
    fact["return_rate"] = np.where(
        fact["total_quantity"] > 0,
        fact["returned_quantity"] / fact["total_quantity"],
        0.0,
    )
    fact["has_return"] = fact["return_count"].gt(0)
    fact["is_canceled"] = fact["order_status"].eq("canceled")
    measures = [
        "gross_revenue",
        "net_revenue",
        "cost_value",
        "margin_value",
        "refund_amount",
        "recognized_revenue",
        "recognized_cost_value",
        "recognized_margin_value",
        "order_total_value",
    ]
    fact.loc[fact["is_canceled"], measures] = 0.0
    fact.loc[fact["is_canceled"], "margin_pct"] = np.nan
    fact["customer_key"] = _map_key(
        fact["customer_id"],
        dimensions["dim_customer"],
        business_key="customer_id",
        surrogate_key="customer_key",
    )
    fact["order_status_key"] = _map_key(
        fact["order_status"],
        dimensions["dim_order_status"],
        business_key="order_status",
        surrogate_key="order_status_key",
    )
    sales_channel = fact.get(
        "sales_channel",
        pd.Series("unknown", index=fact.index, dtype="string"),
    )
    fact["sales_channel"] = sales_channel.fillna("unknown")
    fact["channel_key"] = _map_key(
        fact["sales_channel"],
        dimensions["dim_channel"],
        business_key="sales_channel",
        surrogate_key="channel_key",
    )
    customer_geo = dimensions["dim_customer"].set_index("customer_key")["geography_key"]
    fact["geography_key"] = fact["customer_key"].map(customer_geo).fillna(0).astype("int64")
    fact["order_date_key"] = (
        fact["purchase_timestamp"].dt.strftime("%Y%m%d").astype("Int64").fillna(0).astype("int64")
    )
    for source, target in (
        ("approved_at", "approved_date_key"),
        ("shipped_at", "shipped_date_key"),
        ("delivered_at", "delivered_date_key"),
        ("estimated_delivery_date", "estimated_delivery_date_key"),
    ):
        fact[target] = (
            fact[source].dt.strftime("%Y%m%d").astype("Int64").fillna(0).astype("int64")
            if source in fact
            else 0
        )
    fact["delivery_days"] = (
        fact["delivered_at"] - fact["purchase_timestamp"]
    ).dt.total_seconds() / 86_400
    fact["delay_days"] = (
        fact["delivered_at"] - fact["estimated_delivery_date"]
    ).dt.total_seconds() / 86_400
    fact["delay_days"] = fact["delay_days"].clip(lower=0)
    fact["is_delivered"] = fact["delivered_at"].notna() | fact["order_status"].eq("delivered")
    fact["is_late"] = fact["is_delivered"] & fact["delay_days"].gt(0)
    fact["is_on_time"] = fact["is_delivered"] & ~fact["is_late"]
    fact["order_sequence"] = (
        fact.sort_values(["customer_id", "purchase_timestamp", "order_id"])
        .groupby("customer_id")
        .cumcount()
        + 1
    )
    fact["customer_order_type"] = np.where(fact["order_sequence"].eq(1), "new", "recurring")
    fact.insert(0, "order_key", np.arange(1, len(fact) + 1, dtype="int64"))
    columns = [
        "order_key",
        "order_id",
        "customer_id",
        "customer_key",
        "geography_key",
        "order_status_key",
        "order_status",
        "channel_key",
        "sales_channel",
        "order_date_key",
        "approved_date_key",
        "shipped_date_key",
        "delivered_date_key",
        "estimated_delivery_date_key",
        "purchase_timestamp",
        "approved_at",
        "shipped_at",
        "delivered_at",
        "estimated_delivery_date",
        "item_count",
        "total_quantity",
        "freight_value",
        "gross_revenue",
        "item_discount_value",
        "coupon_discount",
        "net_revenue",
        "cost_value",
        "margin_value",
        "margin_pct",
        "return_count",
        "returned_quantity",
        "refund_amount",
        "recognized_revenue",
        "recognized_cost_value",
        "recognized_margin_value",
        "return_rate",
        "has_return",
        "order_total_value",
        "delivery_days",
        "delay_days",
        "is_delivered",
        "is_on_time",
        "is_late",
        "is_canceled",
        "order_sequence",
        "customer_order_type",
    ]
    return fact[[column for column in columns if column in fact]].copy()


def _build_fact_payments(
    silver: Mapping[str, pd.DataFrame],
    dimensions: Mapping[str, pd.DataFrame],
    fact_orders: pd.DataFrame,
) -> pd.DataFrame:
    payments = silver["payments"].copy()
    orders = fact_orders[["order_id", "order_key", "customer_key", "order_date_key"]]
    fact = payments.merge(orders, on="order_id", how="left", validate="many_to_one")
    fact["payment_type_key"] = _map_key(
        fact["payment_type"],
        dimensions["dim_payment_type"],
        business_key="payment_type",
        surrogate_key="payment_type_key",
    )
    fact.insert(0, "payment_key", np.arange(1, len(fact) + 1, dtype="int64"))
    return fact[
        [
            "payment_key",
            "payment_id",
            "order_id",
            "order_key",
            "customer_key",
            "order_date_key",
            "payment_type_key",
            "payment_type",
            "installments",
            "payment_value",
        ]
    ].copy()


def _build_fact_reviews(
    silver: Mapping[str, pd.DataFrame],
    fact_orders: pd.DataFrame,
) -> pd.DataFrame:
    reviews = silver["reviews"].copy()
    orders = fact_orders[["order_id", "order_key", "customer_key", "order_date_key", "is_late"]]
    fact = reviews.merge(orders, on="order_id", how="left", validate="many_to_one")
    if "review_created_at" in fact:
        fact["review_date_key"] = (
            fact["review_created_at"]
            .dt.strftime("%Y%m%d")
            .astype("Int64")
            .fillna(0)
            .astype("int64")
        )
    else:
        fact["review_date_key"] = fact["order_date_key"]
    fact["is_negative_review"] = fact["review_score"].le(2)
    fact.insert(0, "review_key", np.arange(1, len(fact) + 1, dtype="int64"))
    columns = [
        "review_key",
        "review_id",
        "order_id",
        "order_key",
        "customer_key",
        "order_date_key",
        "review_date_key",
        "review_created_at",
        "review_score",
        "is_negative_review",
        "is_late",
    ]
    return fact[[column for column in columns if column in fact]].copy()


def _build_fact_returns(
    silver: Mapping[str, pd.DataFrame],
    fact_orders: pd.DataFrame,
    fact_items: pd.DataFrame,
) -> pd.DataFrame:
    returns = silver["returns"].copy()
    order_columns = fact_orders[["order_id", "order_key", "customer_key", "order_date_key"]]
    item_columns = fact_items[
        [
            "order_id",
            "order_item_id",
            "order_item_key",
            "product_key",
            "seller_key",
        ]
    ]
    fact = returns.merge(
        order_columns,
        on="order_id",
        how="left",
        validate="many_to_one",
    ).merge(
        item_columns,
        on=["order_id", "order_item_id"],
        how="left",
        validate="many_to_one",
    )
    fact["return_date_key"] = (
        fact["return_date"].dt.strftime("%Y%m%d").astype("Int64").fillna(0).astype("int64")
    )
    fact["is_completed_return"] = fact["return_status"].eq("completed")
    fact["recognized_refund_amount"] = fact["refund_amount"].where(fact["is_completed_return"], 0.0)
    fact.insert(0, "return_key", np.arange(1, len(fact) + 1, dtype="int64"))
    return fact[
        [
            "return_key",
            "return_id",
            "order_id",
            "order_key",
            "order_item_id",
            "order_item_key",
            "customer_key",
            "product_key",
            "seller_key",
            "order_date_key",
            "return_date_key",
            "return_date",
            "return_reason",
            "return_status",
            "return_quantity",
            "refund_amount",
            "recognized_refund_amount",
            "is_completed_return",
        ]
    ].copy()


def build_star_model(silver: Mapping[str, pd.DataFrame]) -> StarModel:
    """Cria dimensões conformadas e fatos com medidas reconciliáveis."""
    dimensions = _prepare_dimensions(silver)
    fact_items = _build_fact_order_items(silver, dimensions)
    fact_orders = _build_fact_orders(silver, dimensions, fact_items)
    order_key_map = fact_orders.set_index("order_id")["order_key"]
    fact_items.insert(
        2,
        "order_key",
        fact_items["order_id"].map(order_key_map).fillna(0).astype("int64"),
    )
    fact_payments = _build_fact_payments(silver, dimensions, fact_orders)
    fact_reviews = _build_fact_reviews(silver, fact_orders)
    fact_returns = _build_fact_returns(silver, fact_orders, fact_items)
    empty_pipeline = pd.DataFrame(
        columns=[
            "pipeline_run_key",
            "run_id",
            "started_at",
            "finished_at",
            "duration_seconds",
            "status",
            "rows_processed",
            "rows_rejected",
            "quality_rules",
            "quality_approval_rate",
        ]
    )
    empty_quality = pd.DataFrame(
        columns=[
            "data_quality_key",
            "rule_id",
            "rule_name",
            "description",
            "table_name",
            "column_name",
            "severity",
            "occurrence_count",
            "affected_pct",
            "status",
            "run_at",
            "examples",
            "run_id",
        ]
    )
    return StarModel(
        dimensions=dimensions,
        facts={
            "fact_orders": fact_orders,
            "fact_order_items": fact_items,
            "fact_payments": fact_payments,
            "fact_reviews": fact_reviews,
            "fact_returns": fact_returns,
            "fact_pipeline_runs": empty_pipeline,
            "fact_data_quality": empty_quality,
        },
    )


def add_audit_facts(
    model: StarModel,
    pipeline_runs: pd.DataFrame,
    quality_results: pd.DataFrame,
) -> StarModel:
    """Acopla os fatos de execução e qualidade ao modelo."""
    runs = pipeline_runs.copy().reset_index(drop=True)
    runs = runs.drop(columns=["pipeline_run_key"], errors="ignore")
    runs.insert(0, "pipeline_run_key", np.arange(1, len(runs) + 1, dtype="int64"))
    quality = quality_results.copy().reset_index(drop=True)
    quality = quality.drop(columns=["data_quality_key"], errors="ignore")
    quality.insert(0, "data_quality_key", np.arange(1, len(quality) + 1, dtype="int64"))
    if "run_id" not in quality:
        quality["run_id"] = runs["run_id"].iloc[-1] if not runs.empty else pd.NA
    model.facts["fact_pipeline_runs"] = runs
    model.facts["fact_data_quality"] = quality
    return model

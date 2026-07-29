"""KPIs Gold calculados uma única vez e reutilizados por SQL/dashboard."""

from __future__ import annotations

import numpy as np
import pandas as pd


def build_monthly_kpis(
    fact_orders: pd.DataFrame,
    fact_reviews: pd.DataFrame,
) -> pd.DataFrame:
    orders = fact_orders.copy()
    orders["year_month"] = orders["purchase_timestamp"].dt.to_period("M").astype(str)
    valid = orders.loc[~orders["is_canceled"]].copy()
    monthly = valid.groupby("year_month", as_index=False).agg(
        gross_revenue=("gross_revenue", "sum"),
        net_revenue=("net_revenue", "sum"),
        recognized_revenue=("recognized_revenue", "sum"),
        cost_value=("cost_value", "sum"),
        margin_value=("margin_value", "sum"),
        recognized_cost_value=("recognized_cost_value", "sum"),
        recognized_margin_value=("recognized_margin_value", "sum"),
        refunds=("refund_amount", "sum"),
        returned_units=("returned_quantity", "sum"),
        returned_orders=("has_return", "sum"),
        orders=("order_id", "nunique"),
        items=("total_quantity", "sum"),
        unique_customers=("customer_id", "nunique"),
        new_customers=("customer_order_type", lambda values: int((values == "new").sum())),
        recurring_orders=(
            "customer_order_type",
            lambda values: int((values == "recurring").sum()),
        ),
        average_delivery_days=("delivery_days", "mean"),
        on_time_orders=("is_on_time", "sum"),
        delivered_orders=("is_delivered", "sum"),
        late_orders=("is_late", "sum"),
        average_delay_days=("delay_days", "mean"),
        freight_value=("freight_value", "sum"),
    )
    canceled = orders.groupby("year_month", as_index=False).agg(
        total_created_orders=("order_id", "nunique"),
        canceled_orders=("is_canceled", "sum"),
    )
    monthly = monthly.merge(canceled, on="year_month", how="outer").fillna(0)
    monthly["average_ticket"] = np.where(
        monthly["orders"] > 0, monthly["net_revenue"] / monthly["orders"], 0
    )
    monthly["average_item_value"] = np.where(
        monthly["items"] > 0, monthly["net_revenue"] / monthly["items"], 0
    )
    monthly["margin_pct"] = np.where(
        monthly["net_revenue"] > 0,
        monthly["margin_value"] / monthly["net_revenue"],
        np.nan,
    )
    monthly["recognized_margin_pct"] = np.where(
        monthly["recognized_revenue"] > 0,
        monthly["recognized_margin_value"] / monthly["recognized_revenue"],
        np.nan,
    )
    monthly["return_rate"] = np.where(
        monthly["items"] > 0,
        monthly["returned_units"] / monthly["items"],
        np.nan,
    )
    monthly["refund_rate"] = np.where(
        monthly["net_revenue"] > 0,
        monthly["refunds"] / monthly["net_revenue"],
        np.nan,
    )
    monthly["monthly_growth"] = monthly["net_revenue"].pct_change()
    monthly["annualized_growth"] = ((1 + monthly["monthly_growth"]).pow(12) - 1).where(
        monthly["monthly_growth"] > -1
    )
    monthly["cumulative_revenue"] = monthly["net_revenue"].cumsum()
    monthly["on_time_rate"] = np.where(
        monthly["delivered_orders"] > 0,
        monthly["on_time_orders"] / monthly["delivered_orders"],
        np.nan,
    )
    monthly["late_rate"] = np.where(
        monthly["delivered_orders"] > 0,
        monthly["late_orders"] / monthly["delivered_orders"],
        np.nan,
    )
    monthly["cancellation_rate"] = np.where(
        monthly["total_created_orders"] > 0,
        monthly["canceled_orders"] / monthly["total_created_orders"],
        np.nan,
    )
    monthly["freight_pct_of_revenue"] = np.where(
        monthly["net_revenue"] > 0,
        monthly["freight_value"] / monthly["net_revenue"],
        np.nan,
    )
    if not fact_reviews.empty:
        review_orders = fact_reviews.merge(
            orders[["order_id", "year_month"]], on="order_id", how="left"
        )
        reviews = review_orders.groupby("year_month", as_index=False).agg(
            average_review=("review_score", "mean"),
            negative_review_rate=("is_negative_review", "mean"),
            reviewed_orders=("order_id", "nunique"),
        )
        monthly = monthly.merge(reviews, on="year_month", how="left")
    return monthly.sort_values("year_month").reset_index(drop=True)


def build_sales_snapshot(
    fact_orders: pd.DataFrame,
    fact_reviews: pd.DataFrame,
    customer_summary: pd.DataFrame,
) -> pd.DataFrame:
    valid = fact_orders.loc[~fact_orders["is_canceled"]]
    delivered = fact_orders.loc[fact_orders["is_delivered"]]
    values = {
        "gross_revenue": valid["gross_revenue"].sum(),
        "net_revenue": valid["net_revenue"].sum(),
        "recognized_revenue": valid["recognized_revenue"].sum(),
        "cost_value": valid["cost_value"].sum(),
        "margin_value": valid["margin_value"].sum(),
        "recognized_cost_value": valid["recognized_cost_value"].sum(),
        "recognized_margin_value": valid["recognized_margin_value"].sum(),
        "refund_amount": valid["refund_amount"].sum(),
        "margin_pct": (
            valid["margin_value"].sum() / valid["net_revenue"].sum()
            if valid["net_revenue"].sum()
            else np.nan
        ),
        "recognized_margin_pct": (
            valid["recognized_margin_value"].sum() / valid["recognized_revenue"].sum()
            if valid["recognized_revenue"].sum()
            else np.nan
        ),
        "orders": valid["order_id"].nunique(),
        "items": valid["total_quantity"].sum(),
        "returned_units": valid["returned_quantity"].sum(),
        "returned_orders": int(valid["has_return"].sum()),
        "return_rate": (
            valid["returned_quantity"].sum() / valid["total_quantity"].sum()
            if valid["total_quantity"].sum()
            else np.nan
        ),
        "refund_rate": (
            valid["refund_amount"].sum() / valid["net_revenue"].sum()
            if valid["net_revenue"].sum()
            else np.nan
        ),
        "average_ticket": valid["net_revenue"].mean(),
        "unique_customers": valid["customer_id"].nunique(),
        "repeat_customers": int(customer_summary["is_repeat_customer"].sum()),
        "repeat_rate": customer_summary["is_repeat_customer"].mean(),
        "average_delivery_days": delivered["delivery_days"].mean(),
        "on_time_rate": delivered["is_on_time"].mean(),
        "late_rate": delivered["is_late"].mean(),
        "cancellation_rate": fact_orders["is_canceled"].mean(),
        "average_freight": fact_orders["freight_value"].mean(),
        "average_review": fact_reviews["review_score"].mean(),
        "negative_review_rate": fact_reviews["is_negative_review"].mean(),
    }
    return pd.DataFrame([values])

"""Segmentações e análises de clientes, produtos e operação."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


def _quantile_score(series: pd.Series, bins: int, *, reverse: bool = False) -> pd.Series:
    """Pontua 1..bins com fallback determinístico para distribuições empatadas."""
    if series.empty:
        return pd.Series(dtype="int64")
    percentile = series.rank(method="average", pct=True)
    scores = np.ceil(percentile * bins).clip(1, bins).astype(int)
    return (bins + 1 - scores) if reverse else scores


def _segment_rfm(row: pd.Series) -> str:
    r, f, m = int(row["r_score"]), int(row["f_score"]), int(row["m_score"])
    if r >= 4 and f >= 4 and m >= 4:
        return "Campeões"
    if r >= 3 and f >= 4:
        return "Clientes fiéis"
    if r >= 4 and f in (2, 3):
        return "Potenciais fiéis"
    if r == 5 and f == 1:
        return "Novos clientes"
    if r >= 4 and f <= 2:
        return "Promissores"
    if r in (2, 3) and f >= 3:
        return "Precisam de atenção"
    if r <= 2 and f >= 3:
        return "Em risco"
    if r == 2 and f <= 2:
        return "Hibernando"
    return "Perdidos"


def build_rfm(
    fact_orders: pd.DataFrame,
    dim_customer: pd.DataFrame,
    *,
    bins: int = 5,
    reference_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Calcula RFM com recência inversa e frequência/valor crescentes."""
    valid = fact_orders.loc[~fact_orders["is_canceled"]].copy()
    if valid.empty:
        return pd.DataFrame()
    revenue_column = "recognized_revenue" if "recognized_revenue" in valid else "net_revenue"
    anchor = (
        reference_date
        if reference_date is not None
        else pd.Timestamp(valid["purchase_timestamp"].max()).normalize() + pd.Timedelta(1, unit="D")
    )
    grouped = valid.groupby(["customer_key", "customer_id"], as_index=False).agg(
        last_purchase=("purchase_timestamp", "max"),
        frequency=("order_id", "nunique"),
        monetary_value=(revenue_column, "sum"),
        average_ticket=(revenue_column, "mean"),
    )
    grouped["recency_days"] = (anchor - grouped["last_purchase"]).dt.days
    grouped["r_score"] = _quantile_score(grouped["recency_days"], bins, reverse=True)
    grouped["f_score"] = _quantile_score(grouped["frequency"], bins)
    grouped["m_score"] = _quantile_score(grouped["monetary_value"], bins)
    grouped["rfm_score"] = (
        grouped["r_score"].astype(str)
        + grouped["f_score"].astype(str)
        + grouped["m_score"].astype(str)
    )
    grouped["rfm_segment"] = grouped.apply(_segment_rfm, axis=1)
    customer_columns = [
        column
        for column in ("customer_key", "customer_state", "customer_city", "geography_key")
        if column in dim_customer
    ]
    grouped = grouped.merge(
        dim_customer[customer_columns],
        on="customer_key",
        how="left",
        validate="one_to_one",
    )
    grouped["reference_date"] = anchor
    return grouped.sort_values(["monetary_value", "frequency"], ascending=False).reset_index(
        drop=True
    )


def build_customer_summary(
    fact_orders: pd.DataFrame,
    rfm: pd.DataFrame,
) -> pd.DataFrame:
    """Resumo histórico por cliente, incluindo recompra e LTV demonstrativo."""
    valid = fact_orders.loc[~fact_orders["is_canceled"]].copy()
    revenue_column = "recognized_revenue" if "recognized_revenue" in valid else "net_revenue"
    margin_column = (
        "recognized_margin_value" if "recognized_margin_value" in valid else "margin_value"
    )
    summary = valid.groupby(["customer_key", "customer_id"], as_index=False).agg(
        first_purchase=("purchase_timestamp", "min"),
        last_purchase=("purchase_timestamp", "max"),
        orders=("order_id", "nunique"),
        historical_revenue=(revenue_column, "sum"),
        historical_margin=(margin_column, "sum"),
        average_ticket=(revenue_column, "mean"),
    )
    ordered = valid.sort_values(["customer_key", "purchase_timestamp"])
    ordered["previous_purchase"] = ordered.groupby("customer_key")["purchase_timestamp"].shift()
    ordered["days_between"] = (ordered["purchase_timestamp"] - ordered["previous_purchase"]).dt.days
    intervals = ordered.groupby("customer_key")["days_between"].mean()
    summary["average_days_between_purchases"] = summary["customer_key"].map(intervals)
    summary["is_repeat_customer"] = summary["orders"] > 1
    summary["historical_ltv_demo"] = summary["historical_revenue"]
    if not rfm.empty:
        summary = summary.merge(
            rfm[
                [
                    "customer_key",
                    "recency_days",
                    "frequency",
                    "monetary_value",
                    "r_score",
                    "f_score",
                    "m_score",
                    "rfm_segment",
                ]
            ],
            on="customer_key",
            how="left",
            validate="one_to_one",
        )
    return summary


def build_cohort_retention(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Retenção mensal em grade observável, sem confundir zero com mês futuro."""
    valid = fact_orders.loc[~fact_orders["is_canceled"]].copy()
    if valid.empty:
        return pd.DataFrame()
    valid = valid.drop_duplicates(subset=["order_id"], keep="first")
    revenue_column = "recognized_revenue" if "recognized_revenue" in valid else "net_revenue"
    valid["activity_month"] = valid["purchase_timestamp"].dt.to_period("M").dt.to_timestamp()
    first_month = valid.groupby("customer_key")["activity_month"].min()
    valid["cohort_month"] = valid["customer_key"].map(first_month)
    valid["cohort_index"] = (
        (valid["activity_month"].dt.year - valid["cohort_month"].dt.year) * 12
        + valid["activity_month"].dt.month
        - valid["cohort_month"].dt.month
    )
    cohort_size = (
        valid.loc[valid["cohort_index"].eq(0)].groupby("cohort_month")["customer_key"].nunique()
    )
    observed = valid.groupby(["cohort_month", "cohort_index"], as_index=False).agg(
        active_customers=("customer_key", "nunique"),
        cohort_revenue=(revenue_column, "sum"),
        cohort_orders=("order_id", "nunique"),
    )
    latest_timestamp = valid["purchase_timestamp"].max()
    latest_month = latest_timestamp.to_period("M").to_timestamp()
    grid_rows = [
        {"cohort_month": cohort_month, "cohort_index": cohort_index}
        for cohort_month in cohort_size.index
        for cohort_index in range(
            (latest_month.year - cohort_month.year) * 12
            + latest_month.month
            - cohort_month.month
            + 1
        )
    ]
    grouped = pd.DataFrame(grid_rows).merge(
        observed,
        on=["cohort_month", "cohort_index"],
        how="left",
        validate="one_to_one",
    )
    grouped[["active_customers", "cohort_orders"]] = (
        grouped[["active_customers", "cohort_orders"]].fillna(0).astype(int)
    )
    grouped["cohort_revenue"] = grouped["cohort_revenue"].fillna(0.0)
    grouped["cohort_size"] = grouped["cohort_month"].map(cohort_size).astype(int)
    grouped["retention_rate"] = grouped["active_customers"] / grouped["cohort_size"]
    ever_returned = (
        valid.loc[valid["cohort_index"] > 0]
        .groupby(["cohort_month", "cohort_index"])["customer_key"]
        .unique()
    )
    cumulative_rows: list[dict[str, object]] = []
    for cohort_month, cohort_frame in grouped.groupby("cohort_month"):
        seen: set[int] = set()
        for cohort_index in sorted(cohort_frame["cohort_index"].unique()):
            if (cohort_month, cohort_index) in ever_returned.index:
                seen.update(ever_returned.loc[(cohort_month, cohort_index)].tolist())
            cumulative_rows.append(
                {
                    "cohort_month": cohort_month,
                    "cohort_index": cohort_index,
                    "cumulative_returned_customers": len(seen),
                }
            )
    cumulative = pd.DataFrame(cumulative_rows)
    grouped = grouped.merge(cumulative, on=["cohort_month", "cohort_index"], how="left")
    grouped["cumulative_return_rate"] = (
        grouped["cumulative_returned_customers"] / grouped["cohort_size"]
    )
    observed_month = pd.Series(
        [
            cohort_month + pd.DateOffset(months=int(cohort_index))
            for cohort_month, cohort_index in zip(
                grouped["cohort_month"], grouped["cohort_index"], strict=True
            )
        ],
        index=grouped.index,
    )
    latest_month_is_complete = latest_timestamp.normalize() == (
        latest_timestamp.normalize() + pd.offsets.MonthEnd(0)
    )
    grouped["is_incomplete_month"] = observed_month.eq(latest_month) & (
        not latest_month_is_complete
    )
    return grouped.sort_values(["cohort_month", "cohort_index"]).reset_index(drop=True)


def build_abc(
    frame: pd.DataFrame,
    *,
    entity_columns: list[str],
    revenue_column: str,
    a_limit: float = 0.80,
    b_limit: float = 0.95,
) -> pd.DataFrame:
    """Classifica contribuição acumulada; limites são parâmetros do projeto."""
    grouped = (
        frame.groupby(entity_columns, dropna=False, as_index=False)[revenue_column]
        .sum()
        .rename(columns={revenue_column: "revenue"})
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    total = grouped["revenue"].sum()
    grouped["revenue_share"] = grouped["revenue"] / total if total else 0.0
    grouped["cumulative_revenue_share"] = grouped["revenue_share"].cumsum()
    previous_share = grouped["cumulative_revenue_share"] - grouped["revenue_share"]
    grouped["abc_class"] = np.select(
        [previous_share < a_limit, previous_share < b_limit],
        ["A", "B"],
        default="C",
    )
    grouped["abc_a_limit"] = a_limit
    grouped["abc_b_limit"] = b_limit
    return grouped


def build_abc_tables(
    fact_orders: pd.DataFrame,
    fact_items: pd.DataFrame,
    dimensions: Mapping[str, pd.DataFrame],
    *,
    a_limit: float = 0.80,
    b_limit: float = 0.95,
) -> dict[str, pd.DataFrame]:
    product_items = fact_items.merge(
        dimensions["dim_product"][["product_key", "product_id", "category_key"]],
        on=["product_key", "product_id"],
        how="left",
        validate="many_to_one",
    )
    category_items = product_items.merge(
        dimensions["dim_category"][["category_key", "category_id", "category_name"]],
        on="category_key",
        how="left",
        validate="many_to_one",
    )
    item_revenue_column = (
        "recognized_revenue" if "recognized_revenue" in fact_items else "item_net_value"
    )
    order_revenue_column = (
        "recognized_revenue" if "recognized_revenue" in fact_orders else "net_revenue"
    )
    return {
        "gold_abc_products": build_abc(
            product_items,
            entity_columns=["product_key", "product_id"],
            revenue_column=item_revenue_column,
            a_limit=a_limit,
            b_limit=b_limit,
        ),
        "gold_abc_categories": build_abc(
            category_items,
            entity_columns=["category_key", "category_id", "category_name"],
            revenue_column=item_revenue_column,
            a_limit=a_limit,
            b_limit=b_limit,
        ),
        "gold_abc_customers": build_abc(
            fact_orders,
            entity_columns=["customer_key", "customer_id"],
            revenue_column=order_revenue_column,
            a_limit=a_limit,
            b_limit=b_limit,
        ),
    }


def build_operational_funnel(
    fact_orders: pd.DataFrame,
    fact_items: pd.DataFrame,
    fact_payments: pd.DataFrame,
    fact_reviews: pd.DataFrame,
    dimensions: Mapping[str, pd.DataFrame],
) -> pd.DataFrame:
    """Funil no grão mês x categoria x geografia x etapa."""
    orders = fact_orders.copy()
    orders["year_month"] = orders["purchase_timestamp"].dt.to_period("M").astype(str)
    order_categories = (
        fact_items.merge(
            dimensions["dim_product"][["product_key", "category_key"]],
            on="product_key",
            how="left",
            validate="many_to_one",
        )
        .sort_values(["order_id", "item_net_value"], ascending=[True, False])
        .drop_duplicates("order_id")[["order_id", "category_key"]]
    )
    base = orders.merge(order_categories, on="order_id", how="left")
    if "review_created_at" in fact_reviews:
        review_times = (
            fact_reviews.groupby("order_id", as_index=False)["review_created_at"]
            .min()
            .rename(columns={"review_created_at": "reviewed_at"})
        )
    else:
        review_times = fact_reviews.groupby("order_id", as_index=False)["review_date_key"].min()
        review_times["reviewed_at"] = pd.to_datetime(
            review_times["review_date_key"].astype("Int64").astype("string"),
            format="%Y%m%d",
            errors="coerce",
        )
        review_times = review_times[["order_id", "reviewed_at"]]
    base = base.merge(review_times, on="order_id", how="left", validate="one_to_one")
    base["category_key"] = base["category_key"].fillna(0).astype(int)
    paid_orders = set(fact_payments["order_id"].dropna())
    valid_reviews = (
        fact_reviews.loc[fact_reviews["review_score"].notna()]
        if "review_score" in fact_reviews
        else fact_reviews
    )
    reviewed_orders = set(valid_reviews["order_id"].dropna())
    base["stage_created"] = True
    base["stage_paid"] = base["order_id"].isin(paid_orders) | base["approved_at"].notna()
    base["stage_shipped"] = base["stage_paid"] & base["shipped_at"].notna()
    base["stage_delivered"] = base["stage_shipped"] & base["delivered_at"].notna()
    base["stage_reviewed"] = base["stage_delivered"] & base["order_id"].isin(reviewed_orders)
    stage_specs = [
        (1, "Pedido criado", "stage_created", "purchase_timestamp", None),
        (2, "Pagamento aprovado", "stage_paid", "approved_at", "purchase_timestamp"),
        (3, "Enviado", "stage_shipped", "shipped_at", "approved_at"),
        (4, "Entregue", "stage_delivered", "delivered_at", "shipped_at"),
        (5, "Avaliado", "stage_reviewed", "reviewed_at", "delivered_at"),
    ]
    group_columns = ["year_month", "category_key", "geography_key"]
    rows: list[pd.DataFrame] = []
    previous: pd.DataFrame | None = None
    for order, name, flag, timestamp_column, previous_timestamp_column in stage_specs:
        reached = base.loc[base[flag]].copy()
        if previous_timestamp_column is None:
            reached["hours_from_previous"] = 0.0
        else:
            reached["hours_from_previous"] = (
                reached[timestamp_column] - reached[previous_timestamp_column]
            ).dt.total_seconds() / 3_600
            reached.loc[reached["hours_from_previous"] < 0, "hours_from_previous"] = np.nan
        current = reached.groupby(group_columns, as_index=False).agg(
            stage_count=("order_id", "nunique"),
            avg_hours_from_previous=("hours_from_previous", "mean"),
        )
        current["stage_order"] = order
        current["stage_name"] = name
        if previous is None:
            current["previous_stage_count"] = current["stage_count"]
        else:
            previous_values = previous[[*group_columns, "stage_count"]].rename(
                columns={"stage_count": "previous_stage_count"}
            )
            current = current.merge(previous_values, on=group_columns, how="outer")
            current["stage_count"] = current["stage_count"].fillna(0).astype(int)
            current["previous_stage_count"] = current["previous_stage_count"].fillna(0).astype(int)
            current["avg_hours_from_previous"] = current["avg_hours_from_previous"].astype(float)
            current["stage_order"] = order
            current["stage_name"] = name
        current["step_conversion_rate"] = np.where(
            current["previous_stage_count"] > 0,
            current["stage_count"] / current["previous_stage_count"],
            np.nan,
        )
        current["stage_loss_count"] = (
            current["previous_stage_count"] - current["stage_count"]
        ).clip(lower=0)
        rows.append(current)
        previous = current
    funnel = pd.concat(rows, ignore_index=True)
    category_lookup = dimensions["dim_category"][
        ["category_key", "category_name"]
    ].drop_duplicates()
    geography_lookup = dimensions["dim_geography"][
        ["geography_key", "state_name", "region"]
    ].drop_duplicates()
    return (
        funnel.merge(category_lookup, on="category_key", how="left")
        .merge(geography_lookup, on="geography_key", how="left")
        .sort_values([*group_columns, "stage_order"])
        .reset_index(drop=True)
    )

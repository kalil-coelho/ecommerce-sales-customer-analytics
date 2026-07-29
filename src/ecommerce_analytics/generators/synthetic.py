"""Deterministic synthetic data for the Brazilian e-commerce demonstration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .quality_issues import inject_controlled_quality_issues
from .settings import GeneratorSettings, resolve_raw_directory

TABLE_NAMES = (
    "customers",
    "orders",
    "order_items",
    "products",
    "categories",
    "sellers",
    "payments",
    "reviews",
    "returns",
    "geography",
)

_STATES = (
    ("AC", "Acre", "Norte"),
    ("AL", "Alagoas", "Nordeste"),
    ("AP", "Amapá", "Norte"),
    ("AM", "Amazonas", "Norte"),
    ("BA", "Bahia", "Nordeste"),
    ("CE", "Ceará", "Nordeste"),
    ("DF", "Distrito Federal", "Centro-Oeste"),
    ("ES", "Espírito Santo", "Sudeste"),
    ("GO", "Goiás", "Centro-Oeste"),
    ("MA", "Maranhão", "Nordeste"),
    ("MT", "Mato Grosso", "Centro-Oeste"),
    ("MS", "Mato Grosso do Sul", "Centro-Oeste"),
    ("MG", "Minas Gerais", "Sudeste"),
    ("PA", "Pará", "Norte"),
    ("PB", "Paraíba", "Nordeste"),
    ("PR", "Paraná", "Sul"),
    ("PE", "Pernambuco", "Nordeste"),
    ("PI", "Piauí", "Nordeste"),
    ("RJ", "Rio de Janeiro", "Sudeste"),
    ("RN", "Rio Grande do Norte", "Nordeste"),
    ("RS", "Rio Grande do Sul", "Sul"),
    ("RO", "Rondônia", "Norte"),
    ("RR", "Roraima", "Norte"),
    ("SC", "Santa Catarina", "Sul"),
    ("SP", "São Paulo", "Sudeste"),
    ("SE", "Sergipe", "Nordeste"),
    ("TO", "Tocantins", "Norte"),
)

_CATEGORY_ROWS = (
    ("Eletrônicos", "Tecnologia"),
    ("Casa e Decoração", "Casa"),
    ("Beleza e Saúde", "Cuidados pessoais"),
    ("Esporte e Lazer", "Estilo de vida"),
    ("Livros", "Cultura"),
    ("Brinquedos", "Infantil"),
    ("Informática", "Tecnologia"),
    ("Moda", "Vestuário"),
    ("Alimentos", "Consumo"),
    ("Bebês", "Infantil"),
    ("Ferramentas", "Casa"),
    ("Jardim", "Casa"),
    ("Papelaria", "Cultura"),
    ("Pet Shop", "Estilo de vida"),
    ("Automotivo", "Mobilidade"),
    ("Móveis", "Casa"),
    ("Telefonia", "Tecnologia"),
    ("Instrumentos Musicais", "Cultura"),
    ("Relógios", "Acessórios"),
    ("Cama, Mesa e Banho", "Casa"),
)

_DATE_COLUMNS: dict[str, tuple[str, ...]] = {
    "customers": ("created_at",),
    "orders": (
        "purchase_timestamp",
        "approved_at",
        "shipped_at",
        "delivered_at",
        "estimated_delivery_date",
    ),
    "sellers": ("onboarding_date",),
    "payments": ("payment_timestamp",),
    "reviews": ("review_created_at", "review_answered_at"),
    "returns": ("return_date",),
}

_PAYMENT_COLUMNS = (
    "payment_id",
    "order_id",
    "payment_sequence",
    "payment_type",
    "installments",
    "payment_value",
    "currency",
    "payment_status",
    "payment_timestamp",
)

_REVIEW_COLUMNS = (
    "review_id",
    "order_id",
    "review_score",
    "review_created_at",
    "review_answered_at",
    "review_comment",
)

_RETURN_COLUMNS = (
    "return_id",
    "order_id",
    "order_item_id",
    "return_date",
    "return_reason",
    "return_quantity",
    "refund_amount",
    "return_status",
)


def _identifier(prefix: str, number: int, width: int = 6) -> str:
    return f"{prefix}{number:0{width}d}"


def _date_to_text(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S")


def _format_dates(tables: dict[str, pd.DataFrame]) -> None:
    for table_name, columns in _DATE_COLUMNS.items():
        for column in columns:
            tables[table_name][column] = tables[table_name][column].map(_date_to_text)


def generate_geography(settings: GeneratorSettings) -> pd.DataFrame:
    """Create generic geographic clusters, never street-level addresses."""
    rows: list[dict[str, object]] = []
    for index in range(settings.geography_count):
        state, state_name, region = _STATES[index % len(_STATES)]
        cluster_number = index // len(_STATES) + 1
        rows.append(
            {
                "geography_id": _identifier("GEO", index + 1, 4),
                "city": f"Cidade Fictícia {state} {cluster_number:02d}",
                "state": state,
                "state_code": state,
                "state_name": state_name,
                "region": region,
                "geo_cluster_code": f"BR-{state}-F{cluster_number:02d}",
            }
        )
    return pd.DataFrame(rows)


def generate_categories(settings: GeneratorSettings) -> pd.DataFrame:
    """Create the configured number of synthetic merchandise categories."""
    rows: list[dict[str, object]] = []
    for index in range(settings.category_count):
        if index < len(_CATEGORY_ROWS):
            name, department = _CATEGORY_ROWS[index]
        else:
            name = f"Categoria Sintética {index + 1:02d}"
            department = "Outros"
        rows.append(
            {
                "category_id": _identifier("CAT", index + 1, 3),
                "category_name": name,
                "department": department,
                "is_active": True,
            }
        )
    return pd.DataFrame(rows)


def generate_products(
    settings: GeneratorSettings,
    categories: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create generic SKUs with prices and demonstrative costs."""
    category_ids = categories["category_id"].to_numpy()
    rows: list[dict[str, object]] = []
    for index in range(settings.product_count):
        base_price = float(np.clip(rng.lognormal(mean=4.25, sigma=0.78), 12.0, 2_500.0))
        cost_ratio = float(rng.uniform(0.42, 0.78))
        rows.append(
            {
                "product_id": _identifier("PRO", index + 1, 5),
                "sku": f"SKU-SINT-{index + 1:05d}",
                "product_name": f"Produto Sintético {index + 1:04d}",
                "category_id": str(rng.choice(category_ids)),
                "list_price": round(base_price, 2),
                "unit_price": round(base_price, 2),
                "unit_cost": round(base_price * cost_ratio, 2),
                "weight_g": int(rng.integers(100, 8_001)),
                "is_active": bool(rng.random() > 0.04),
            }
        )
    return pd.DataFrame(rows)


def generate_customers(
    settings: GeneratorSettings,
    geography: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create anonymous customer identifiers and acquisition attributes."""
    earliest_month = pd.Timestamp(settings.end_date).to_period("M") - (settings.history_months - 1)
    earliest_date = earliest_month.start_time
    channels = np.array(["organic", "paid_search", "social", "referral", "marketplace"])
    channel_probabilities = np.array([0.34, 0.25, 0.18, 0.13, 0.10])
    rows: list[dict[str, object]] = []
    for index in range(settings.customer_count):
        created_at = earliest_date - timedelta(days=int(rng.integers(1, 730)))
        geography_row = geography.iloc[int(rng.integers(0, len(geography)))]
        rows.append(
            {
                "customer_id": _identifier("CUS", index + 1),
                "customer_unique_id": _identifier("PES-SINT-", index + 1),
                "geography_id": str(geography_row["geography_id"]),
                "customer_city": str(geography_row["city"]),
                "customer_state": str(geography_row["state_code"]),
                "created_at": created_at,
                "acquisition_channel": str(rng.choice(channels, p=channel_probabilities)),
                "customer_status": "active" if rng.random() > 0.03 else "inactive",
            }
        )
    return pd.DataFrame(rows)


def generate_sellers(
    settings: GeneratorSettings,
    geography: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create generic sellers without company registration data."""
    earliest_month = pd.Timestamp(settings.end_date).to_period("M") - (settings.history_months - 1)
    rows: list[dict[str, object]] = []
    for index in range(settings.seller_count):
        onboarding = earliest_month.start_time - timedelta(days=int(rng.integers(30, 1_095)))
        geography_row = geography.iloc[int(rng.integers(0, len(geography)))]
        rows.append(
            {
                "seller_id": _identifier("VEN", index + 1, 4),
                "seller_name": f"Vendedor Sintético {index + 1:03d}",
                "geography_id": str(geography_row["geography_id"]),
                "seller_city": str(geography_row["city"]),
                "seller_state": str(geography_row["state_code"]),
                "onboarding_date": onboarding,
                "seller_status": "active" if rng.random() > 0.06 else "inactive",
            }
        )
    return pd.DataFrame(rows)


def _purchase_timestamps(
    settings: GeneratorSettings,
    rng: np.random.Generator,
) -> list[pd.Timestamp]:
    end_timestamp = pd.Timestamp(settings.end_date) + timedelta(hours=23, minutes=59)
    first_period = end_timestamp.to_period("M") - (settings.history_months - 1)
    timestamps: list[pd.Timestamp] = []
    for index in range(settings.order_count):
        period = first_period + (index % settings.history_months)
        month_start = period.start_time
        month_end = min(period.end_time, end_timestamp)
        available_seconds = max(1, int((month_end - month_start).total_seconds()))
        offset = int(rng.integers(0, available_seconds))
        timestamps.append(month_start + timedelta(seconds=offset))
    rng.shuffle(timestamps)
    return timestamps


def _customer_assignments(
    settings: GeneratorSettings,
    customers: pd.DataFrame,
    rng: np.random.Generator,
) -> np.ndarray:
    customer_ids = customers["customer_id"].to_numpy()
    covered = min(settings.order_count, settings.customer_count)
    assignments = list(customer_ids[:covered])
    remaining = settings.order_count - covered
    if remaining:
        weights = rng.pareto(2.2, size=settings.customer_count) + 0.25
        weights = weights / weights.sum()
        assignments.extend(rng.choice(customer_ids, size=remaining, p=weights).tolist())
    result = np.array(assignments, dtype=object)
    rng.shuffle(result)
    return result


def _order_dates(
    purchase_timestamp: pd.Timestamp,
    status: str,
    rng: np.random.Generator,
) -> dict[str, pd.Timestamp | None]:
    approved_at = purchase_timestamp + timedelta(hours=int(rng.integers(1, 49)))
    estimated_delivery = purchase_timestamp + timedelta(days=int(rng.integers(8, 19)))
    shipped_at: pd.Timestamp | None = None
    delivered_at: pd.Timestamp | None = None

    if status in {"shipped", "delivered"}:
        shipped_at = approved_at + timedelta(days=int(rng.integers(1, 5)))
    if status == "delivered" and shipped_at is not None:
        transit_days = int(rng.integers(2, 16))
        delivered_at = shipped_at + timedelta(days=transit_days)
    if status == "canceled" and rng.random() < 0.28:
        approved_at = None

    return {
        "approved_at": approved_at,
        "shipped_at": shipped_at,
        "delivered_at": delivered_at,
        "estimated_delivery_date": estimated_delivery,
    }


def generate_orders(
    settings: GeneratorSettings,
    customers: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create one row per order, before item-derived totals are attached."""
    statuses = np.array(["delivered", "canceled", "shipped", "processing", "approved"])
    probabilities = np.array([0.82, 0.07, 0.05, 0.04, 0.02])
    purchases = _purchase_timestamps(settings, rng)
    customer_ids = _customer_assignments(settings, customers, rng)
    rows: list[dict[str, object]] = []
    coupons = np.array(["CUPOM05", "CUPOM10", "CUPOM15"], dtype=object)
    sales_channels = np.array(["web", "mobile_app", "marketplace", "social_commerce"])
    sales_channel_probabilities = np.array([0.44, 0.31, 0.19, 0.06])

    for index, purchase_timestamp in enumerate(purchases):
        status = str(rng.choice(statuses, p=probabilities))
        dates = _order_dates(purchase_timestamp, status, rng)
        coupon_code = str(rng.choice(coupons)) if rng.random() < 0.18 else None
        rows.append(
            {
                "order_id": _identifier("PED", index + 1, 7),
                "customer_id": str(customer_ids[index]),
                "order_status": status,
                "sales_channel": str(rng.choice(sales_channels, p=sales_channel_probabilities)),
                "purchase_timestamp": purchase_timestamp,
                **dates,
                "coupon_code": coupon_code,
                "coupon_discount": 0.0,
                "gross_amount": 0.0,
                "discount_amount": 0.0,
                "freight_value": 0.0,
                "order_total": 0.0,
                "currency": "BRL",
            }
        )
    return pd.DataFrame(rows)


def _item_count(rng: np.random.Generator) -> int:
    return int(rng.choice(np.array([1, 2, 3, 4]), p=[0.68, 0.24, 0.07, 0.01]))


def generate_order_items(
    orders: pd.DataFrame,
    products: pd.DataFrame,
    sellers: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create one row per order line with synthetic revenue and cost measures."""
    product_rows = products.set_index("product_id").to_dict(orient="index")
    product_ids = products["product_id"].to_numpy()
    seller_ids = sellers["seller_id"].to_numpy()
    rows: list[dict[str, object]] = []
    line_number = 1

    for order_id in orders["order_id"]:
        for item_sequence in range(1, _item_count(rng) + 1):
            product_id = str(rng.choice(product_ids))
            product = product_rows[product_id]
            quantity = int(rng.choice(np.array([1, 2, 3, 4]), p=[0.79, 0.15, 0.05, 0.01]))
            list_price = float(product["unit_price"])
            unit_price = round(list_price * float(rng.uniform(0.94, 1.06)), 2)
            item_discount = 0.0
            if rng.random() < 0.16:
                item_discount = round(quantity * unit_price * float(rng.uniform(0.03, 0.18)), 2)
            freight = round(
                5.5 + float(product["weight_g"]) * 0.0024 + float(rng.uniform(0.0, 18.0)),
                2,
            )
            gross_value = round(quantity * unit_price, 2)
            rows.append(
                {
                    "order_item_id": _identifier("ITE", line_number, 8),
                    "order_id": order_id,
                    "item_sequence": item_sequence,
                    "product_id": product_id,
                    "seller_id": str(rng.choice(seller_ids)),
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "unit_cost": float(product["unit_cost"]),
                    "cost_value": float(product["unit_cost"]),
                    "discount_amount": item_discount,
                    "discount_value": item_discount,
                    "freight_value": freight,
                    "line_total": round(gross_value - item_discount, 2),
                    "line_cost": round(quantity * float(product["unit_cost"]), 2),
                }
            )
            line_number += 1
    return pd.DataFrame(rows)


def _coupon_discount(coupon_code: object, gross_amount: float) -> float:
    percentages = {"CUPOM05": 0.05, "CUPOM10": 0.10, "CUPOM15": 0.15}
    percentage = percentages.get(str(coupon_code), 0.0)
    return round(min(gross_amount * percentage, 120.0), 2)


def attach_order_totals(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate order-level amounts from the clean order lines."""
    items = order_items.assign(gross_line=order_items["quantity"] * order_items["unit_price"])
    totals = items.groupby("order_id", as_index=True).agg(
        gross_amount=("gross_line", "sum"),
        item_discount=("discount_amount", "sum"),
        freight_value=("freight_value", "sum"),
    )
    result = orders.copy(deep=True).set_index("order_id")
    result["gross_amount"] = totals["gross_amount"]
    coupon_discounts = np.array(
        [
            _coupon_discount(coupon, float(gross))
            for coupon, gross in zip(
                result["coupon_code"],
                result["gross_amount"],
                strict=True,
            )
        ]
    )
    result["coupon_discount"] = coupon_discounts.round(2)
    result["discount_amount"] = (totals["item_discount"].to_numpy() + coupon_discounts).round(2)
    result["freight_value"] = totals["freight_value"].round(2)
    result["gross_amount"] = result["gross_amount"].round(2)
    result["order_total"] = (
        (result["gross_amount"] - result["discount_amount"] + result["freight_value"])
        .clip(lower=0.0)
        .round(2)
    )
    return result.reset_index()


def _payment_installments(payment_type: str, rng: np.random.Generator) -> int:
    if payment_type != "credit_card":
        return 1
    return int(
        rng.choice(
            np.array([1, 2, 3, 4, 5, 6, 10, 12]),
            p=[0.25, 0.17, 0.16, 0.12, 0.08, 0.09, 0.08, 0.05],
        )
    )


def generate_payments(
    orders: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create payment transactions, intentionally leaving a few orders unpaid."""
    payment_types = np.array(["credit_card", "pix", "boleto", "debit_card", "voucher"])
    probabilities = np.array([0.55, 0.21, 0.13, 0.07, 0.04])
    missing_count = min(12, max(1, len(orders) // 1_000))
    missing_order_ids = set(
        rng.choice(orders["order_id"].to_numpy(), size=missing_count, replace=False)
    )
    rows: list[dict[str, object]] = []
    payment_number = 1

    for order in orders.itertuples(index=False):
        if order.order_id in missing_order_ids:
            continue
        transaction_count = 2 if rng.random() < 0.035 else 1
        first_share = float(rng.uniform(0.25, 0.75)) if transaction_count == 2 else 1.0
        values = (
            [round(float(order.order_total) * first_share, 2)]
            if transaction_count == 1
            else [
                round(float(order.order_total) * first_share, 2),
                round(float(order.order_total) * (1.0 - first_share), 2),
            ]
        )
        values[-1] = round(float(order.order_total) - sum(values[:-1]), 2)
        for sequence, value in enumerate(values, start=1):
            payment_type = str(rng.choice(payment_types, p=probabilities))
            payment_timestamp = order.approved_at
            if payment_timestamp is None or pd.isna(payment_timestamp):
                payment_timestamp = order.purchase_timestamp + timedelta(hours=2)
            rows.append(
                {
                    "payment_id": _identifier("PAG", payment_number, 8),
                    "order_id": order.order_id,
                    "payment_sequence": sequence,
                    "payment_type": payment_type,
                    "installments": _payment_installments(payment_type, rng),
                    "payment_value": value,
                    "currency": "BRL",
                    "payment_status": ("refunded" if order.order_status == "canceled" else "paid"),
                    "payment_timestamp": payment_timestamp,
                }
            )
            payment_number += 1
    return pd.DataFrame(rows, columns=_PAYMENT_COLUMNS)


def _review_score(
    delivered_at: pd.Timestamp,
    estimated_delivery: pd.Timestamp,
    rng: np.random.Generator,
) -> int:
    delay_days = (delivered_at - estimated_delivery).days
    if delay_days > 2:
        return int(rng.choice(np.array([1, 2, 3, 4, 5]), p=[0.34, 0.29, 0.20, 0.11, 0.06]))
    return int(rng.choice(np.array([1, 2, 3, 4, 5]), p=[0.03, 0.05, 0.13, 0.31, 0.48]))


def generate_reviews(
    orders: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create reviews for a stable sample of delivered orders."""
    delivered = orders.loc[orders["order_status"] == "delivered"]
    rows: list[dict[str, object]] = []
    review_number = 1
    for order in delivered.itertuples(index=False):
        if rng.random() > 0.77:
            continue
        review_created = order.delivered_at + timedelta(days=int(rng.integers(0, 15)))
        answered_at = review_created + timedelta(hours=int(rng.integers(1, 96)))
        score = _review_score(
            pd.Timestamp(order.delivered_at),
            pd.Timestamp(order.estimated_delivery_date),
            rng,
        )
        comment = (
            f"Comentário sintético de avaliação {review_number:06d}"
            if rng.random() < 0.42
            else None
        )
        rows.append(
            {
                "review_id": _identifier("AVA", review_number, 8),
                "order_id": order.order_id,
                "review_score": score,
                "review_created_at": review_created,
                "review_answered_at": answered_at,
                "review_comment": comment,
            }
        )
        review_number += 1
    return pd.DataFrame(rows, columns=_REVIEW_COLUMNS)


def generate_returns(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    categories: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Create item-level returns with category-specific synthetic propensities."""
    delivered = orders.loc[
        orders["order_status"].eq("delivered"),
        ["order_id", "delivered_at"],
    ]
    candidates = (
        order_items.merge(delivered, on="order_id", how="inner", validate="many_to_one")
        .merge(
            products[["product_id", "category_id"]],
            on="product_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            categories[["category_id", "category_name"]],
            on="category_id",
            how="left",
            validate="many_to_one",
        )
    )
    higher_return_categories = {"Moda", "Eletrônicos", "Telefonia"}
    lower_return_categories = {"Livros", "Alimentos"}
    reasons = np.array(
        [
            "arrependimento",
            "produto_danificado",
            "tamanho_inadequado",
            "item_incorreto",
            "qualidade_abaixo_do_esperado",
        ]
    )
    statuses = np.array(["completed", "pending", "rejected"])
    status_probabilities = np.array([0.82, 0.12, 0.06])
    rows: list[dict[str, object]] = []

    for item in candidates.itertuples(index=False):
        return_probability = 0.045
        if item.category_name in higher_return_categories:
            return_probability = 0.11
        elif item.category_name in lower_return_categories:
            return_probability = 0.02
        if rng.random() >= return_probability:
            continue
        return_quantity = int(rng.integers(1, int(item.quantity) + 1))
        refundable_line_value = float(item.line_total) * return_quantity / int(item.quantity)
        rows.append(
            {
                "return_id": _identifier("DEV", len(rows) + 1, 8),
                "order_id": item.order_id,
                "order_item_id": item.order_item_id,
                "return_date": pd.Timestamp(item.delivered_at)
                + timedelta(days=int(rng.integers(1, 31))),
                "return_reason": str(rng.choice(reasons)),
                "return_quantity": return_quantity,
                # Valor demonstrativo líquido de promoções/taxa de reposição.
                "refund_amount": round(refundable_line_value * 0.80, 2),
                "return_status": str(rng.choice(statuses, p=status_probabilities)),
            }
        )
    return pd.DataFrame(rows, columns=_RETURN_COLUMNS)


def generate_synthetic_tables(
    config: object | None = None,
) -> dict[str, pd.DataFrame]:
    """Generate all raw tables in memory.

    ``config`` may be a mapping, a dataclass, or any attribute-based settings
    object. Returned dataframes are independent and ordered by ``TABLE_NAMES``.
    """
    settings = (
        config if isinstance(config, GeneratorSettings) else GeneratorSettings.from_config(config)
    )
    settings.validate()
    rng = np.random.default_rng(settings.seed)

    geography = generate_geography(settings)
    categories = generate_categories(settings)
    products = generate_products(settings, categories, rng)
    customers = generate_customers(settings, geography, rng)
    sellers = generate_sellers(settings, geography, rng)
    orders = generate_orders(settings, customers, rng)
    order_items = generate_order_items(orders, products, sellers, rng)
    orders = attach_order_totals(orders, order_items)
    payments = generate_payments(orders, rng)
    reviews = generate_reviews(orders, rng)
    returns = generate_returns(orders, order_items, products, categories, rng)

    tables = {
        "customers": customers,
        "orders": orders,
        "order_items": order_items,
        "products": products,
        "categories": categories,
        "sellers": sellers,
        "payments": payments,
        "reviews": reviews,
        "returns": returns,
        "geography": geography,
    }
    _format_dates(tables)
    if settings.inject_quality_issues:
        tables = inject_controlled_quality_issues(tables, settings.seed)
    return {name: tables[name] for name in TABLE_NAMES}


def write_raw_csv(
    tables: Mapping[str, pd.DataFrame],
    output_dir: str | Path,
) -> dict[str, Path]:
    """Write one UTF-8 CSV per raw table and return their paths."""
    raw_directory = Path(output_dir)
    raw_directory.mkdir(parents=True, exist_ok=True)
    missing = [name for name in TABLE_NAMES if name not in tables]
    if missing:
        raise ValueError(f"Missing generated tables: {', '.join(missing)}.")

    paths: dict[str, Path] = {}
    for table_name in TABLE_NAMES:
        path = raw_directory / f"{table_name}.csv"
        tables[table_name].to_csv(
            path,
            index=False,
            encoding="utf-8",
            lineterminator="\n",
        )
        paths[table_name] = path
    return paths


def generate_demo_data(
    config: object | None = None,
) -> dict[str, pd.DataFrame]:
    """Return the official in-memory demo tables."""
    return generate_synthetic_tables(config)


def write_raw_tables(
    tables: Mapping[str, pd.DataFrame],
    raw_dir: str | Path,
) -> dict[str, Path]:
    """Persist demo tables using the pipeline's public writer contract."""
    return write_raw_csv(tables, raw_dir)


def generate_and_write_demo(
    config: object | None = None,
    output_dir: str | Path | None = None,
) -> dict[str, Path]:
    """Generate the official demo dataset and persist it in the raw layer."""
    tables = generate_synthetic_tables(config)
    raw_directory = resolve_raw_directory(config, output_dir)
    return write_raw_csv(tables, raw_directory)


class SyntheticDataGenerator:
    """Small state-free adapter for CLI and pipeline composition."""

    def __init__(self, config: object | None = None) -> None:
        self.config = config

    def generate(self) -> dict[str, pd.DataFrame]:
        """Return the generated tables without writing files."""
        return generate_synthetic_tables(self.config)

    def write(
        self,
        tables: Mapping[str, pd.DataFrame],
        output_dir: str | Path | None = None,
    ) -> dict[str, Path]:
        """Persist previously generated tables."""
        target = resolve_raw_directory(self.config, output_dir)
        return write_raw_csv(tables, target)

    def run(self, output_dir: str | Path | None = None) -> dict[str, Path]:
        """Generate and write all raw CSVs."""
        return generate_and_write_demo(self.config, output_dir)


generate_synthetic_data = generate_synthetic_tables
generate_raw_data = generate_and_write_demo

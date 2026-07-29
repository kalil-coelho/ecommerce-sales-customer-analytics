"""Limpeza, tipagem e normalização das tabelas Raw."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from ecommerce_analytics.exceptions import SchemaValidationError

PRIMARY_KEYS = {
    "customers": ["customer_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "products": ["product_id"],
    "categories": ["category_id"],
    "sellers": ["seller_id"],
    "payments": ["payment_id"],
    "reviews": ["review_id"],
    "returns": ["return_id"],
    "geography": ["state_code"],
}

REQUIRED_COLUMNS = {
    "customers": {"customer_id", "customer_state"},
    "orders": {"order_id", "customer_id", "order_status", "purchase_timestamp"},
    "order_items": {
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "quantity",
        "unit_price",
    },
    "products": {"product_id", "category_id"},
    "categories": {"category_id", "category_name"},
    "sellers": {"seller_id", "seller_state"},
    "payments": {"payment_id", "order_id", "payment_type", "payment_value"},
    "reviews": {"review_id", "order_id", "review_score"},
    "returns": {
        "return_id",
        "order_id",
        "order_item_id",
        "return_date",
        "return_quantity",
        "refund_amount",
        "return_status",
    },
    "geography": {"state_code", "state_name", "region"},
}

ID_COLUMNS = {
    "customer_id",
    "order_id",
    "order_item_id",
    "product_id",
    "category_id",
    "seller_id",
    "payment_id",
    "review_id",
    "return_id",
}

DATE_COLUMNS = {
    "created_at",
    "onboarding_date",
    "purchase_timestamp",
    "approved_at",
    "shipped_at",
    "delivered_at",
    "estimated_delivery_date",
    "canceled_at",
    "review_created_at",
    "return_date",
}

MONEY_COLUMNS = {
    "unit_price",
    "list_price",
    "unit_cost",
    "cost_value",
    "freight_value",
    "discount_value",
    "coupon_discount",
    "payment_value",
    "order_total",
    "refund_amount",
}

STATE_ALIASES = {
    "SAO PAULO": "SP",
    "SÃO PAULO": "SP",
    "RIO DE JANEIRO": "RJ",
    "MINAS GERAIS": "MG",
    "PARANA": "PR",
    "PARANÁ": "PR",
    "RIO GRANDE DO SUL": "RS",
    "BAHIA": "BA",
    "PERNAMBUCO": "PE",
    "CEARA": "CE",
    "CEARÁ": "CE",
    "GOIAS": "GO",
    "GOIÁS": "GO",
    "SANTA CATARINA": "SC",
    "DISTRITO FEDERAL": "DF",
    "ESPIRITO SANTO": "ES",
    "ESPÍRITO SANTO": "ES",
    "PARA": "PA",
    "PARÁ": "PA",
    "AMAZONAS": "AM",
}

STATUS_ALIASES = {
    "DELIVERED": "delivered",
    "ENTREGUE": "delivered",
    "SHIPPED": "shipped",
    "ENVIADO": "shipped",
    "APPROVED": "approved",
    "APROVADO": "approved",
    "PROCESSING": "processing",
    "PROCESSANDO": "processing",
    "CREATED": "created",
    "CRIADO": "created",
    "CANCELED": "canceled",
    "CANCELLED": "canceled",
    "CANCELADO": "canceled",
}


@dataclass(slots=True)
class CleanResult:
    """Resultado completo da transformação Raw → Silver."""

    tables: dict[str, pd.DataFrame]
    quarantine: pd.DataFrame
    transformations: pd.DataFrame


def remove_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def normalize_column_name(value: str) -> str:
    clean = remove_accents(str(value)).strip().lower()
    clean = re.sub(r"[^a-z0-9]+", "_", clean)
    return clean.strip("_")


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result.columns = [normalize_column_name(column) for column in result.columns]
    return result


def normalize_text(value: Any) -> Any:
    if pd.isna(value):
        return pd.NA
    clean = re.sub(r"\s+", " ", str(value)).strip()
    return clean if clean else pd.NA


def normalize_code(value: Any) -> Any:
    clean = normalize_text(value)
    return clean.upper() if clean is not pd.NA else pd.NA


def normalize_state(value: Any) -> Any:
    clean = normalize_code(value)
    if clean is pd.NA:
        return pd.NA
    return STATE_ALIASES.get(str(clean), str(clean)[:2])


def normalize_status(value: Any) -> Any:
    clean = normalize_code(value)
    if clean is pd.NA:
        return "unknown"
    return STATUS_ALIASES.get(str(clean), "unknown")


def normalize_category(value: Any) -> str:
    clean = normalize_text(value)
    if clean is pd.NA:
        return "Sem categoria"
    words = remove_accents(str(clean)).replace("_", " ").replace("-", " ")
    return " ".join(words.split()).title()


def parse_money(value: Any) -> float:
    """Converte BRL/decimal variado em ``float``; inválidos viram NaN."""
    if value is None or pd.isna(value):
        return float("nan")
    if isinstance(value, (int, float, np.number)):
        return float(value)
    clean = str(value).strip().replace("R$", "").replace(" ", "")
    if not clean:
        return float("nan")
    if "," in clean and "." in clean:
        if clean.rfind(",") > clean.rfind("."):
            clean = clean.replace(".", "").replace(",", ".")
        else:
            clean = clean.replace(",", "")
    elif "," in clean:
        clean = clean.replace(".", "").replace(",", ".")
    clean = re.sub(r"[^0-9.\-]", "", clean)
    try:
        return float(clean)
    except ValueError:
        return float("nan")


def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", format="mixed")


def _validate_schema(name: str, frame: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS.get(name, set()) - set(frame.columns)
    if missing:
        columns = ", ".join(sorted(missing))
        raise SchemaValidationError(
            f"Schema inválido na etapa Silver para '{name}': faltam {columns}. "
            "Corrija o arquivo Raw ou use o gerador de demonstração."
        )


def _serialize_row(row: pd.Series, max_chars: int = 500) -> str:
    safe = {
        str(key): (None if pd.isna(value) else str(value)) for key, value in row.to_dict().items()
    }
    return json.dumps(safe, ensure_ascii=False)[:max_chars]


def _quarantine_rows(
    table: str,
    frame: pd.DataFrame,
    mask: pd.Series,
    reason: str,
) -> pd.DataFrame:
    rejected = frame.loc[mask].copy()
    if rejected.empty:
        return pd.DataFrame(columns=["source_table", "reason", "record_key", "raw_example"])
    keys = PRIMARY_KEYS.get(table, [])
    record_key = (
        rejected[keys].astype("string").fillna("<null>").agg("|".join, axis=1)
        if keys and set(keys).issubset(rejected.columns)
        else rejected.index.astype(str)
    )
    return pd.DataFrame(
        {
            "source_table": table,
            "reason": reason,
            "record_key": record_key.to_numpy(),
            "raw_example": rejected.apply(_serialize_row, axis=1).to_numpy(),
        }
    )


def _record(
    records: list[dict[str, Any]],
    table: str,
    transformation: str,
    affected: int,
) -> None:
    records.append(
        {
            "table_name": table,
            "transformation": transformation,
            "affected_rows": int(affected),
        }
    )


def _base_clean(
    table: str,
    raw_frame: pd.DataFrame,
    transformations: list[dict[str, Any]],
    quarantine: list[pd.DataFrame],
) -> pd.DataFrame:
    frame = normalize_columns(raw_frame)
    _validate_schema(table, frame)
    before = len(frame)
    frame = frame.drop_duplicates().copy()
    _record(transformations, table, "exact_duplicates_removed", before - len(frame))

    for column in frame.columns.intersection(ID_COLUMNS):
        frame[column] = frame[column].map(normalize_code).astype("string")
    for column in frame.columns.intersection(MONEY_COLUMNS):
        original = frame[column].copy()
        frame[column] = frame[column].map(parse_money).astype(float)
        _record(
            transformations,
            table,
            f"{column}_money_converted",
            int((original.notna() & frame[column].isna()).sum()),
        )
    for column in frame.columns.intersection(DATE_COLUMNS):
        original = frame[column].copy()
        frame[column] = parse_dates(frame[column])
        _record(
            transformations,
            table,
            f"{column}_date_coerced",
            int((original.notna() & frame[column].isna()).sum()),
        )

    keys = PRIMARY_KEYS.get(table, [])
    if keys:
        invalid_key = frame[keys].isna().any(axis=1) | frame[keys].apply(
            lambda col: col.astype("string").str.fullmatch(r"[A-Z0-9_\-]+").fillna(False)
        ).eq(False).any(axis=1)
        quarantine.append(_quarantine_rows(table, frame, invalid_key, "invalid_primary_key"))
        frame = frame.loc[~invalid_key].copy()
        duplicates = frame.duplicated(keys, keep="first")
        quarantine.append(_quarantine_rows(table, frame, duplicates, "duplicate_primary_key"))
        _record(transformations, table, "duplicate_primary_keys_rejected", int(duplicates.sum()))
        frame = frame.loc[~duplicates].copy()
    return frame.reset_index(drop=True)


def _clean_reference_tables(
    frames: dict[str, pd.DataFrame],
    transformations: list[dict[str, Any]],
) -> None:
    customers = frames["customers"]
    customers["customer_state"] = customers["customer_state"].map(normalize_state)
    if "customer_city" in customers:
        customers["customer_city"] = customers["customer_city"].map(normalize_text)

    sellers = frames["sellers"]
    sellers["seller_state"] = sellers["seller_state"].map(normalize_state)
    if "seller_city" in sellers:
        sellers["seller_city"] = sellers["seller_city"].map(normalize_text)

    geography = frames["geography"]
    geography["state_code"] = geography["state_code"].map(normalize_state)
    geography["state_name"] = geography["state_name"].map(normalize_text)
    geography["region"] = geography["region"].map(normalize_text)

    categories = frames["categories"]
    before = categories["category_name"].astype("string")
    categories["category_name"] = categories["category_name"].map(normalize_category)
    _record(
        transformations,
        "categories",
        "category_names_normalized",
        int(before.ne(categories["category_name"]).sum()),
    )

    products = frames["products"]
    if "product_name" in products:
        products["product_name"] = products["product_name"].map(normalize_text)
    products["category_id"] = products["category_id"].fillna("UNKNOWN").astype("string")
    known_categories = set(categories["category_id"].dropna())
    unmatched_category = ~products["category_id"].isin(known_categories)
    products.loc[unmatched_category, "category_id"] = "UNKNOWN"
    _record(
        transformations,
        "products",
        "unmatched_categories_mapped_to_unknown",
        int(unmatched_category.sum()),
    )


def _clean_transactions(
    frames: dict[str, pd.DataFrame],
    transformations: list[dict[str, Any]],
    quarantine: list[pd.DataFrame],
) -> None:
    orders = frames["orders"]
    orders["order_status"] = orders["order_status"].map(normalize_status)
    if "sales_channel" in orders:
        orders["sales_channel"] = (
            orders["sales_channel"].map(normalize_text).astype("string").str.lower()
        )
    invalid_purchase = orders["purchase_timestamp"].isna()
    quarantine.append(_quarantine_rows("orders", orders, invalid_purchase, "invalid_purchase_date"))
    orders = orders.loc[~invalid_purchase].copy()
    known_customers = set(frames["customers"]["customer_id"].dropna())
    orphan = ~orders["customer_id"].isin(known_customers)
    quarantine.append(_quarantine_rows("orders", orders, orphan, "orphan_customer"))
    orders = orders.loc[~orphan].copy()
    if {"delivered_at", "purchase_timestamp"}.issubset(orders.columns):
        invalid_delivery = orders["delivered_at"].notna() & (
            orders["delivered_at"] < orders["purchase_timestamp"]
        )
        quarantine.append(
            _quarantine_rows("orders", orders, invalid_delivery, "delivery_before_purchase")
        )
        orders.loc[invalid_delivery, "delivered_at"] = pd.NaT
        _record(
            transformations,
            "orders",
            "impossible_delivery_dates_cleared",
            int(invalid_delivery.sum()),
        )
    frames["orders"] = orders.reset_index(drop=True)

    items = frames["order_items"]
    items["quantity"] = pd.to_numeric(items["quantity"], errors="coerce")
    invalid_item = (
        ~items["order_id"].isin(set(frames["orders"]["order_id"]))
        | ~items["product_id"].isin(set(frames["products"]["product_id"]))
        | ~items["seller_id"].isin(set(frames["sellers"]["seller_id"]))
        | items["quantity"].isna()
        | (items["quantity"] <= 0)
        | items["unit_price"].isna()
        | (items["unit_price"] < 0)
    )
    quarantine.append(_quarantine_rows("order_items", items, invalid_item, "invalid_order_item"))
    frames["order_items"] = items.loc[~invalid_item].reset_index(drop=True)

    returns = frames["returns"]
    returns["return_quantity"] = pd.to_numeric(returns["return_quantity"], errors="coerce")
    returns["return_status"] = (
        returns["return_status"].map(normalize_text).astype("string").str.lower()
    )
    if "return_reason" in returns:
        returns["return_reason"] = (
            returns["return_reason"].map(normalize_text).astype("string").str.lower()
        )
    item_reference = frames["order_items"].set_index(["order_id", "order_item_id"])
    return_item_keys = pd.MultiIndex.from_frame(returns[["order_id", "order_item_id"]])
    item_quantities = pd.Series(
        item_reference["quantity"].reindex(return_item_keys).to_numpy(),
        index=returns.index,
    )
    delivered_dates = returns["order_id"].map(
        frames["orders"].set_index("order_id")["delivered_at"]
    )
    invalid_return = (
        ~returns["order_id"].isin(set(frames["orders"]["order_id"]))
        | item_quantities.isna()
        | returns["return_quantity"].isna()
        | (returns["return_quantity"] <= 0)
        | (returns["return_quantity"] > item_quantities)
        | returns["refund_amount"].isna()
        | (returns["refund_amount"] < 0)
        | returns["return_date"].isna()
        | delivered_dates.isna()
        | (returns["return_date"] < delivered_dates)
        | ~returns["return_status"].isin({"completed", "pending", "rejected"})
    )
    quarantine.append(_quarantine_rows("returns", returns, invalid_return, "invalid_return"))
    frames["returns"] = returns.loc[~invalid_return].reset_index(drop=True)

    payments = frames["payments"]
    payments["installments"] = pd.to_numeric(payments.get("installments", 1), errors="coerce")
    payments["payment_type"] = (
        payments["payment_type"].map(normalize_text).astype("string").str.lower()
    )
    invalid_payment = (
        ~payments["order_id"].isin(set(frames["orders"]["order_id"]))
        | payments["payment_value"].isna()
        | (payments["payment_value"] < 0)
        | payments["installments"].isna()
        | (payments["installments"] <= 0)
    )
    quarantine.append(_quarantine_rows("payments", payments, invalid_payment, "invalid_payment"))
    frames["payments"] = payments.loc[~invalid_payment].reset_index(drop=True)

    reviews = frames["reviews"]
    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")
    orphan_review = ~reviews["order_id"].isin(set(frames["orders"]["order_id"]))
    quarantine.append(_quarantine_rows("reviews", reviews, orphan_review, "orphan_review"))
    reviews = reviews.loc[~orphan_review].copy()
    invalid_score = ~reviews["review_score"].between(1, 5)
    quarantine.append(_quarantine_rows("reviews", reviews, invalid_score, "invalid_review_score"))
    reviews.loc[invalid_score, "review_score"] = np.nan
    frames["reviews"] = reviews.reset_index(drop=True)


def clean_all(raw_tables: Mapping[str, pd.DataFrame]) -> CleanResult:
    """Normaliza, tipa, deduplica e põe registros inválidos em quarentena."""
    missing_tables = set(REQUIRED_COLUMNS) - set(raw_tables)
    if missing_tables:
        raise SchemaValidationError(
            "Tabelas Raw ausentes: "
            + ", ".join(sorted(missing_tables))
            + ". Execute 'generate-demo' antes do pipeline."
        )
    transformations: list[dict[str, Any]] = []
    quarantine: list[pd.DataFrame] = []
    frames = {
        name: _base_clean(name, raw_tables[name], transformations, quarantine)
        for name in REQUIRED_COLUMNS
    }
    _clean_reference_tables(frames, transformations)
    _clean_transactions(frames, transformations, quarantine)
    quarantine_frame = pd.concat(quarantine, ignore_index=True)
    quarantine_frame = quarantine_frame.drop_duplicates(
        ["source_table", "reason", "record_key"]
    ).reset_index(drop=True)
    return CleanResult(
        tables=frames,
        quarantine=quarantine_frame,
        transformations=pd.DataFrame(transformations),
    )


def read_raw_csvs(raw_dir: Any, names: Iterable[str] | None = None) -> dict[str, pd.DataFrame]:
    """Carrega CSVs Raw como strings para preservar os problemas de origem."""
    from pathlib import Path

    directory = Path(raw_dir)
    selected = list(names or REQUIRED_COLUMNS)
    frames: dict[str, pd.DataFrame] = {}
    for name in selected:
        path = directory / f"{name}.csv"
        if not path.exists():
            raise SchemaValidationError(
                f"Arquivo Raw ausente para '{name}'. Execute 'generate-demo' "
                "ou forneça o adaptador configurado."
            )
        frames[name] = pd.read_csv(path, dtype="object", keep_default_na=True)
    return frames

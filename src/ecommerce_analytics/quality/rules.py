"""Catálogo executável de regras de qualidade com evidências limitadas."""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextvars import ContextVar
from hashlib import sha1
from typing import Any

import pandas as pd

from ecommerce_analytics.transformers.cleaning import (
    PRIMARY_KEYS,
    REQUIRED_COLUMNS,
    normalize_column_name,
    parse_dates,
    parse_money,
)

RESULT_COLUMNS = [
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
]

OCCURRENCE_COLUMNS = [
    "occurrence_id",
    "run_id",
    "rule_code",
    "rule_name",
    "severity",
    "entity",
    "record_id",
    "source_row_index",
    "column_name",
    "observed_value",
    "message",
    "action_taken",
    "quarantined_flag",
    "detected_at",
]

_ACTIVE_OCCURRENCES: ContextVar[list[dict[str, Any]] | None] = ContextVar(
    "_ACTIVE_OCCURRENCES",
    default=None,
)


def _row_fingerprint(row: pd.Series | str) -> str:
    serialized = (
        row
        if isinstance(row, str)
        else json.dumps(
            {
                str(key): (None if pd.isna(value) else str(value))
                for key, value in row.to_dict().items()
            },
            ensure_ascii=False,
        )[:500]
    )
    return sha1(serialized.encode("utf-8")).hexdigest()[:12]  # nosec B324


def _examples(frame: pd.DataFrame, mask: pd.Series, columns: list[str]) -> str:
    available = [column for column in columns if column in frame.columns]
    sample = frame.loc[mask, available].head(3).copy()
    sample = sample.astype("string").fillna("<null>")
    return json.dumps(sample.to_dict("records"), ensure_ascii=False)[:1_500]


def _append(
    results: list[dict[str, Any]],
    *,
    rule_id: str,
    name: str,
    description: str,
    table: str,
    column: str,
    severity: str,
    frame: pd.DataFrame,
    mask: pd.Series,
    example_columns: list[str] | None = None,
) -> None:
    aligned = mask.reindex(frame.index, fill_value=False).fillna(False).astype(bool)
    count = int(aligned.sum())
    detected_at = pd.Timestamp.now(tz="UTC")
    results.append(
        {
            "rule_id": rule_id,
            "rule_name": name,
            "description": description,
            "table_name": table,
            "column_name": column,
            "severity": severity,
            "occurrence_count": count,
            "affected_pct": round(count / max(len(frame), 1), 6),
            "status": "passed" if count == 0 else "failed",
            "run_at": detected_at,
            "examples": _examples(
                frame,
                aligned,
                example_columns or list(frame.columns[:4]),
            ),
        }
    )
    occurrences = _ACTIVE_OCCURRENCES.get()
    if occurrences is None or count == 0:
        return
    affected = frame.loc[aligned]
    keys = PRIMARY_KEYS.get(table, [])
    for source_index, row in affected.iterrows():
        if table == "quarantine":
            entity = str(row.get("source_table", table))
            record_id = (
                f"{row.get('record_key', source_index)}|"
                f"{_row_fingerprint(str(row.get('raw_example', '')))}"
            )
        else:
            entity = table
            business_key = (
                "|".join(str(row.get(key, "<null>")) for key in keys)
                if keys and set(keys).issubset(frame.columns)
                else str(source_index)
            )
            record_id = f"{business_key}|{_row_fingerprint(row)}"
        observed = (
            row.get(column)
            if column in row.index
            else {name: row.get(name) for name in (example_columns or []) if name in row.index}
        )
        occurrences.append(
            {
                "occurrence_id": f"{rule_id}|{table}|{source_index}",
                "run_id": pd.NA,
                "rule_code": rule_id,
                "rule_name": name,
                "severity": severity,
                "entity": entity,
                "record_id": record_id,
                "source_row_index": str(source_index),
                "column_name": column,
                "observed_value": json.dumps(observed, ensure_ascii=False, default=str)[:500],
                "message": description,
                "action_taken": "Sinalizado",
                "quarantined_flag": False,
                "detected_at": detected_at,
            }
        )


def _columns(raw_frame: pd.DataFrame) -> pd.DataFrame:
    frame = raw_frame.copy()
    frame.columns = [normalize_column_name(column) for column in frame.columns]
    return frame


def _schema_checks(raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]) -> None:
    for table, required in REQUIRED_COLUMNS.items():
        if table not in raw:
            frame = pd.DataFrame({"missing_table": [table]})
            _append(
                results,
                rule_id=f"DQ_SCHEMA_{table.upper()}",
                name="Tabela obrigatória ausente",
                description="A tabela obrigatória precisa existir na camada Raw.",
                table=table,
                column="*",
                severity="critical",
                frame=frame,
                mask=pd.Series([True]),
            )
            continue
        frame = _columns(raw[table])
        missing = sorted(required - set(frame.columns))
        evidence = pd.DataFrame({"missing_column": missing or [pd.NA]})
        mask = evidence["missing_column"].notna()
        _append(
            results,
            rule_id=f"DQ_SCHEMA_{table.upper()}",
            name="Colunas obrigatórias ausentes",
            description="O schema deve conter todas as colunas contratuais.",
            table=table,
            column="*",
            severity="critical",
            frame=evidence,
            mask=mask,
            example_columns=["missing_column"],
        )


def _key_and_duplicate_checks(
    raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]
) -> None:
    for table, keys in PRIMARY_KEYS.items():
        if table not in raw:
            continue
        frame = _columns(raw[table])
        if not set(keys).issubset(frame.columns):
            continue
        duplicate = frame.duplicated(keys, keep=False)
        _append(
            results,
            rule_id=f"DQ_DUP_PK_{table.upper()}",
            name="Chave primária duplicada",
            description="A chave declarada deve ser única na granularidade da tabela.",
            table=table,
            column=",".join(keys),
            severity="critical",
            frame=frame,
            mask=duplicate,
            example_columns=keys,
        )
        exact = frame.duplicated(keep=False)
        _append(
            results,
            rule_id=f"DQ_EXACT_DUP_{table.upper()}",
            name="Duplicidade exata",
            description="Linhas idênticas indicam reprocessamento ou carga duplicada.",
            table=table,
            column="*",
            severity="warning",
            frame=frame,
            mask=exact,
            example_columns=keys,
        )
        invalid_key = frame[keys].isna().any(axis=1) | frame[keys].apply(
            lambda series: series.astype("string").str.strip().eq("")
        ).any(axis=1)
        _append(
            results,
            rule_id=f"DQ_NULL_PK_{table.upper()}",
            name="Chave primária inválida",
            description="Chaves nulas ou vazias não podem identificar registros.",
            table=table,
            column=",".join(keys),
            severity="critical",
            frame=frame,
            mask=invalid_key,
            example_columns=keys,
        )


def _integrity_check(
    results: list[dict[str, Any]],
    child: pd.DataFrame,
    parent: pd.DataFrame,
    *,
    child_table: str,
    parent_table: str,
    key: str,
    rule_id: str,
    severity: str = "error",
) -> None:
    if key not in child or key not in parent:
        return
    parent_keys = set(parent[key].astype("string").str.strip())
    mask = ~child[key].astype("string").str.strip().isin(parent_keys)
    _append(
        results,
        rule_id=rule_id,
        name="Chave estrangeira órfã",
        description=f"{child_table}.{key} deve corresponder a {parent_table}.{key}.",
        table=child_table,
        column=key,
        severity=severity,
        frame=child,
        mask=mask,
        example_columns=[key],
    )


def _integrity_checks(raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]) -> None:
    frames = {name: _columns(frame) for name, frame in raw.items()}
    required = {
        "orders",
        "customers",
        "order_items",
        "products",
        "sellers",
        "payments",
        "reviews",
        "returns",
    }
    if not required.issubset(frames):
        return
    _integrity_check(
        results,
        frames["orders"],
        frames["customers"],
        child_table="orders",
        parent_table="customers",
        key="customer_id",
        rule_id="DQ_ORDER_CUSTOMER_ORPHAN",
        severity="critical",
    )
    for table in ("order_items", "payments", "reviews", "returns"):
        _integrity_check(
            results,
            frames[table],
            frames["orders"],
            child_table=table,
            parent_table="orders",
            key="order_id",
            rule_id=f"DQ_{table.upper()}_ORDER_ORPHAN",
        )
    _integrity_check(
        results,
        frames["order_items"],
        frames["products"],
        child_table="order_items",
        parent_table="products",
        key="product_id",
        rule_id="DQ_ITEM_PRODUCT_ORPHAN",
    )
    _integrity_check(
        results,
        frames["order_items"],
        frames["sellers"],
        child_table="order_items",
        parent_table="sellers",
        key="seller_id",
        rule_id="DQ_ITEM_SELLER_ORPHAN",
    )
    _integrity_check(
        results,
        frames["returns"],
        frames["order_items"],
        child_table="returns",
        parent_table="order_items",
        key="order_item_id",
        rule_id="DQ_RETURN_ITEM_ORPHAN",
    )


def _numeric_checks(raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]) -> None:
    checks = {
        "order_items": ["quantity", "unit_price", "freight_value", "discount_value", "cost_value"],
        "payments": ["payment_value", "installments"],
        "products": ["list_price", "unit_cost"],
        "orders": ["coupon_discount", "order_total"],
        "returns": ["return_quantity", "refund_amount"],
    }
    for table, columns in checks.items():
        if table not in raw:
            continue
        frame = _columns(raw[table])
        for column in columns:
            if column not in frame:
                continue
            numeric = frame[column].map(parse_money)
            _append(
                results,
                rule_id=f"DQ_NEG_{table.upper()}_{column.upper()}",
                name="Valor negativo",
                description="Medidas comerciais não devem ser negativas no modelo demonstrativo.",
                table=table,
                column=column,
                severity="error",
                frame=frame,
                mask=numeric < 0,
                example_columns=[*list(PRIMARY_KEYS.get(table, [])), column],
            )
            _append(
                results,
                rule_id=f"DQ_ZERO_{table.upper()}_{column.upper()}",
                name="Valor zerado",
                description="Zeros são permitidos apenas quando semanticamente justificáveis.",
                table=table,
                column=column,
                severity="warning",
                frame=frame,
                mask=numeric.eq(0),
                example_columns=[*list(PRIMARY_KEYS.get(table, [])), column],
            )
            invalid = frame[column].notna() & numeric.isna()
            _append(
                results,
                rule_id=f"DQ_TYPE_{table.upper()}_{column.upper()}",
                name="Valor monetário ou numérico inválido",
                description="O valor precisa ser conversível para um tipo numérico.",
                table=table,
                column=column,
                severity="error",
                frame=frame,
                mask=invalid,
                example_columns=[*list(PRIMARY_KEYS.get(table, [])), column],
            )


def _date_and_domain_checks(raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]) -> None:
    if "orders" in raw:
        orders = _columns(raw["orders"])
        for column in (
            "purchase_timestamp",
            "approved_at",
            "shipped_at",
            "delivered_at",
            "estimated_delivery_date",
        ):
            if column in orders:
                converted = parse_dates(orders[column])
                invalid = orders[column].notna() & converted.isna()
                _append(
                    results,
                    rule_id=f"DQ_DATE_ORDERS_{column.upper()}",
                    name="Data inválida",
                    description="Datas preenchidas precisam ser calendariamente válidas.",
                    table="orders",
                    column=column,
                    severity="error" if column == "purchase_timestamp" else "warning",
                    frame=orders,
                    mask=invalid,
                    example_columns=["order_id", column],
                )
        if {"purchase_timestamp", "delivered_at"}.issubset(orders.columns):
            purchase = parse_dates(orders["purchase_timestamp"])
            delivered = parse_dates(orders["delivered_at"])
            _append(
                results,
                rule_id="DQ_DELIVERY_BEFORE_PURCHASE",
                name="Entrega anterior à compra",
                description="A data de entrega não pode anteceder a compra.",
                table="orders",
                column="delivered_at",
                severity="error",
                frame=orders,
                mask=delivered.notna() & purchase.notna() & (delivered < purchase),
                example_columns=["order_id", "purchase_timestamp", "delivered_at"],
            )
        if "order_status" in orders:
            allowed = {
                "created",
                "criado",
                "approved",
                "aprovado",
                "processing",
                "processando",
                "shipped",
                "enviado",
                "delivered",
                "entregue",
                "canceled",
                "cancelled",
                "cancelado",
            }
            status = orders["order_status"].astype("string").str.strip().str.lower()
            _append(
                results,
                rule_id="DQ_UNKNOWN_ORDER_STATUS",
                name="Status de pedido desconhecido",
                description="O status precisa estar no vocabulário controlado.",
                table="orders",
                column="order_status",
                severity="warning",
                frame=orders,
                mask=~status.isin(allowed),
                example_columns=["order_id", "order_status"],
            )
            delivered_without_date = (
                status.isin({"delivered", "entregue"}) & parse_dates(orders["delivered_at"]).isna()
            )
            _append(
                results,
                rule_id="DQ_DELIVERED_WITHOUT_DATE",
                name="Pedido entregue sem data de entrega",
                description="Pedidos entregues precisam registrar a data de entrega.",
                table="orders",
                column="delivered_at",
                severity="error",
                frame=orders,
                mask=delivered_without_date,
                example_columns=["order_id", "order_status", "delivered_at"],
            )
            canceled_with_delivery = (
                status.isin({"canceled", "cancelled", "cancelado"})
                & parse_dates(orders["delivered_at"]).notna()
            )
            _append(
                results,
                rule_id="DQ_CANCELED_WITH_DELIVERY",
                name="Pedido cancelado com entrega",
                description="Pedidos cancelados não devem possuir entrega concluída.",
                table="orders",
                column="delivered_at",
                severity="error",
                frame=orders,
                mask=canceled_with_delivery,
                example_columns=["order_id", "order_status", "delivered_at"],
            )
    if "reviews" in raw:
        reviews = _columns(raw["reviews"])
        score = pd.to_numeric(reviews.get("review_score"), errors="coerce")
        _append(
            results,
            rule_id="DQ_REVIEW_SCORE_RANGE",
            name="Avaliação fora do intervalo",
            description="Avaliações devem estar entre 1 e 5.",
            table="reviews",
            column="review_score",
            severity="error",
            frame=reviews,
            mask=~score.between(1, 5),
            example_columns=["review_id", "order_id", "review_score"],
        )
    if "products" in raw:
        products = _columns(raw["products"])
        category = products.get("category_id", pd.Series(index=products.index, dtype="object"))
        missing = category.isna() | category.astype("string").str.strip().eq("")
        _append(
            results,
            rule_id="DQ_PRODUCT_MISSING_CATEGORY",
            name="Produto sem categoria",
            description="Produtos sem categoria recebem a chave desconhecida no Silver.",
            table="products",
            column="category_id",
            severity="warning",
            frame=products,
            mask=missing,
            example_columns=["product_id", "category_id"],
        )
    if "returns" in raw:
        returns = _columns(raw["returns"])
        return_date = parse_dates(returns["return_date"])
        _append(
            results,
            rule_id="DQ_DATE_RETURNS_RETURN_DATE",
            name="Data de devolução inválida",
            description="Datas de devolução preenchidas precisam ser válidas.",
            table="returns",
            column="return_date",
            severity="error",
            frame=returns,
            mask=returns["return_date"].notna() & return_date.isna(),
            example_columns=["return_id", "order_id", "return_date"],
        )


def _business_consistency_checks(
    raw: Mapping[str, pd.DataFrame], results: list[dict[str, Any]]
) -> None:
    if {"orders", "order_items", "payments"}.issubset(raw):
        orders = _columns(raw["orders"])
        items = _columns(raw["order_items"])
        payments = _columns(raw["payments"])
        paid_orders = set(payments["order_id"].astype("string").str.strip())
        order_ids = orders["order_id"].astype("string").str.strip()
        no_payment = ~order_ids.isin(paid_orders)
        _append(
            results,
            rule_id="DQ_ORDER_WITHOUT_PAYMENT",
            name="Pedido sem pagamento",
            description="Pedidos sem pagamento são mantidos para análise do funil.",
            table="orders",
            column="order_id",
            severity="warning",
            frame=orders,
            mask=no_payment,
            example_columns=["order_id", "order_status"],
        )
        if "quantity" in items:
            quantity = pd.to_numeric(items["quantity"], errors="coerce")
            _append(
                results,
                rule_id="DQ_ABNORMAL_ITEM_QUANTITY",
                name="Quantidade anormalmente alta",
                description="Quantidades acima de 12 requerem inspeção.",
                table="order_items",
                column="quantity",
                severity="warning",
                frame=items,
                mask=quantity > 12,
                example_columns=["order_id", "order_item_id", "quantity"],
            )
        if "order_total" in orders and {"unit_price", "quantity"}.issubset(items):
            freight = (
                items["freight_value"].map(parse_money)
                if "freight_value" in items
                else pd.Series(0.0, index=items.index)
            )
            discount = (
                items["discount_value"].map(parse_money)
                if "discount_value" in items
                else pd.Series(0.0, index=items.index)
            )
            items = items.assign(
                calculated_total=(
                    items["unit_price"].map(parse_money)
                    * pd.to_numeric(items["quantity"], errors="coerce")
                    - discount.fillna(0)
                    + freight.fillna(0)
                )
            )
            item_totals = items.groupby("order_id")["calculated_total"].sum()
            declared = orders["order_total"].map(parse_money)
            coupon = (
                orders["coupon_discount"].map(parse_money).fillna(0)
                if "coupon_discount" in orders
                else pd.Series(0.0, index=orders.index)
            )
            calculated = orders["order_id"].map(item_totals) - coupon
            mismatch = (declared - calculated).abs() > 0.05
            _append(
                results,
                rule_id="DQ_ORDER_TOTAL_MISMATCH",
                name="Discrepância entre pedido e itens",
                description="O total declarado deve reconciliar com a soma dos itens.",
                table="orders",
                column="order_total",
                severity="error",
                frame=orders,
                mask=mismatch.fillna(False),
                example_columns=["order_id", "order_total"],
            )
        purchase = parse_dates(orders["purchase_timestamp"])
        daily = purchase.dropna().dt.floor("D").value_counts().sort_index()
        if len(daily) >= 14:
            median = daily.median()
            mad = (daily - median).abs().median()
            threshold = max(5.0, 6.0 * float(mad))
            unusual_days = set(daily[(daily - median).abs() > threshold].index)
            volume_mask = purchase.dt.floor("D").isin(unusual_days)
        else:
            volume_mask = pd.Series(False, index=orders.index)
        _append(
            results,
            rule_id="DQ_UNEXPECTED_DAILY_VOLUME",
            name="Alteração inesperada no volume diário",
            description="Dias muito distantes da mediana robusta devem ser revisados.",
            table="orders",
            column="purchase_timestamp",
            severity="info",
            frame=orders,
            mask=volume_mask,
            example_columns=["order_id", "purchase_timestamp"],
        )

        if "payment_status" in payments:
            payment_status = payments["payment_status"].astype("string").str.strip().str.lower()
            order_status = orders.set_index("order_id")["order_status"].astype("string").str.lower()
            linked_status = payments["order_id"].map(order_status)
            incompatible = (
                linked_status.isin({"canceled", "cancelled", "cancelado"})
                & payment_status.eq("paid")
            ) | (
                ~linked_status.isin({"canceled", "cancelled", "cancelado"})
                & payment_status.eq("refunded")
            )
            _append(
                results,
                rule_id="DQ_PAYMENT_STATUS_MISMATCH",
                name="Pagamento incompatível com o pedido",
                description="O status do pagamento deve ser coerente com o status do pedido.",
                table="payments",
                column="payment_status",
                severity="error",
                frame=payments,
                mask=incompatible.fillna(False),
                example_columns=["payment_id", "order_id", "payment_status"],
            )

    if {"returns", "orders", "order_items"}.issubset(raw):
        returns = _columns(raw["returns"])
        orders = _columns(raw["orders"])
        items = _columns(raw["order_items"])
        delivered_at = returns["order_id"].map(orders.set_index("order_id")["delivered_at"])
        before_delivery = (
            parse_dates(returns["return_date"]).notna()
            & parse_dates(delivered_at).notna()
            & (parse_dates(returns["return_date"]) < parse_dates(delivered_at))
        )
        _append(
            results,
            rule_id="DQ_RETURN_BEFORE_DELIVERY",
            name="Devolução anterior à entrega",
            description="A devolução não pode ocorrer antes da entrega do pedido.",
            table="returns",
            column="return_date",
            severity="error",
            frame=returns,
            mask=before_delivery,
            example_columns=["return_id", "order_id", "return_date"],
        )
        item_reference = items.drop_duplicates(
            ["order_id", "order_item_id"],
            keep="first",
        ).set_index(["order_id", "order_item_id"])
        return_item_keys = pd.MultiIndex.from_frame(returns[["order_id", "order_item_id"]])
        ordered_quantity = pd.Series(
            item_reference["quantity"].reindex(return_item_keys).to_numpy(),
            index=returns.index,
        ).map(parse_money)
        return_quantity = returns["return_quantity"].map(parse_money)
        _append(
            results,
            rule_id="DQ_RETURN_QUANTITY_EXCEEDS_ITEM",
            name="Quantidade devolvida acima da comprada",
            description="A quantidade devolvida não pode exceder a quantidade do item.",
            table="returns",
            column="return_quantity",
            severity="error",
            frame=returns,
            mask=return_quantity > ordered_quantity,
            example_columns=["return_id", "order_item_id", "return_quantity"],
        )
        if "line_total" in item_reference:
            item_net_value = item_reference["line_total"].map(parse_money)
        else:
            item_net_value = item_reference["quantity"].map(parse_money) * item_reference[
                "unit_price"
            ].map(parse_money) - item_reference.get(
                "discount_value",
                pd.Series(0.0, index=item_reference.index),
            ).map(parse_money).fillna(0.0)
        item_total = pd.Series(
            item_net_value.reindex(return_item_keys).to_numpy(),
            index=returns.index,
        ).map(parse_money)
        refund = returns["refund_amount"].map(parse_money)
        _append(
            results,
            rule_id="DQ_REFUND_EXCEEDS_ITEM_VALUE",
            name="Reembolso acima do item",
            description="O reembolso não pode exceder o valor líquido declarado do item.",
            table="returns",
            column="refund_amount",
            severity="error",
            frame=returns,
            mask=refund > item_total,
            example_columns=["return_id", "order_item_id", "refund_amount"],
        )

    if "customers" in raw:
        customers = _columns(raw["customers"])
        duplicate_fields = [
            column for column in ("customer_city", "customer_state") if column in customers
        ]
        if duplicate_fields:
            normalized = (
                customers[duplicate_fields]
                .astype("string")
                .apply(lambda series: series.str.strip().str.upper())
            )
            possible = normalized.duplicated(keep=False)
        else:
            possible = pd.Series(False, index=customers.index)
        _append(
            results,
            rule_id="DQ_POSSIBLE_CUSTOMER_DUPLICATE",
            name="Possível duplicidade de cliente",
            description="A combinação geográfica repetida é apenas um sinal fraco, não exclusão.",
            table="customers",
            column=",".join(duplicate_fields) or "*",
            severity="info",
            frame=customers,
            mask=possible,
            example_columns=["customer_id", *duplicate_fields],
        )


def _post_clean_checks(
    silver: Mapping[str, pd.DataFrame],
    quarantine: pd.DataFrame,
    results: list[dict[str, Any]],
) -> None:
    if "products" in silver:
        products = silver["products"]
        missing = products["category_id"].eq("UNKNOWN")
        _append(
            results,
            rule_id="DQ_DIM_CATEGORY_UNKNOWN",
            name="Relacionamento sem categoria conhecida",
            description="O produto será ligado à linha desconhecida da dimensão categoria.",
            table="products",
            column="category_id",
            severity="warning",
            frame=products,
            mask=missing,
            example_columns=["product_id", "category_id"],
        )
    if quarantine.empty:
        quarantine_frame = pd.DataFrame({"reason": [pd.NA], "record_key": [pd.NA]})
        mask = pd.Series([False])
    else:
        quarantine_frame = quarantine
        mask = pd.Series(True, index=quarantine_frame.index)
    _append(
        results,
        rule_id="DQ_UNUSABLE_RECORDS",
        name="Registros sem utilidade analítica",
        description="Registros críticos rejeitados permanecem auditáveis na quarentena.",
        table="quarantine",
        column="reason",
        severity="error",
        frame=quarantine_frame,
        mask=mask,
        example_columns=["source_table", "record_key", "reason"],
    )


def _run_quality_checks_impl(
    raw_tables: Mapping[str, pd.DataFrame],
    silver_tables: Mapping[str, pd.DataFrame] | None = None,
    quarantine: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Executa regras catalogadas e retorna uma linha por regra/tabela."""
    results: list[dict[str, Any]] = []
    _schema_checks(raw_tables, results)
    _key_and_duplicate_checks(raw_tables, results)
    _integrity_checks(raw_tables, results)
    _numeric_checks(raw_tables, results)
    _date_and_domain_checks(raw_tables, results)
    _business_consistency_checks(raw_tables, results)
    if silver_tables is not None:
        _post_clean_checks(
            silver_tables,
            quarantine if quarantine is not None else pd.DataFrame(),
            results,
        )
    frame = pd.DataFrame(results, columns=RESULT_COLUMNS)
    if frame.empty:
        return frame
    frame["affected_pct"] = pd.to_numeric(frame["affected_pct"], errors="coerce").fillna(0.0)
    frame["occurrence_count"] = (
        pd.to_numeric(frame["occurrence_count"], errors="coerce").fillna(0).astype(int)
    )
    return frame.sort_values(["severity", "rule_id"]).reset_index(drop=True)


def run_quality_checks_detailed(
    raw_tables: Mapping[str, pd.DataFrame],
    silver_tables: Mapping[str, pd.DataFrame] | None = None,
    quarantine: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Executa o catálogo e preserva uma linha por violação de regra."""

    collected: list[dict[str, Any]] = []
    token = _ACTIVE_OCCURRENCES.set(collected)
    try:
        results = _run_quality_checks_impl(raw_tables, silver_tables, quarantine)
    finally:
        _ACTIVE_OCCURRENCES.reset(token)
    occurrences = pd.DataFrame(collected, columns=OCCURRENCE_COLUMNS)
    if occurrences.empty:
        return results, occurrences
    quarantine_frame = quarantine if quarantine is not None else pd.DataFrame()
    quarantined_keys = (
        {
            (
                str(row["source_table"]),
                f"{row['record_key']}|{_row_fingerprint(str(row.get('raw_example', '')))}",
            )
            for _, row in quarantine_frame.iterrows()
        }
        if {"source_table", "record_key"}.issubset(quarantine_frame.columns)
        else set()
    )
    occurrence_keys = list(
        zip(
            occurrences["entity"].astype(str),
            occurrences["record_id"].astype(str),
            strict=False,
        )
    )
    occurrences["quarantined_flag"] = [key in quarantined_keys for key in occurrence_keys]
    occurrences["action_taken"] = occurrences["quarantined_flag"].map(
        {True: "Enviado para quarentena", False: "Sinalizado"}
    )
    return results, occurrences


def run_quality_checks(
    raw_tables: Mapping[str, pd.DataFrame],
    silver_tables: Mapping[str, pd.DataFrame] | None = None,
    quarantine: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Mantém a API histórica e retorna uma linha por regra executada."""

    return run_quality_checks_detailed(raw_tables, silver_tables, quarantine)[0]


def quality_summary(results: pd.DataFrame) -> dict[str, float | int]:
    total = len(results)
    failed = int(results["status"].eq("failed").sum()) if total else 0
    return {
        "rules_total": total,
        "rules_passed": total - failed,
        "rules_failed": failed,
        "approval_rate": (total - failed) / total if total else 1.0,
        "critical_failures": int(
            ((results["severity"] == "critical") & (results["status"] == "failed")).sum()
        )
        if total
        else 0,
        "error_occurrences": int(
            results.loc[results["severity"].isin(["error", "critical"]), "occurrence_count"].sum()
        )
        if total
        else 0,
    }
